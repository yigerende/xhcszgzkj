package com.xinhuachao.platform.models;

import java.util.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/form-extensions") @PreAuthorize("hasAuthority('extensions:read')")
public class ExtensionAdminController {
 private final ModelService s;private final ExtensionCatalog catalog;public ExtensionAdminController(ModelService s,ExtensionCatalog catalog){this.s=s;this.catalog=catalog;}
 public record Create(@NotBlank @Pattern(regexp="[a-z][a-z0-9_]{1,39}") String id,@NotBlank @Size(max=100) String name,@NotBlank @Size(max=32000) String code){}
 public record Save(@Min(1) int version,@NotBlank @Size(max=100) String name,@NotBlank @Size(max=32000) String code){}
 public record Version(@Min(1) int version){}
 public record State(@Min(1) int version,boolean enabled){}
 @GetMapping public List<Map<String,Object>> list(){return s.db.sql("SELECT id,name,version,published_version,enabled,updated_by,updated_at FROM form_extension ORDER BY updated_at DESC LIMIT 500").query().listOfRows();}
 private Map<String,Object> row(String id,boolean lock){return s.one("SELECT * FROM form_extension WHERE id=:id"+(lock?" FOR UPDATE":""),id);}
 @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String id){return row(id,false);}
 @GetMapping("/{id}/versions") public List<Map<String,Object>> versions(@PathVariable String id){return s.db.sql("SELECT version,name,digest,sdk_version,published_by,published_at FROM form_extension_release WHERE extension_id=:id ORDER BY version DESC").param("id",id).query().listOfRows();}
 @GetMapping("/{id}/versions/{version}") public Map<String,Object> release(@PathVariable String id,@PathVariable int version){return catalog.release(id,version,false);}
 @GetMapping("/{id}/executions") public List<Map<String,Object>> executions(@PathVariable String id){return s.db.sql("SELECT id,actor,extension_version,event,outcome,duration_ms,command_count,created_at,reported_at FROM form_extension_execution WHERE extension_id=:id ORDER BY created_at DESC LIMIT 100").param("id",id).query().listOfRows();}
 private void audit(String action,String id,int version){s.audit.record(op("config","表单扩展","extension:"+action,"维护隔离表单脚本","extension",id),"表单事件脚本",List.of(),Map.of("version",version,"sourceCodeOmitted",true));}
 @PostMapping @Transactional @PreAuthorize("hasAuthority('extensions:write')")
 public Map<String,Object> create(@Valid @RequestBody Create in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"extensions:read","extensions:write");s.db.sql("INSERT INTO form_extension(id,name,code,updated_by) VALUES (:id,:n,:c,:u)").param("id",in.id()).param("n",in.name().trim()).param("c",in.code()).param("u",auth.getName()).update();s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES (:id,:name,'FUNCTION','records:read','在授权表单中使用此隔离扩展，不提供额外数据权限')").param("id","extension:"+in.id()+":use").param("name",in.name().trim().substring(0,Math.min(70,in.name().trim().length()))+" · 使用脚本").update();s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id","extension:"+in.id()+":use").update();audit("create",in.id(),1);return get(in.id());}
 @PutMapping("/{id}") @Transactional @PreAuthorize("hasAuthority('extensions:write')")
 public Map<String,Object> save(@PathVariable String id,@Valid @RequestBody Save in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"extensions:read","extensions:write");var old=row(id,true);if(integer(old,"version")!=in.version())throw stale();s.db.sql("UPDATE form_extension SET name=:n,code=:c,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("n",in.name().trim()).param("c",in.code()).param("u",auth.getName()).update();audit("save",id,in.version()+1);return get(id);}
 @PostMapping("/{id}/publish") @Transactional @PreAuthorize("hasAuthority('extensions:publish')")
 public Map<String,Object> publish(@PathVariable String id,@Valid @RequestBody Version in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"extensions:read","extensions:publish");var old=row(id,true);if(integer(old,"version")!=in.version())throw stale();int v=integer(old,"published_version")+1;String digest;try{digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(((String)old.get("code")).getBytes(StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}s.db.sql("INSERT INTO form_extension_release(extension_id,version,name,code,digest,published_by) SELECT id,:v,name,code,:digest,:u FROM form_extension WHERE id=:id").param("id",id).param("v",v).param("digest",digest).param("u",auth.getName()).update();s.db.sql("UPDATE form_extension SET published_version=:v,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("v",v).param("u",auth.getName()).update();audit("publish",id,v);return get(id);}
 @PutMapping("/{id}/state") @Transactional @PreAuthorize("hasAuthority('extensions:publish')")
 public Map<String,Object> state(@PathVariable String id,@Valid @RequestBody State in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"extensions:read","extensions:publish");var old=row(id,true);if(integer(old,"version")!=in.version())throw stale();s.db.sql("UPDATE form_extension SET enabled=:e,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("e",in.enabled()).param("u",auth.getName()).update();audit(in.enabled()?"enable":"disable",id,in.version()+1);return get(id);}
}
