package com.xinhuachao.platform.crm;

import java.util.*;
import java.time.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Explicit, idempotent migration of customer master data. Never calls the source system. */
@RestController public class CrmSourceImportController {
 final CrmService s;
 public CrmSourceImportController(CrmService s){this.s=s;}
 public record Import(String sourceSystem,String sourceId,String kind,String name,String status,String owner,String sourceOwnerId,String sourceOwnerName,UUID customerId,String createdAt,String lastFollowAt,Map<String,Object> data,List<Map<String,Object>> sourceValues){}
 @PostMapping("/api/admin/crm/source-import") @Transactional
 public Map<String,Object> importRecord(@RequestBody Import in,Authentication auth){
  String actor=auth.getName();s.policy.lockChanges();s.require(actor,"crm:manage","crm:import","crm:scope:all:read","crm:scope:all:edit");
  if(!Set.of("customers","contacts").contains(in.kind()))throw bad("此导入只支持客户和客户联系人主数据");s.allow(in.kind(),actor,"create");s.allow(in.kind(),actor,"edit");
  String system=CrmService.text(in.sourceSystem(),80,true),source=CrmService.text(in.sourceId(),100,true);if(!system.matches("[a-zA-Z0-9_.:-]+")||!source.matches("[a-zA-Z0-9_.:-]+"))throw bad("来源标识无效");
  String ownerId=CrmService.text(in.sourceOwnerId(),100,false),ownerName=CrmService.text(in.sourceOwnerName(),100,false);
  if(in.sourceValues()==null||in.sourceValues().size()>120||s.json.writeValueAsString(in.sourceValues()).length()>40000)throw bad("来源字段快照超出范围");
  for(var field:in.sourceValues()){if(!field.keySet().equals(Set.of("key","label","value")))throw bad("来源快照字段格式无效");CrmService.text(field.get("key"),100,true);CrmService.text(field.get("label"),100,true);CrmService.text(field.get("value"),4000,false);}
  if(!s.catalog.states(in.kind()).contains(in.status()))throw bad("目标业务状态无效");String fp=s.fingerprint(in);s.policy.lockCommand("source-import:"+system+":"+in.kind()+":"+source);
  var old=s.db.sql("SELECT record_id,fingerprint FROM crm_source_import WHERE source_system=:s AND kind=:k AND source_id=:id").param("s",system).param("k",in.kind()).param("id",source).query().listOfRows();
  if(!old.isEmpty()){if(!old.getFirst().get("fingerprint").equals(fp))throw CrmService.conflict("此来源已导入且内容变化，请单独复核后更新；不会覆盖业务编辑");s.record(in.kind(),(UUID)old.getFirst().get("record_id"),actor,false,false);return Map.of("id",old.getFirst().get("record_id"),"replayed",true);}
  String org=null;if(in.owner()!=null){var people=s.db.sql("SELECT org_id FROM app_user WHERE username=:u AND enabled").param("u",in.owner()).query(String.class).list();if(people.isEmpty())throw bad("映射负责人不存在或停用");org=people.getFirst();}
  OffsetDateTime created=date(in.createdAt()),follow=date(in.lastFollowAt());if(follow!=null&&created!=null&&follow.isBefore(created))throw bad("最后跟进时间不能早于创建时间");
  UUID request=UUID.nameUUIDFromBytes(("source-import:"+system+":"+in.kind()+":"+source).getBytes(java.nio.charset.StandardCharsets.UTF_8));var r=s.create(in.kind(),new CrmService.Write(request,null,in.name(),in.customerId(),0,in.data()),actor);UUID id=CrmService.uuid(r.get("id"));
  s.db.sql("UPDATE crm_record SET status=:status,owner=:owner,owner_org=:org,owner_pending=:pending,created_at=coalesce(:created,created_at),last_follow_at=:follow WHERE id=:id").param("status",in.status()).param("owner",in.owner()).param("org",org).param("pending",in.owner()==null).param("created",created).param("follow",follow).param("id",id).update();
  s.db.sql("INSERT INTO crm_source_import(source_system,kind,source_id,record_id,fingerprint,source_owner_id,source_owner_name,source_values,imported_by) VALUES(:s,:k,:source,:id,:fp,:oid,:oname,CAST(:values AS jsonb),:actor)").param("s",system).param("k",in.kind()).param("source",source).param("id",id).param("fp",fp).param("oid",ownerId).param("oname",ownerName).param("values",s.json.writeValueAsString(in.sourceValues())).param("actor",actor).update();
  s.event("source-import",id,0,1,Map.of("sourceSystem",system,"sourceId",source,"kind",in.kind(),"ownerPending",in.owner()==null,"sourceValuesOmitted",true));return Map.of("id",id,"replayed",false,"ownerPending",in.owner()==null);
 }
 @GetMapping("/api/crm/records/{kind}/{id}/source")
 public Map<String,Object> source(@PathVariable String kind,@PathVariable UUID id,Authentication auth){String user=auth.getName();var r=s.record(kind,id,user,false,false);if(r.get("pool_id")!=null)throw missing();s.require(user,"crm:contact:read","crm:financial:read");var rows=s.db.sql("SELECT source_system,source_id,source_owner_id,source_owner_name,imported_at,source_values::text FROM crm_source_import WHERE record_id=:id").param("id",id).query().listOfRows();if(rows.isEmpty())return Map.of("available",false);var out=new LinkedHashMap<>(rows.getFirst());out.put("fields",s.json.readValue(out.remove("source_values").toString(),List.class));out.put("available",true);out.put("ownerPending",r.get("owner_pending"));return out;}
 static OffsetDateTime date(String value){if(value==null||value.isBlank())return null;try{return OffsetDateTime.parse(value);}catch(Exception e){throw bad("来源日期格式无效");}}
}
