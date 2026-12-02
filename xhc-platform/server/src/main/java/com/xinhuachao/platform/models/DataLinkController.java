package com.xinhuachao.platform.models;
import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.workflow.FlowService;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

@RestController @RequestMapping("/api/form-links") public class DataLinkController {
 final ModelService s;final ModelAccessService access;final FlowService flows;final DataLinkService links;
 public DataLinkController(ModelService s,ModelAccessService access,FlowService flows,DataLinkService links){this.s=s;this.access=access;this.flows=flows;this.links=links;}
 public record Resolve(@NotBlank String modelId,@Min(1) int modelVersion,UUID recordId,UUID runId,String taskId,String workflowId,Integer workflowVersion,Integer workflowRevision,@NotEmpty @Size(max=256) Set<String> changed,@NotNull @Size(max=256) Map<String,Object> data){}
 @PostMapping("/resolve") @Transactional public Map<String,Object> resolve(@Valid @RequestBody Resolve in,Authentication auth){
  s.policy.lockUse();String user=auth.getName();Map<String,Object> schema;Map<String,Object> detail=null;UUID record=in.recordId();
  if(in.runId()!=null){detail=flows.detail(in.runId(),user,in.taskId());record=UUID.fromString(detail.get("record_id").toString());if(!Boolean.TRUE.equals(detail.get("canApprove"))||!in.modelId().equals(detail.get("modelId"))||in.modelVersion()!=((Number)detail.get("modelVersion")).intValue())throw missing();schema=cast(detail.get("schema"));}
  else if(in.workflowId()!=null){if(in.workflowVersion()==null)throw bad("缺少流程版本");schema=flows.startSchema(in.workflowId(),in.workflowVersion(),in.workflowRevision()==null?0:in.workflowRevision(),user);var row=s.db.sql("SELECT definition->>'modelId' AS model,(definition->>'modelVersion')::int AS version FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",in.workflowId()).param("v",in.workflowVersion()).query().singleRow();if(!in.modelId().equals(row.get("model"))||in.modelVersion()!=integer(row,"version"))throw missing();if(in.recordId()!=null)access.record(in.modelId(),in.recordId(),user,true,false);}
  else if(in.recordId()!=null){var r=access.record(in.modelId(),in.recordId(),user,true,false);if(integer(r,"schema_version")!=in.modelVersion()||!Set.of("DRAFT","RETURNED","WITHDRAWN").contains(r.get("approval_status"))||Boolean.TRUE.equals(r.get("archived")))throw stale();schema=access.schema(in.modelId(),user,s.parse(s.release(in.modelId(),in.modelVersion()).get("schema_json")));}
  else{s.require(user,"records:read","records:write","model:"+in.modelId()+":read","model:"+in.modelId()+":create");if(integer(s.model(in.modelId(),false),"published_version")!=in.modelVersion())throw stale();schema=access.schema(in.modelId(),user,s.parse(s.release(in.modelId(),in.modelVersion()).get("schema_json")));}
  var keys=fields(schema).stream().map(f->f.get("key")).toList();if(!keys.containsAll(in.changed())||!keys.containsAll(in.data().keySet()))throw bad("联动包含不可访问字段");
  var ctx=new LinkedHashMap<String,Object>();if(record!=null){ctx.put("recordId",record.toString());if(in.runId()!=null)ctx.put("runId",in.runId().toString());ctx.put("actor",user);ctx.put("initiatedBy",user);ctx.put("schema",schema);ctx.put("nodeId",detail==null?"napplication":detail.get("nodeId"));ctx.put("nodeName",detail==null?"申请填写":detail.get("nodeName"));ctx.put("taskId",in.taskId());ctx.put("phase","FIELD_CHANGE");ctx.put("trust","PREVIEW");}try(var trace=s.trace.open(ctx)){
  var checked=data(schema,in.data(),true);var result=links.apply(schema,checked,Map.of(),user,new HashSet<>(in.changed()));var patch=new LinkedHashMap<String,Object>();for(var entry:data(schema,result.data(),true).entrySet())if(!equivalent(entry.getValue(),checked.get(entry.getKey())))patch.put(entry.getKey(),entry.getValue());
  if(com.xinhuachao.platform.audit.AuditContext.current()!=null)com.xinhuachao.platform.audit.AuditContext.current().details.putAll(Map.of("modelId",in.modelId(),"modelVersion",in.modelVersion(),"changedFieldCount",in.changed().size(),"filledFieldCount",patch.size(),"valuesOmitted",true));
  return Map.of("patch",patch,"fileRecords",result.fileRecords());}
 }
}
