package com.xinhuachao.platform.models;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/form-views") @PreAuthorize("hasAuthority('models:read')")
public class FormViewController {
 private final ModelService s;private final ExtensionCatalog extensions;public FormViewController(ModelService s,ExtensionCatalog extensions){this.s=s;this.extensions=extensions;}
 public record Create(@NotBlank @Pattern(regexp="[a-z][a-z0-9_]{1,39}") String id,@NotBlank String modelId,@Min(1) int modelVersion,@NotBlank @Size(max=100) String name,@NotNull Map<String,Object> definition){}
 public record Save(@Min(1) int version,@NotBlank @Size(max=100) String name,@NotNull Map<String,Object> definition){}
 public record Version(@Min(1) int version){}
 @GetMapping public List<Map<String,Object>> list(@RequestParam String modelId,@RequestParam int modelVersion){return s.db.sql("SELECT id,name,version,published_version,model_id,model_version FROM form_view_template WHERE model_id=:m AND model_version=:v ORDER BY updated_at DESC").param("m",modelId).param("v",modelVersion).query().listOfRows();}
 private Map<String,Object> row(String id,boolean lock){return s.one("SELECT *,definition::text AS definition_json FROM form_view_template WHERE id=:id"+(lock?" FOR UPDATE":""),id);}
 private Map<String,Object> result(Map<String,Object> row){var out=new LinkedHashMap<>(row);out.remove("definition_json");out.put("definition",s.parse(row.get("definition_json")));return out;}
 @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String id){return result(row(id,false));}
 @GetMapping("/{id}/versions") public List<Map<String,Object>> versions(@PathVariable String id){return s.db.sql("SELECT version,name,published_by,published_at FROM form_view_release WHERE template_id=:id ORDER BY version DESC").param("id",id).query().listOfRows();}
 @GetMapping("/{id}/versions/{version}") public Map<String,Object> release(@PathVariable String id,@PathVariable int version){return result(s.db.sql("SELECT *,definition::text AS definition_json FROM form_view_release WHERE template_id=:id AND version=:v").param("id",id).param("v",version).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing));}
 private void validate(String model,int version,Map<String,Object> definition){var schema=s.parse(s.release(model,version).get("schema_json"));FormPresentation.validate(definition,schema);schema.put("presentation",definition);extensions.validate(schema);}
 private void audit(String action,String id,int version){s.audit.record(op("config","表单视图","form-view:"+action,"维护节点表单视图","form-view",id),"独立表单模板",List.of(),Map.of("version",version,"configurationValuesOmitted",true));}
 @PostMapping @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('models:write')")
 public Map<String,Object> create(@Valid @RequestBody Create in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"models:read","models:write");validate(in.modelId(),in.modelVersion(),in.definition());s.db.sql("INSERT INTO form_view_template(id,model_id,model_version,name,definition,updated_by) VALUES (:id,:m,:v,:n,CAST(:d AS jsonb),:u)").param("id",in.id()).param("m",in.modelId()).param("v",in.modelVersion()).param("n",in.name().trim()).param("d",s.json.writeValueAsString(in.definition())).param("u",auth.getName()).update();audit("create",in.id(),1);return get(in.id());}
 @PutMapping("/{id}") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('models:write')")
 public Map<String,Object> save(@PathVariable String id,@Valid @RequestBody Save in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"models:read","models:write");var old=row(id,true);if(integer(old,"version")!=in.version())throw stale();validate((String)old.get("model_id"),integer(old,"model_version"),in.definition());s.db.sql("UPDATE form_view_template SET name=:n,definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("n",in.name().trim()).param("d",s.json.writeValueAsString(in.definition())).param("u",auth.getName()).update();audit("save",id,in.version()+1);return get(id);}
 @PostMapping("/{id}/publish") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('models:publish')")
 public Map<String,Object> publish(@PathVariable String id,@Valid @RequestBody Version in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"models:read","models:publish");var old=row(id,true);if(integer(old,"version")!=in.version())throw stale();validate((String)old.get("model_id"),integer(old,"model_version"),s.parse(old.get("definition_json")));int version=integer(old,"published_version")+1;s.db.sql("INSERT INTO form_view_release(template_id,version,name,definition,published_by) SELECT id,:v,name,definition,:u FROM form_view_template WHERE id=:id").param("id",id).param("v",version).param("u",auth.getName()).update();s.db.sql("UPDATE form_view_template SET published_version=:v,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("v",version).param("u",auth.getName()).update();audit("publish",id,version);return get(id);}
}
