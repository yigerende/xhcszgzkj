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

@RestController public class ModelBrowserController {
 final ModelService s;final ModelBrowserService browser;public ModelBrowserController(ModelService s,ModelBrowserService browser){this.s=s;this.browser=browser;}
 public record Save(@Pattern(regexp="[a-z][a-z0-9_]{1,39}") @NotNull String id,@NotBlank @Size(max=100) String name,@Min(0) int version,boolean enabled,@NotNull Map<String,Object> definition){}
 @GetMapping("/api/admin/browsers") @PreAuthorize("hasAuthority('browsers:read') or hasAuthority('models:read')")
 public List<Map<String,Object>> list(){return s.db.sql("SELECT t.* FROM model_browser t WHERE EXISTS(SELECT 1 FROM model_browser_release br WHERE br.browser_id=t.id AND br.version=t.version AND (br.definition->>'modelId' IS NULL OR EXISTS(SELECT 1 FROM business_model bm WHERE bm.id=br.definition->>'modelId' AND bm.deleted_at IS NULL))) ORDER BY t.updated_at DESC,t.id").query().listOfRows();}
 @GetMapping("/api/admin/browsers/{id}") @PreAuthorize("hasAuthority('browsers:read') or hasAuthority('models:read')")
 public Map<String,Object> get(@PathVariable String id){var r=s.db.sql("SELECT * FROM model_browser WHERE id=:id").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);var result=new LinkedHashMap<>(r);result.put("definition",browser.definition(id,integer(r,"version"),false));return result;}
 @GetMapping("/api/admin/browsers/{id}/versions/{version}") @PreAuthorize("hasAuthority('browsers:read') or hasAuthority('models:read')")
 public Map<String,Object> version(@PathVariable String id,@PathVariable int version){return Map.of("id",id,"version",version,"definition",browser.definition(id,version,false),"fields",browser.sourceFields(id,version));}
 @PostMapping("/api/admin/browsers") @PreAuthorize("hasAuthority('browsers:write')") @Transactional
 public Map<String,Object> save(@Valid @RequestBody Save in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"browsers:write");if(in.id().startsWith("sys_"))throw com.xinhuachao.platform.models.ModelSchema.bad("系统内置浏览框的来源契约不可改写，请在权限管理设置使用范围或复制为自定义配置");browser.validate(in.definition());
  var current=s.db.sql("SELECT * FROM model_browser WHERE id=:id FOR UPDATE").param("id",in.id()).query().listOfRows();if(current.isEmpty()){if(in.version()!=0)throw stale();s.db.sql("INSERT INTO model_browser(id,name,version,enabled,updated_by) VALUES (:id,:name,1,:enabled,:u)").param("id",in.id()).param("name",in.name().trim()).param("enabled",in.enabled()).param("u",auth.getName()).update();
   s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id) VALUES (:id,:name,'FUNCTION','records:read')").param("id","browser:"+in.id()+":use").param("name",in.name().substring(0,Math.min(80,in.name().length()))+" · 使用浏览框").update();s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id","browser:"+in.id()+":use").update();
  }else{if(integer(current.getFirst(),"version")!=in.version())throw stale();s.db.sql("UPDATE model_browser SET name=:name,version=version+1,enabled=:enabled,updated_by=:u,updated_at=now() WHERE id=:id").param("id",in.id()).param("name",in.name().trim()).param("enabled",in.enabled()).param("u",auth.getName()).update();}
  s.db.sql("INSERT INTO model_browser_release(browser_id,version,definition,created_by) VALUES (:id,:v,CAST(:d AS jsonb),:u)").param("id",in.id()).param("v",in.version()+1).param("d",s.json.writeValueAsString(in.definition())).param("u",auth.getName()).update();
  s.audit.record(op("config","自定义浏览框","browser:save","保存浏览框配置版本","browser",in.id()),in.name(),List.of(),Map.of("version",in.version()+1,"enabled",in.enabled(),"configurationValuesOmitted",true));return get(in.id());
 }
 @GetMapping("/api/browsers/{id}/records") @PreAuthorize("isAuthenticated()")
 public Map<String,Object> records(@PathVariable String id,@RequestParam int version,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(required=false) String record,@RequestParam(required=false) String customerId,Authentication auth){var d=browser.definition(id,version,true);if(d.containsKey("sourceType")){s.require(auth.getName(),"browser:"+id+":use");return browser.system.query(d,auth.getName(),q,page,pageSize,record,customerId);}return browser.query(id,version,auth.getName(),q,page,record,pageSize);}
 @GetMapping("/api/browsers/{id}/details/{record}") @PreAuthorize("isAuthenticated()")
 public Map<String,Object> detail(@PathVariable String id,@PathVariable String record,@RequestParam(defaultValue="1") int version,@RequestParam(required=false) Integer revision,Authentication auth){return browser.detail(id,version,record,auth.getName(),revision);}
}

