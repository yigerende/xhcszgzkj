package com.xinhuachao.platform.models;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping({"/api/admin/models/{model}/view-navigation","/api/admin/ledgers/{model}/view-navigation"}) @PreAuthorize("hasAuthority('models:read')")
public class ModelViewNavigationController {
 final ModelService s;final ModelViewNavigation navigation;final ModelViewPages pages;
 public ModelViewNavigationController(ModelService s,ModelViewNavigation navigation,ModelViewPages pages){this.s=s;this.navigation=navigation;this.pages=pages;}
 public record Save(@Min(0) int version,@NotNull Map<String,Object> configuration){}
 @GetMapping public Map<String,Object> get(@PathVariable String model){return navigation.get(model);}
 @GetMapping("/pages") public Map<String,Object> pages(@PathVariable String model){s.model(model,false);return Map.of("items",pages.catalogue(model));}
 @PutMapping @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('models:write') and hasAuthority('models:publish') and hasAuthority('permissions:write')")
 public Map<String,Object> save(@PathVariable String model,@Valid @RequestBody Save in,Authentication auth){
  s.policy.lockChanges();s.require(auth.getName(),"models:read","models:write","models:publish","permissions:write");var m=s.model(model,true);var old=navigation.get(model);
  if(((Number)old.get("version")).intValue()!=in.version())throw ModelService.stale();
  int published=ModelService.integer(m,"published_version");if(published<1)throw ModelSchema.bad("请先发布模型后再配置页签");
  navigation.validate(s.parse(s.release(model,published).get("schema_json")),in.configuration());pages.validateTargets(model,in.configuration());
  for(Object raw:(List<?>)in.configuration().get("views")){var v=ModelSchema.cast(raw);if("RESTRICTED".equals(v.get("accessMode")))navigation.ensureResource(model,(String)v.get("id"),m.get("name")+" · "+v.get("name")+" · 视图访问");}
  s.db.sql("INSERT INTO model_view_navigation(model_id,version,configuration,updated_by) VALUES (:m,1,CAST(:cfg AS jsonb),:u) ON CONFLICT(model_id) DO UPDATE SET version=model_view_navigation.version+1,configuration=excluded.configuration,updated_by=excluded.updated_by,updated_at=now()")
   .param("m",model).param("cfg",s.json.writeValueAsString(in.configuration())).param("u",auth.getName()).update();
  s.audit.record(op("config","台账管理","model:views","保存台账页签与视图","model",model),"台账视图导航",List.of(),Map.of("beforeVersion",in.version(),"afterVersion",in.version()+1,"viewCount",((List<?>)in.configuration().get("views")).size(),"formReleaseUnchanged",true));
  return navigation.get(model);
 }
}
