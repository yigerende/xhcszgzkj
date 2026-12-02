package com.xinhuachao.platform.models;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/ledgers") @PreAuthorize("hasAuthority('models:read')")
public class LedgerAdminController {
 private final ModelService s;private final LedgerConfiguration ledger;private final ModelViewNavigation navigation;private final ModelViewPages pages;private final ModelQueryService queries;
 public LedgerAdminController(ModelService s,LedgerConfiguration ledger,ModelViewNavigation navigation,ModelViewPages pages,ModelQueryService queries){this.s=s;this.ledger=ledger;this.navigation=navigation;this.pages=pages;this.queries=queries;}
 public record Save(@Min(0) int version,@Min(1) int modelVersion,@NotNull Map<String,Object> configuration){}
 @GetMapping("/{model}") public Map<String,Object> get(@PathVariable String model){return ledger.get(model);}
 public record Preview(@Min(1) int modelVersion,@NotNull Map<String,Object> view,@NotNull @Size(max=100) String q,@NotNull @Size(max=3000) String filters,@Min(1) int page,@Min(1) int pageSize){}
 @PostMapping("/{model}/preview") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('records:read')")
 public Map<String,Object> preview(@PathVariable String model,@Valid @RequestBody Preview in,Authentication auth){
  s.policy.lockUse();s.require(auth.getName(),"models:read","records:read");var m=s.model(model,false);if(ModelService.integer(m,"published_version")!=in.modelVersion())throw ModelService.stale();
  return queries.preview(model,auth.getName(),in.view(),in.q(),in.filters(),in.page(),in.pageSize());
 }
 @PutMapping("/{model}") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('models:write') and hasAuthority('models:publish')")
 public Map<String,Object> save(@PathVariable String model,@Valid @RequestBody Save in,Authentication auth){
  s.policy.lockChanges();s.require(auth.getName(),"models:read","models:write","models:publish");var m=s.model(model,true);var old=ledger.get(model);
  if(((Number)old.get("version")).intValue()!=in.version()||ModelService.integer(m,"published_version")!=in.modelVersion())throw ModelService.stale();
  var schema=LedgerConfiguration.merge(s.parse(s.release(model,in.modelVersion()).get("schema_json")),in.configuration());
  ledger.validateReferences(model,schema);
  var nav=navigation.get(model);if(((Number)nav.get("version")).intValue()>0)navigation.validate(schema,ModelSchema.cast(nav.get("configuration")));
  var views=ModelWorkspaceSchema.config(schema).getOrDefault("views",List.of());pages.validateTargets(model,Map.of("views",views));
  // View grants are managed by the existing independently versioned navigation editor.
  var beforeViews=ModelWorkspaceSchema.config(ModelSchema.cast(old.get("configuration"))).getOrDefault("views",List.of());
  if(!Objects.equals(views,beforeViews))throw ModelSchema.bad("请在台账页签与视图中单独保存视图和授权");
  String json=s.json.writeValueAsString(in.configuration());int next=in.version()+1;
  s.db.sql("INSERT INTO model_ledger_configuration(model_id,version,model_version,configuration,updated_by) VALUES(:m,:v,:mv,CAST(:cfg AS jsonb),:u) ON CONFLICT(model_id) DO UPDATE SET version=excluded.version,model_version=excluded.model_version,configuration=excluded.configuration,updated_by=excluded.updated_by,updated_at=now()")
   .param("m",model).param("v",next).param("mv",in.modelVersion()).param("cfg",json).param("u",auth.getName()).update();
  s.db.sql("INSERT INTO model_ledger_revision(model_id,version,model_version,configuration,published_by) VALUES(:m,:v,:mv,CAST(:cfg AS jsonb),:u)")
   .param("m",model).param("v",next).param("mv",in.modelVersion()).param("cfg",json).param("u",auth.getName()).update();
  s.audit.record(op("config","台账管理","ledger:publish","保存并发布台账配置","model",model),"台账查询配置",List.of(),Map.of("beforeVersion",in.version(),"afterVersion",next,"modelVersion",in.modelVersion(),"formReleaseUnchanged",true));return ledger.get(model);
 }
}
