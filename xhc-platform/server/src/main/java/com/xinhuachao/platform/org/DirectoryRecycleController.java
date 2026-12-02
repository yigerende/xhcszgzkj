package com.xinhuachao.platform.org;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.AuditService;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.org.DirectoryService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/directory-recycle") @PreAuthorize("hasAuthority('org:write')")
public class DirectoryRecycleController {
 final JdbcClient db;final AccessPolicy policy;final AuditService audit;
 public DirectoryRecycleController(JdbcClient db,AccessPolicy policy,AuditService audit){this.db=db;this.policy=policy;this.audit=audit;}
 String table(String kind){return switch(kind){case "organizations"->"org_unit";case "positions"->"app_position";default->throw invalid("目录类型无效");};}
 void authority(Authentication actor){if(!policy.permissions(actor.getName()).contains("org:write"))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);}
 @GetMapping("/{kind}") public Map<String,Object> list(@PathVariable String kind,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q){if(q.length()>100)throw invalid("查询过长");return Pages.query(db,"t.id,t.name,t.version,t.deleted_at","FROM "+table(kind)+" t WHERE t.deleted_at IS NOT NULL AND (:q='' OR strpos(lower(t.name),lower(:q))>0)","t.deleted_at DESC,t.id",Map.of("q",q),page,pageSize);}
 @DeleteMapping("/{kind}/{id}") @Transactional public Map<String,Integer> remove(@PathVariable String kind,@PathVariable String id,@RequestParam int version,Authentication actor){
  String table=table(kind);policy.lockChanges();authority(actor);var rows=db.sql("SELECT * FROM "+table+" WHERE id=:id AND deleted_at IS NULL FOR UPDATE").param("id",id).query().listOfRows();if(rows.isEmpty())throw missing();var before=rows.getFirst();version(before,"version",version);
  if(kind.equals("organizations")){
   if(before.get("parent_id")==null)throw conflict("不能删除根公司");
   long remaining=db.sql("SELECT (SELECT count(*) FROM org_unit WHERE parent_id=:id AND deleted_at IS NULL)+(SELECT count(*) FROM app_user WHERE org_id=:id AND deleted_at IS NULL)+(SELECT count(*) FROM app_position WHERE org_id=:id AND deleted_at IS NULL)").param("id",id).query(Long.class).single();if(remaining>0)throw conflict("请先处理该组织下的人员、岗位与下级组织");
  }else if(db.sql("SELECT count(*) FROM user_position up JOIN app_user u ON u.username=up.username WHERE up.position_id=:id AND u.deleted_at IS NULL").param("id",id).query(Long.class).single()>0)throw conflict("岗位仍有关联员工，请先调整任职");
  db.sql("UPDATE "+table+" SET enabled=false,deleted_at=now(),version=version+1 WHERE id=:id").param("id",id).update();policy.protectRecovery();audit.record(op("config","组织人员","directory:delete","目录移入回收站",kind,id),(String)before.get("name"),List.of(),Map.of("version",version+1,"historyPreserved",true));return Map.of("version",version+1);
 }
 @PostMapping("/{kind}/{id}/restore") @Transactional public Map<String,Integer> restore(@PathVariable String kind,@PathVariable String id,@RequestBody Map<String,Object> body,Authentication actor){
  String table=table(kind);policy.lockChanges();authority(actor);if(!(body.get("version") instanceof Number n))throw invalid("版本无效");var rows=db.sql("SELECT * FROM "+table+" WHERE id=:id AND deleted_at IS NOT NULL FOR UPDATE").param("id",id).query().listOfRows();if(rows.isEmpty())throw missing();var before=rows.getFirst();version(before,"version",n.intValue());String parent=(String)before.get(kind.equals("organizations")?"parent_id":"org_id");if(parent!=null&&db.sql("SELECT count(*) FROM org_unit WHERE id=:id AND deleted_at IS NULL").param("id",parent).query(Long.class).single()==0)throw conflict("请先恢复上级组织");
  db.sql("UPDATE "+table+" SET deleted_at=NULL,enabled=false,version=version+1 WHERE id=:id").param("id",id).update();audit.record(op("config","组织人员","directory:restore","恢复目录为停用状态",kind,id),(String)before.get("name"),List.of(),Map.of("version",n.intValue()+1,"enabled",false));return Map.of("version",n.intValue()+1);
 }
}
