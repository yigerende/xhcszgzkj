package com.xinhuachao.platform.org;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.ModelService;
import com.xinhuachao.platform.audit.AuditService;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Authoritative reporting relations, serialized with directory/authorization changes. */
@RestController @RequestMapping("/api/admin/reporting-relations")
public class ReportingRelationsController {
 private final ModelService s;private final AuditService audit;private final org.springframework.jdbc.core.simple.JdbcClient db;private final com.xinhuachao.platform.identity.AccessPolicy policy;
 public ReportingRelationsController(ModelService s,AuditService audit,org.springframework.jdbc.core.simple.JdbcClient db,com.xinhuachao.platform.identity.AccessPolicy policy){this.s=s;this.audit=audit;this.db=db;this.policy=policy;}
 public record Change(@Min(1) int version,@Size(max=64) String person){}
 @GetMapping @PreAuthorize("hasAuthority('org:read')")
 public Map<String,Object> get(){return Map.of("users",db.sql("SELECT username,display_name,org_id,enabled,access_version AS version,manager_username FROM app_user WHERE deleted_at IS NULL ORDER BY username").query().listOfRows(),"departments",db.sql("SELECT id,name,parent_id,enabled,version,leader_username FROM org_unit WHERE deleted_at IS NULL ORDER BY id").query().listOfRows());}
 @PutMapping("/{kind}/{id}") @Transactional @PreAuthorize("hasAuthority('org:write') and hasAuthority('users:write') and hasAuthority('permissions:write')")
 public Map<String,Object> update(@PathVariable String kind,@PathVariable String id,@Valid @RequestBody Change in,Authentication auth){
  policy.lockChanges();s.require(auth.getName(),"org:write","users:write","permissions:write");
  if(!Set.of("users","departments").contains(kind))throw missing();boolean user=kind.equals("users");String table=user?"app_user":"org_unit",key=user?"username":"id",version=user?"access_version":"version",field=user?"manager_username":"leader_username";
  var row=db.sql("SELECT * FROM "+table+" WHERE "+key+"=:id FOR UPDATE").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);
  if(integer(row,version)!=in.version())throw stale();String person=in.person()==null||in.person().isBlank()?null:in.person();
  if(person!=null&&db.sql("SELECT count(*) FROM app_user WHERE username=:u AND enabled").param("u",person).query(Integer.class).single()!=1)throw com.xinhuachao.platform.models.ModelSchema.bad("负责人必须是有效员工");
  if(user&&person!=null){var seen=new HashSet<String>();seen.add(id);String next=person;while(next!=null){if(!seen.add(next))throw com.xinhuachao.platform.models.ModelSchema.bad("直属上级关系不能形成循环");var rows=db.sql("SELECT manager_username FROM app_user WHERE username=:u").param("u",next).query().listOfRows();next=rows.isEmpty()?null:(String)rows.getFirst().get("manager_username");}}
  db.sql("UPDATE "+table+" SET "+field+"=:p,"+version+"="+version+"+1 WHERE "+key+"=:id").param("p",person).param("id",id).update();
  audit.record(op("config","组织人员","directory:reporting-update","调整审批组织关系",user?"user":"org",id),"组织审批关系",List.of(AuditService.change(field,user?"直属上级":"部门负责人",row.get(field),person)),Map.of("version",in.version()+1));return Map.of("version",in.version()+1);
 }
}
