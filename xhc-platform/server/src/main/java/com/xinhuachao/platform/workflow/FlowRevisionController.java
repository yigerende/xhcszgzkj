package com.xinhuachao.platform.workflow;

import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.flowable.engine.ProcessEngine;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** A business version can have append-only revisions. Active instances migrate
 * atomically; completed instances and all previous evidence keep their snapshot. */
@RestController @RequestMapping("/api/admin/flow-designs")
@PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:revise')")
public class FlowRevisionController {
 private final FlowService s;private final ProcessEngine engine;
 public FlowRevisionController(FlowService s,ProcessEngine engine){this.s=s;this.engine=engine;}
 public record Preview(@Min(1) int version,@Min(1) int targetVersion){}
 public record Apply(@Min(1) int version,@Min(1) int targetVersion,@NotBlank String token,@NotBlank @Size(max=300) String reason){}
 private record Plan(Map<String,Object> design,Map<String,Object> release,List<Map<String,Object>> runs,List<Map<String,Object>> impacts,List<String> blockers,String token){}
 private Plan plan(String id,int draftVersion,int target){
  var draft=s.design(id,true);if(integer(draft,"version")!=draftVersion)throw stale();var d=s.models.parse(draft.get("definition_json"));s.validate(d,true);
  var release=s.db.sql("SELECT *,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",target).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);
  var old=s.models.parse(release.get("definition_json"));var blockers=new ArrayList<String>();
  if(!Objects.equals(old.get("modelId"),d.get("modelId")))blockers.add("当前版本不能更换业务模型，请创建新版本。");
  var runs=s.db.sql("SELECT id FROM workflow_run WHERE workflow_id=:id AND workflow_version=:v AND status IN ('PENDING','RETURNED') ORDER BY id FOR UPDATE").param("id",id).param("v",target).query(UUID.class).list().stream().map(r->s.run(r,true)).toList();
  if(!runs.isEmpty()&&!Objects.equals(old.get("modelVersion"),d.get("modelVersion"))&&!FlowModelUpdate.sameDataContract(s.schema(old),s.schema(d)))blockers.add("当前版本有运行中的单据，目标建模改变了字段结构或数据规则。请先创建新流程版本，再更新建模；原实例继续原版本。");
  var impacts=new ArrayList<Map<String,Object>>();var fingerprint=new StringBuilder(id+":"+draftVersion+":"+target+":"+release.get("revision"));
  for(var n:nodes(d))if(s.people.staticNode(n))fingerprint.append(new TreeSet<>(s.people.resolve(map(n.get("approver")))));
  var newIds=nodes(d).stream().map(n->(String)n.get("id")).toList();
  for(var r:runs){
   var task=s.current(r);var rec=s.record((UUID)r.get("record_id"),true);String issue="";
   if((hasBranches(old)||hasBranches(d))&&!Objects.equals(route(old),route(d)))issue="运行实例的分支结构已变化，请先创建新版本；出口条件、节点模板和兼容动作可直接更新当前版本";
   else if(task==null)issue="没有可迁移的当前任务";
   else if(!"revision".equals(task.getTaskDefinitionKey())){
    String node=task.getTaskDefinitionKey();var oldIds=nodes(s.models.parse(r.get("definition_json"))).stream().map(n->(String)n.get("id")).toList();
    int a=oldIds.indexOf(node),b=newIds.indexOf(node);
    if(b<0)issue="当前节点被删除，请保留此节点或发布新版本";
    else if(a<0||!oldIds.subList(0,a).equals(newIds.subList(0,b)))issue="当前节点之前的路径发生增删或重排，不能自动迁移";
    else {var before=s.node(r,task);var after=nodes(d).get(b);String mode=(String)before.getOrDefault("approvalMode","ANY");if(!mode.equals(after.getOrDefault("approvalMode","ANY")))issue="运行节点不能切换多人办理模式，请发布新版本";
     else if(!mode.equals("ANY")&&(!Objects.equals(before.get("approver"),after.get("approver"))||!Objects.equals(before.get("approverPolicy"),after.get("approverPolicy"))))issue="运行中的会签人员已经固定；请在后续节点调整或发布新版本";
     else {var resolved=s.people.resolveNode(after,s.people.context(r,s.models.parse(rec.get("data_json"))));if(mode.equals("ANY")&&task.getAssignee()==null&&resolved.users().isEmpty())issue="新配置无法解析当前审批人";fingerprint.append(resolved.users());}
    }

   }
   for(var active:s.active(r))if(!active.getTaskDefinitionKey().equals("revision")){var before=s.node(r,active);var after=nodes(d).stream().filter(n->n.get("id").equals(active.getTaskDefinitionKey())).findFirst();if(after.isEmpty()||!before.getOrDefault("kind","APPROVAL").equals(after.get().getOrDefault("kind","APPROVAL"))||!before.getOrDefault("approvalMode","ANY").equals(after.get().getOrDefault("approvalMode","ANY")))issue="运行中的节点不能删除或更换节点及办理类型";else if(!"ANY".equals(before.getOrDefault("approvalMode","ANY"))&&(!Objects.equals(before.get("approver"),after.get().get("approver"))||!Objects.equals(before.get("approverPolicy"),after.get().get("approverPolicy"))))issue="运行中的会签人员策略不能更换";else if("ANY".equals(after.get().getOrDefault("approvalMode","ANY"))&&active.getAssignee()==null){var resolved=s.people.resolveNode(after.get(),s.people.context(r,s.models.parse(rec.get("data_json"))));if(resolved.users().isEmpty())issue="新配置无法解析运行分支的审批人";fingerprint.append(active.getTaskDefinitionKey()).append(resolved.users());}}
   for(var active:s.active(r))if(!active.getTaskDefinitionKey().equals("revision")){var before=s.node(r,active);var after=nodes(d).stream().filter(n->n.get("id").equals(active.getTaskDefinitionKey())).findFirst().orElse(Map.of());if((FlowOperatorPlan.configured(before)||FlowOperatorPlan.configured(after))&&(!Objects.equals(before.get("approver"),after.get("approver"))||!Objects.equals(before.get("approverPolicy"),after.get("approverPolicy"))))issue="运行中的操作人规则及批次已固定，请发布新版本";}
   if(r.get("paused_at")!=null)issue="流程已暂停，请先恢复后再修订";
   if(!issue.isEmpty())blockers.add(r.get("id")+"："+issue);
   var item=new LinkedHashMap<String,Object>();item.put("id",r.get("id"));item.put("status",r.get("status"));item.put("nodeName",task==null?"任务异常":task.getName());item.put("compatible",issue.isEmpty());item.put("issue",issue);impacts.add(item);
   fingerprint.append('|').append(r.get("id")).append(':').append(r.get("version")).append(':').append(rec.get("version")).append(':').append(s.active(r).stream().map(t->t.getId()+":"+t.getAssignee()).sorted().toList());
  }
  return new Plan(draft,release,runs,impacts,blockers,hash(fingerprint.toString()));
 }
 private boolean hasBranches(Map<String,Object> d){return d.containsKey("connections")||d.get("routing") instanceof List<?> list&&list.stream().anyMatch(v->v instanceof Map<?,?> m&&m.containsKey("branches"));}
 static Object route(Map<String,Object> d){
  if(d.get("connections") instanceof List<?> edges)return edges.stream().map(raw->{var e=map(raw);return Map.of("id",e.get("id"),"from",e.get("from"),"to",e.get("to"));}).sorted(Comparator.comparing(e->e.get("id").toString())).toList();
  return routeSteps(d.getOrDefault("routing",nodes(d).stream().map(n->Map.of("node",n.get("id"))).toList()));
 }
 private static Object routeSteps(Object raw){return ((List<?>)raw).stream().map(item->{var step=map(item);if(step.containsKey("node"))return Map.of("node",step.get("node"));var out=new LinkedHashMap<String,Object>();for(String key:List.of("id","type"))if(step.containsKey(key))out.put(key,step.get(key));out.put("branches",((List<?>)step.get("branches")).stream().map(b->{var branch=map(b);return Map.of("id",branch.get("id"),"steps",routeSteps(branch.get("steps")));}).toList());return out;}).toList();}
 private String hash(String value){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}}
 public record Current(@Min(1) int version,@Min(1) int targetVersion,@Min(1) int activeVersion,@NotBlank @Size(max=100) String name,@NotNull Map<String,Object> definition){}
 @PostMapping("/{id}/current-config") @Transactional
 @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write') and hasAuthority('flows:revise')")
 public Map<String,Object> updateCurrent(@PathVariable String id,@Valid @RequestBody Current in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:write","flows:revise");var row=s.design(id,true);
  if(integer(row,"version")!=in.version()||integer(row,"published_version")!=in.activeVersion())throw stale();
  text(in.name().trim(),100);s.validate(in.definition(),true);
  var release=s.db.sql("SELECT name,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",in.targetVersion()).query().listOfRows().stream().findFirst().orElseThrow(com.xinhuachao.platform.models.ModelService::missing);
  boolean same=release.get("name").equals(in.name().trim())&&s.models.parse(release.get("definition_json")).equals(in.definition());
  boolean sameDraft=row.get("name").equals(in.name().trim())&&s.models.parse(row.get("definition_json")).equals(in.definition());
  if(same&&sameDraft)return s.config(row);
  s.db.sql("UPDATE workflow_design SET name=:name,definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("name",in.name().trim()).param("d",s.json.writeValueAsString(in.definition())).param("u",auth.getName()).param("id",id).update();
  if(same)return s.config(s.design(id,false));
  var p=plan(id,in.version()+1,in.targetVersion());if(!p.blockers().isEmpty())throw FlowService.conflict(p.blockers().getFirst());
  return apply(id,new Apply(in.version()+1,in.targetVersion(),p.token(),"配置编辑自动生效"),auth);
 }
 @PostMapping("/{id}/revision-preview") @Transactional
 public Map<String,Object> preview(@PathVariable String id,@Valid @RequestBody Preview in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:revise");var p=plan(id,in.version(),in.targetVersion());
  return Map.of("token",p.token(),"targetVersion",in.targetVersion(),"currentRevision",integer(p.release(),"revision"),"nextRevision",integer(p.release(),"revision")+1,"affectedCount",p.runs().size(),"instances",p.impacts(),"blockers",p.blockers(),"compatible",p.blockers().isEmpty());
 }
 @PostMapping("/{id}/revise") @Transactional
 public Map<String,Object> apply(@PathVariable String id,@Valid @RequestBody Apply in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:revise");var p=plan(id,in.version(),in.targetVersion());
  if(!p.token().equals(in.token()))throw FlowService.conflict("运行实例、配置或审批人员已变化，请重新预检影响范围");
  if(!p.blockers().isEmpty())throw FlowService.conflict(p.blockers().getFirst());
  var d=s.models.parse(p.design().get("definition_json"));int revision=integer(p.release(),"revision")+1;
  String key="configured_"+id;var deployment=s.repository.createDeployment().name((String)p.design().get("name")).addBpmnModel(key+".bpmn20.xml",bpmn(key,(String)p.design().get("name"),d)).deploy();
  String process=s.repository.createProcessDefinitionQuery().deploymentId(deployment.getId()).singleResult().getId();
  for(var r:p.runs())if(engine.getProcessMigrationService().createProcessInstanceMigrationBuilder().migrateToProcessDefinition(process).validateMigration((String)r.get("process_id")).hasErrors())throw FlowService.conflict("流程引擎校验未通过，未应用任何修订；请检查当前节点或发布新版本");
  s.db.sql("INSERT INTO workflow_release_revision(workflow_id,version,revision,name,definition,process_definition_id,published_by,reason) VALUES (:id,:v,:r,:name,CAST(:d AS jsonb),:p,:u,:reason)")
   .param("id",id).param("v",in.targetVersion()).param("r",revision).param("name",p.design().get("name")).param("d",p.design().get("definition_json")).param("p",process).param("u",auth.getName()).param("reason",in.reason().trim()).update();
  for(var r:p.runs()){
   UUID run=(UUID)r.get("id");var task=s.current(r);String node=task.getTaskDefinitionKey();var rec=s.record((UUID)r.get("record_id"),true);
   s.db.sql("UPDATE workflow_run SET workflow_revision=:r,version=version+1 WHERE id=:id").param("r",revision).param("id",run).update();
   // Flowable retains the current activity and history, changing its deployed definition.
   engine.getProcessMigrationService().createProcessInstanceMigrationBuilder().migrateToProcessDefinition(process).withProcessInstanceVariables(variables(d,s.models.parse(rec.get("data_json")))).migrate((String)r.get("process_id"));
   var current=s.current(r);if(current==null||!node.equals(current.getTaskDefinitionKey()))throw FlowService.conflict("迁移后的节点不一致，修订已回滚");
   r.put("definition_json",p.design().get("definition_json"));
   if(!node.equals("revision")){
    for(var currentTask:s.active(r)){
     var n=nodes(d).stream().filter(x->currentTask.getTaskDefinitionKey().equals(x.get("id"))).findFirst().orElseThrow();
     if(currentTask.getAssignee()==null&&!s.tasks.getIdentityLinksForTask(currentTask.getId()).stream().anyMatch(l->"candidate".equals(l.getType())&&l.getUserId()!=null&&s.monitoredCandidate(r,currentTask,l.getUserId()))){s.tasks.getIdentityLinksForTask(currentTask.getId()).stream().filter(l->"candidate".equals(l.getType())&&l.getUserId()!=null).forEach(l->s.tasks.deleteCandidateUser(currentTask.getId(),l.getUserId()));
      s.people.resolveNode(n,s.people.context(r,s.models.parse(rec.get("data_json")))).users().forEach(u->{s.tasks.addCandidateUser(currentTask.getId(),u);s.messages.send("TASK",u,"审批流程已修订","请查看更新后的审批节点。",run,"revise:"+run+":"+revision+":"+u);});}
     var renamed=s.tasks.createTaskQuery().taskId(currentTask.getId()).singleResult();renamed.setName((String)n.get("name"));s.tasks.saveTask(renamed);
    }
   }
   try(var trace=s.models.trace.open((UUID)rec.get("id"),run,auth.getName(),node,"流程配置更新",task.getId(),"CONFIG_UPDATE",s.schema(d),Map.of())){
    s.db.sql("UPDATE model_record SET schema_version=:schema,version=version+1,updated_at=now() WHERE id=:id").param("schema",d.get("modelVersion")).param("id",r.get("record_id")).update();
    s.models.trace.snapshot((UUID)rec.get("id"),"CONFIG_UPDATE",Map.of("workflowVersion",in.targetVersion(),"revision",revision,"modelVersion",d.get("modelVersion")));
   }
   s.db.sql("INSERT INTO workflow_revision_application(workflow_id,workflow_version,revision,run_id,previous_revision,node_id,actor) VALUES (:flow,:v,:r,:run,:old,:node,:u)")
    .param("flow",id).param("v",in.targetVersion()).param("r",revision).param("run",run).param("old",r.get("workflow_revision")).param("node",node).param("u",auth.getName()).update();
   s.event("revision-applied",run.toString(),"应用流程原版本修订",Map.of("workflowVersion",in.targetVersion(),"previousRevision",r.get("workflow_revision"),"revision",revision,"nodeId",node,"completedHistoryPreserved",true));
  }
  s.db.sql("UPDATE workflow_design SET version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("u",auth.getName()).update();
  s.audit.record(op("config","流程引擎","flow:revise","修订原流程版本并迁移运行实例","workflow-design",id),"流程版本修订",List.of(),Map.of("workflowVersion",in.targetVersion(),"revision",revision,"affectedCount",p.runs().size(),"reasonStoredInRevision",true,"configurationValuesOmitted",true));
  return s.config(s.design(id,false));
 }
 @GetMapping("/{id}/revisions")
 public List<Map<String,Object>> history(@PathVariable String id){return s.db.sql("SELECT version,revision,name,published_by,published_at,reason FROM workflow_snapshot WHERE workflow_id=:id ORDER BY version DESC,revision DESC").param("id",id).query().listOfRows();}
}
