package com.xinhuachao.platform.models;
import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/flow-entry-bindings") @PreAuthorize("hasAuthority('flows:read')")
public class ModelFlowEntryController {
 private final ModelService s;private final ModelFlowEntry entry;
 public ModelFlowEntryController(ModelService s,ModelFlowEntry entry){this.s=s;this.entry=entry;}
 public record Save(@Min(0) int version,@NotNull Map<String,Object> configuration){}
 @GetMapping("/{model}") public Map<String,Object> get(@PathVariable String model){return entry.get(model);}
 @PutMapping("/{model}") @Transactional @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write') and hasAuthority('flows:publish')")
 public Map<String,Object> save(@PathVariable String model,@Valid @RequestBody Save in,Authentication auth){
  s.policy.lockChanges();s.require(auth.getName(),"flows:read","flows:write","flows:publish");s.model(model,true);
  if(((Number)entry.get(model).get("version")).intValue()!=in.version())throw ModelService.stale();entry.validate(model,in.configuration());
  s.db.sql("INSERT INTO model_flow_entry(model_id,version,configuration,updated_by) VALUES(:m,1,CAST(:cfg AS jsonb),:u) ON CONFLICT(model_id) DO UPDATE SET version=model_flow_entry.version+1,configuration=excluded.configuration,updated_by=excluded.updated_by,updated_at=now()")
   .param("m",model).param("cfg",s.json.writeValueAsString(in.configuration())).param("u",auth.getName()).update();
  s.db.sql("INSERT INTO model_flow_entry_revision(model_id,version,configuration,published_by) VALUES(:m,:v,CAST(:cfg AS jsonb),:u)")
   .param("m",model).param("v",in.version()+1).param("cfg",s.json.writeValueAsString(in.configuration())).param("u",auth.getName()).update();
  s.audit.record(op("config","流程管理","flow:entry","保存流程发起绑定","model",model),"流程发起绑定",List.of(),Map.of("beforeVersion",in.version(),"afterVersion",in.version()+1,"formReleaseUnchanged",true));return entry.get(model);
 }
}
