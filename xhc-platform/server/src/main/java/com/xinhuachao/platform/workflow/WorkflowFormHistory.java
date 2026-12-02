package com.xinhuachao.platform.workflow;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;

/** Historical business values: monitoring scope AND current record/field rights. */
@RestController @RequestMapping("/api/admin/flow-operations/monitor/{run}/form-history")
@PreAuthorize("hasAuthority('flows:monitor')")
public class WorkflowFormHistory {
 private final FlowService f;public WorkflowFormHistory(FlowService f){this.f=f;}
 private Map<String,Object> authorize(UUID id,String user){f.policy.lockUse();var run=f.run(id,false);WorkflowMonitor.require(f,run,user,false);var rec=f.record((UUID)run.get("record_id"),false);f.modelAccess.record((String)rec.get("model_id"),(UUID)rec.get("id"),user,false,false);return run;}
 private static final String FROM="FROM workflow_form_event e WHERE e.record_id=:record AND (e.run_id=:run OR (e.run_id IS NULL AND e.created_at<=coalesce((SELECT min(created_at) FROM workflow_form_event WHERE run_id=:run AND kind='START'),:started)))";
 private Map<String,Object> params(Map<String,Object> run){return new HashMap<>(Map.of("record",run.get("record_id"),"run",run.get("id"),"started",run.get("created_at")));}
 @GetMapping @Transactional public Map<String,Object> list(@PathVariable UUID run,@RequestParam(defaultValue="") String node,@RequestParam(defaultValue="") String kind,@RequestParam(defaultValue="") String trust,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){
  var r=authorize(run,auth.getName());if(node.length()>80||kind.length()>40||!Set.of("","COMMITTED","PREVIEW","CLIENT_REPORTED").contains(trust))throw bad("历史筛选参数无效");var p=params(r);p.put("node",node);p.put("kind",kind);p.put("trust",trust);
  var result=Pages.query(f.db,"e.id,e.node_id,e.node_name,e.task_id,e.actor,e.initiated_by,e.kind,e.trust,e.workflow_version,e.workflow_revision,e.created_at",FROM+" AND (:node='' OR e.node_id=:node) AND (:kind='' OR e.kind=:kind) AND (:trust='' OR e.trust=:trust)","e.id DESC",p,page,pageSize);
  result.put("nodes",f.db.sql("SELECT node_id AS id,max(node_name) AS name,count(*) AS total "+FROM+" GROUP BY node_id ORDER BY min(e.id)").params(params(r)).query().listOfRows());
  result.put("completeFromStart",f.db.sql("SELECT EXISTS(SELECT 1 FROM workflow_form_event WHERE run_id=:r AND kind='START')").param("r",run).query(Boolean.class).single());return result;
 }
 @GetMapping("/{event}") @Transactional public Map<String,Object> detail(@PathVariable UUID run,@PathVariable long event,Authentication auth){
  var r=authorize(run,auth.getName());var p=params(r);p.put("event",event);var row=f.db.sql("SELECT e.*,e.schema_snapshot::text AS schema_json,e.node_modes::text AS modes_json,e.before_data::text AS before_json,e.after_data::text AS after_json,e.metadata::text AS meta_json "+FROM+" AND e.id=:event").params(p).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);
  var schema=f.models.parse(row.get("schema_json"));var before=f.models.parse(row.get("before_json"));var after=f.models.parse(row.get("after_json"));var modes=f.models.parse(row.get("modes_json"));var rec=f.record((UUID)r.get("record_id"),false);var currentFields=f.modelAccess.fields((String)rec.get("model_id"),auth.getName());
  var definition=f.models.parse(r.get("definition_json"));var currentNode=FlowService.configuredNodes(definition).stream().filter(n->n.get("id").equals(row.get("node_id"))||"revision".equals(row.get("node_id"))&&"napplication".equals(n.get("id"))).findFirst();
  Map<String,Object> currentModes=currentNode.isPresent()?cast(currentNode.get().get("fields")):Map.of();
  var currentSchema=currentNode.isPresent()?f.nodeSchema(definition,currentNode.get()):f.schema(definition);var currentConfig=currentSchema.get("presentation") instanceof Map<?,?>?cast(currentSchema.get("presentation")):Map.<String,Object>of();var currentBefore=FormPresentation.evaluate(currentSchema,currentConfig,before).modes();var currentAfter=FormPresentation.evaluate(currentSchema,currentConfig,after).modes();
  var config=schema.get("presentation") instanceof Map<?,?>?cast(schema.get("presentation")):Map.<String,Object>of();var oldModes=FormPresentation.evaluate(schema,config,before).modes();var newModes=FormPresentation.evaluate(schema,config,after).modes();
  var visible=new LinkedHashSet<String>();var fields=new ArrayList<Map<String,Object>>();var changes=new ArrayList<Map<String,Object>>();
  for(var field:fields(schema)){String key=(String)field.get("key");if("section".equals(field.get("type"))||Boolean.TRUE.equals(field.get("hidden"))||"HIDDEN".equals(currentFields.get(key))||"HIDDEN".equals(modes.get(key))||"HIDDEN".equals(currentModes.get(key))||"HIDDEN".equals(oldModes.get(key))||"HIDDEN".equals(newModes.get(key))||"HIDDEN".equals(currentBefore.get(key))||"HIDDEN".equals(currentAfter.get(key)))continue;visible.add(key);var item=new LinkedHashMap<String,Object>();item.put("key",key);item.put("label",field.get("label"));item.put("type",field.get("type"));Object oldValue=before.get(key),newValue=after.get(key);if("subtable".equals(field.get("type"))){var hidden=new HashSet<String>();for(var source:List.of(oldModes,newModes,currentBefore,currentAfter))source.forEach((path,mode)->{if(mode.equals("HIDDEN")&&path.startsWith(key+"["))hidden.add(path);});oldValue=redactRows(key,oldValue,hidden);newValue=redactRows(key,newValue,hidden);item.put("columns",fields(config(field)).stream().map(c->Map.of("key",c.get("key"),"label",c.get("label"))).toList());}item.put("before",oldValue);item.put("after",newValue);item.put("change",equivalent(oldValue,newValue)?"UNCHANGED":FormPresentation.empty(newValue)?"CLEAR":FormPresentation.empty(oldValue)?"FILL":"MODIFY");fields.add(item);if(!"UNCHANGED".equals(item.get("change")))changes.add(item);}
  var meta=f.models.parse(row.get("meta_json"));boolean restricted=meta.get("fields") instanceof List<?> keys&&!visible.containsAll(keys);if(restricted){meta=Map.of("restricted",true);changes.clear();fields.clear();}
  if(row.get("kind").toString().startsWith("SCRIPT_")){fields.clear();changes.clear();}var out=new LinkedHashMap<String,Object>();for(String k:List.of("id","node_id","node_name","task_id","actor","initiated_by","kind","trust","workflow_version","workflow_revision","created_at"))out.put(k,row.get(k));out.put("fields",fields);out.put("changes",changes);out.put("metadata",meta);out.put("restricted",restricted);out.put("attachmentDownloads",false);if(meta.get("executionId") instanceof String execution&&!execution.isBlank())out.put("actionProgress",f.db.sql("SELECT e.outcome,j.status,j.attempts,j.last_code,j.http_status,j.finished_at FROM business_action_execution e LEFT JOIN integration_job j ON j.execution_id=e.id WHERE e.id=:e AND e.record_id=:r").param("e",UUID.fromString(execution)).param("r",r.get("record_id")).query().listOfRows().stream().findFirst().orElse(null));return out;
 }
 private Object redactRows(String key,Object value,Set<String> hidden){if(!(value instanceof List<?> rows))return value;var safe=new ArrayList<Map<String,Object>>();for(int i=0;i<rows.size();i++){var row=new LinkedHashMap<>(cast(rows.get(i)));final String prefix=key+"["+i+"].";row.keySet().removeIf(column->hidden.contains(prefix+column));safe.add(row);}return safe;}

}
