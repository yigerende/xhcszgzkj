package com.xinhuachao.platform.workflow;
import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/flows") public class FlowPreviewController {
 private final FlowService s;private final FlowRouteService routes;public FlowPreviewController(FlowService s,FlowRouteService routes){this.s=s;this.routes=routes;}
 public record Input(@Min(1) int version,@Min(0) int revision,@NotNull @Size(max=40) Map<String,Object> data,UUID recordId){}
 @GetMapping("/{id}/readiness") @PreAuthorize("hasAuthority('workflow:start')") @Transactional(readOnly=true)
 public Map<String,Object> readiness(@PathVariable String id,@RequestParam int version,@RequestParam(defaultValue="0") int revision,Authentication auth){s.policy.lockUse();s.startSchema(id,version,revision,auth.getName());var d=s.models.parse(s.db.sql("SELECT definition::text FROM workflow_current_release WHERE workflow_id=:id AND version=:v AND revision=:r").param("id",id).param("v",version).param("r",revision).query(String.class).single());return new FlowReadiness(s).inspect(d,auth.getName(),false);}
 @PostMapping("/{id}/route-preview") @PreAuthorize("hasAuthority('workflow:start')") @Transactional(readOnly=true)
 public Map<String,Object> preview(@PathVariable String id,@Valid @RequestBody Input in,Authentication auth){
  s.policy.lockUse();var visible=s.startSchema(id,in.version(),in.revision(),auth.getName());var d=s.models.parse(s.db.sql("SELECT definition::text FROM workflow_current_release WHERE workflow_id=:id AND version=:v AND revision=:r").param("id",id).param("v",in.version()).param("r",in.revision()).query(String.class).single());
  var previous=new LinkedHashMap<String,Object>();if(in.recordId()!=null){var record=s.record(in.recordId(),false);s.owner(record,auth.getName(),false);if(!record.get("model_id").equals(d.get("modelId"))||integer(record,"schema_version")!=((Number)d.get("modelVersion")).intValue())throw missing();previous.putAll(s.models.parse(record.get("data_json")));}
  var keys=new HashSet<>(ModelSchema.fields(visible).stream().map(f->(String)f.get("key")).toList());if(!keys.containsAll(in.data().keySet()))throw ModelSchema.bad("预览包含不可见字段");
  Map<String,Object> data=new LinkedHashMap<>(previous);for(var field:ModelSchema.fields(visible)){String key=(String)field.get("key");if(Boolean.TRUE.equals(field.get("readOnly"))&&in.data().containsKey(key)&&!ModelSchema.equivalent(in.data().get(key),previous.get(key)))throw ModelSchema.bad("预览不能更改只读字段");}data.putAll(in.data());data=s.modelAccess.visible((String)d.get("modelId"),auth.getName(),data);
  // Shape validation only: preview never executes hooks, scripts or remote commands.
  var previewValues=new LinkedHashMap<String,Object>();for(String key:keys)if(data.containsKey(key))previewValues.put(key,data.get(key));var typed=ModelSchema.data(visible,previewValues,true);return routes.graph(d,new FlowParticipants.Context(auth.getName(),null,typed,s.schema(d)),null,keys);
 }
 @GetMapping("/runs/{id}/route-preview") @PreAuthorize("hasAnyAuthority('workflow:read','workflow:tasks')")
 public Map<String,Object> running(@PathVariable UUID id,@RequestParam(required=false) String taskId,Authentication auth){
  var detail=s.detail(id,auth.getName(),taskId);if(Boolean.TRUE.equals(detail.get("copied")))throw missing();var r=s.run(id,false);var d=s.models.parse(r.get("definition_json"));var data=ModelSchema.cast(detail.get("data"));return routes.graph(d,new FlowParticipants.Context((String)r.get("applicant"),id,data,s.schema(d)),r,new HashSet<>(data.keySet()));
 }
}
