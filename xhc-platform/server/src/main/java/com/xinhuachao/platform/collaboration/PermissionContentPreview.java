package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;

/** Configuration-only explanation; never returns another employee's business data or session. */
@RestController
@RequestMapping("/api/admin/access/preview/{username}")
public class PermissionContentPreview {
 final CollaborationSupport s;final PortalSchema portals;final ModelAccessService access;
 public PermissionContentPreview(CollaborationSupport s,PortalSchema portals,ModelAccessService access){this.s=s;this.portals=portals;this.access=access;}
 Set<String> grants(String username){if(s.db.sql("SELECT count(*) FROM app_user WHERE username=:u AND deleted_at IS NULL").param("u",username).query(Integer.class).single()!=1)throw ModelService.missing();return s.policy.permissions(username);}
 @GetMapping("/portal/{id}") @PreAuthorize("hasAuthority('permissions:read') and hasAuthority('portals:manage')")
 public Map<String,Object> portal(@PathVariable String username,@PathVariable UUID id){
  var g=grants(username);var p=s.one("portal_template",id,false);if(p.get("deleted_at")!=null)throw ModelService.missing();
  var releases=s.db.sql("SELECT configuration::text FROM portal_release WHERE template_id=:id AND version=:v").param("id",id).param("v",p.get("published_version")).query(String.class).list();
  if(releases.isEmpty())return Map.of("allowed",false,"reason","门户尚未发布","widgets",List.of(),"name",p.get("name"),"columns",12);
  var c=s.parse(releases.getFirst());boolean enabled=Boolean.TRUE.equals(p.get("enabled")),scope=Boolean.TRUE.equals(p.get("is_default"))||s.matches(p.get("audience_json"),username);
  boolean allowed=enabled&&scope&&g.contains("portals:read");String reason=!enabled?"门户已停用":!g.contains("portals:read")?"未授予门户查看功能":!scope?"未命中门户适用人员范围":"门户权限通过";
  var widgets=new ArrayList<Map<String,Object>>();
  for(Object raw:list(c.getOrDefault("widgets",List.of()),64)){
   var w=map(raw);var audience=w.getOrDefault("audience",List.of());boolean audienceMatch=list(audience,100).isEmpty()||s.matches(audience,username),available=portals.available(w,username,g),visible=allowed&&audienceMatch&&available;
   widgets.add(Map.of("id",w.get("id"),"title",w.get("title"),"type",w.get("type"),"span",w.get("span"),"mobileOrder",w.getOrDefault("mobileOrder",0),"pageId",w.getOrDefault("pageId","main"),"mobileVisible",w.getOrDefault("mobileVisible",true),"desktopVisible",w.getOrDefault("desktopVisible",true),"allowed",visible,"reason",!allowed?reason:!audienceMatch?"未命中此组件适用范围":!available?"来源业务功能或台账视图未授权":"权限通过；内容仍按实时数据和字段范围读取"));
  }
  return Map.of("name",c.get("name"),"columns",c.getOrDefault("columns",12),"allowed",allowed,"reason",reason,"widgets",widgets,"pages",c.getOrDefault("pages",List.of(Map.of("id","main","title","门户"))),"configurationOnly",true);
 }
 @GetMapping("/model/{id}") @PreAuthorize("hasAuthority('permissions:read') and hasAuthority('models:read')")
 public Map<String,Object> model(@PathVariable String username,@PathVariable String id,@RequestParam(required=false) UUID record,Authentication caller){
  var g=grants(username);var m=s.models.model(id,false);int version=((Number)Objects.requireNonNullElse(m.get("published_version"),0)).intValue();
  var schema=s.models.parse(version>0?s.models.release(id,version).get("schema_json"):m.get("schema_json"));
  boolean read=version>0&&g.containsAll(Set.of("records:read","model:"+id+":read")),edit=read&&g.containsAll(Set.of("records:write","model:"+id+":edit"));var modes=access.fields(id,username);var fields=new ArrayList<Map<String,Object>>();
  for(var f:ModelSchema.fields(schema)){String mode=!read?"HIDDEN":modes.getOrDefault(f.get("key"),"EDIT");if(mode.equals("EDIT")&&(!edit||Boolean.TRUE.equals(f.get("readOnly"))||f.containsKey("calculation")))mode="READ";fields.add(Map.of("key",f.get("key"),"label",f.get("label"),"mode",mode,"reason",!read?"模型未发布或缺少记录/模型查看权限":mode.equals("HIDDEN")?"字段可见授权未通过":mode.equals("READ")?"仅可查看；修改还受字段规则及记录状态限制":"可编辑；办理节点仍可进一步收紧"));}
  var scopes=s.db.sql("SELECT operation,scope,resource_id,department_id,configuration::text AS config_json FROM model_scope_rule WHERE model_id=:id ORDER BY operation,scope,resource_id").param("id",id).query().listOfRows();var scopeRows=new ArrayList<Map<String,Object>>();
  for(var rule:scopes){boolean matched=g.contains(rule.get("resource_id"));var config=s.parse(rule.get("config_json"));if("RELATED_PERSON".equals(rule.get("scope"))&&!g.contains("model:"+config.get("model")+":read"))matched=false;scopeRows.add(Map.of("operation",rule.get("operation"),"scope",rule.get("scope"),"matched",matched,"resourceId",rule.get("resource_id")));}
  var result=new LinkedHashMap<String,Object>();result.put("name",m.get("name"));result.put("version",version);result.put("read",read);result.put("edit",edit);result.put("fields",fields);result.put("scopes",scopeRows);result.put("note","本人记录为基础范围；命中的范围取并集。页面、流程节点、审批锁及字段联动可继续收紧；此处不读取被预览员工的数据。");
  if(record!=null){access.record(id,record,caller.getName(),false,false);boolean rowRead=false,rowEdit=false;try{access.record(id,record,username,false,false);rowRead=true;}catch(ResponseStatusException ex){if(ex.getStatusCode().value()!=403&&ex.getStatusCode().value()!=404)throw ex;}if(rowRead)try{access.record(id,record,username,true,false);rowEdit=true;}catch(ResponseStatusException ex){if(ex.getStatusCode().value()!=403&&ex.getStatusCode().value()!=404)throw ex;}result.put("record",Map.of("readScope",rowRead,"editScope",rowEdit));}
  return result;
 }
}
