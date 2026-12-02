package com.xinhuachao.platform.workflow;

import java.util.*;
import org.flowable.task.api.Task;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.collaboration.CollaborationSupport;
import com.xinhuachao.platform.collaboration.CalendarController;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Administrative observation and intervention; never impersonates an approver. */
@RestController
@RequestMapping("/api/admin/flow-operations/monitor")
@PreAuthorize("hasAuthority('flows:monitor')")
public class WorkflowMonitor {
 final FlowService f; final CollaborationSupport s; final WorkflowOperationsAdmin ops;
 public WorkflowMonitor(FlowService f,CollaborationSupport s,WorkflowOperationsAdmin ops){this.f=f;this.s=s;this.ops=ops;}
 static List<String> scopes(FlowService f,String user){
  var grants=f.policy.permissions(user);
  if(!grants.contains("flows:monitor"))return List.of("");
  var ids=grants.stream().filter(p->p.startsWith("flow:")&&p.endsWith(":monitor")).map(p->p.substring(5,p.length()-8)).toList();
  return ids.isEmpty()?List.of(""):ids;
 }
 static void require(FlowService f,Map<String,Object> run,String actor,boolean write){
  f.models.require(actor,"flows:monitor");
  if(!f.policy.permissions(actor).contains("flow:"+run.get("workflow_id")+":monitor"))throw missing();
  if(write)f.models.require(actor,"flows:intervene","flow:"+run.get("workflow_id")+":intervene");
 }
 private boolean canIntervene(Map<String,Object> r,String actor){return f.policy.permissions(actor).containsAll(Set.of("flows:intervene","flow:"+r.get("workflow_id")+":intervene"));}
 private static final String BASE="""
  FROM workflow_run r
  JOIN workflow_release v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version
  LEFT JOIN workflow_release_revision rv ON rv.workflow_id=r.workflow_id AND rv.version=r.workflow_version AND rv.revision=r.workflow_revision
  JOIN model_record m ON m.id=r.record_id JOIN app_user u ON u.username=r.applicant
  LEFT JOIN org_unit o ON o.id=m.owner_org
  LEFT JOIN (
   SELECT t.proc_inst_id_,count(*) AS task_count,string_agg(DISTINCT t.name_, '、') AS node_names,
     min(t.create_time_) AS entered_at,min(c.due_at) AS due_at,
     coalesce(bool_or(c.due_at<coalesce(active_run.paused_at,now())),false) AS overdue,
     string_agg(DISTINCT coalesce(t.assignee_,candidates.people,''),'、') AS operators
   FROM act_ru_task t JOIN workflow_run active_run ON active_run.process_id=t.proc_inst_id_
   LEFT JOIN workflow_task_clock c ON c.task_id=t.id_
   LEFT JOIN LATERAL (SELECT string_agg(l.user_id_,'、' ORDER BY l.user_id_) AS people FROM act_ru_identitylink l WHERE l.task_id_=t.id_ AND l.type_='candidate') candidates ON true
   GROUP BY t.proc_inst_id_
  ) live ON live.proc_inst_id_=r.process_id
  LEFT JOIN LATERAL (SELECT e.outcome,e.reason_code,e.created_at,coalesce(e.details->>'flowFailure','OTHER') AS kind FROM audit_event e WHERE e.object_type='workflow-run' AND e.resource_id=r.id::text AND e.action IN ('flow:decision','flow:resubmit','flow:transfer','flow:withdraw','flow:reclaim') AND e.stage IN ('RESULT','RESPONSE') AND e.outcome IN ('SUCCESS','FAILURE') ORDER BY e.id DESC LIMIT 1) attempt ON true
  LEFT JOIN LATERAL (
   SELECT count(*) AS unresolved FROM integration_job j
   JOIN business_action_execution e ON e.id=j.execution_id
   WHERE :inspectJobs AND j.record_id=r.record_id AND j.status IN ('FAILED','BLOCKED','UNKNOWN')
   AND (starts_with(e.request_key,'exit:'||r.id::text||':') OR EXISTS (
    SELECT 1 FROM workflow_form_event h WHERE h.run_id=r.id AND h.kind='HOOK'
    AND h.trust='COMMITTED' AND h.metadata->>'executionId'=e.id::text))
  ) jobs ON true
  WHERE r.deleted_at IS NULL AND r.workflow_id IN (:scopes)
  """;
 private String filter(Map<String,String> query,Map<String,Object> p,String actor){
  p.put("inspectJobs",f.policy.permissions(actor).contains("connectors:read"));
  p.put("scopes",scopes(f,actor));p.put("q",s.text(query.getOrDefault("q",""),100,true));
  p.put("flow",s.text(query.getOrDefault("workflowId",""),40,true));
  String state=query.getOrDefault("status","");
  if(!Set.of("","PENDING","PAUSED","RETURNED","APPROVED","REJECTED","WITHDRAWN","TERMINATED").contains(state))throw bad("流程状态无效");
  p.put("status",state);p.put("person",s.text(query.getOrDefault("person",""),64,true));
  String from=BASE+" AND (:flow='' OR r.workflow_id=:flow) AND (:status='' OR (:status='PAUSED' AND r.paused_at IS NOT NULL) OR (r.status=:status AND r.paused_at IS NULL))";
  from+=" AND (:q='' OR strpos(lower(concat_ws(' ',coalesce(rv.name,v.name),m.number,r.id)),lower(:q))>0) AND (:person='' OR strpos(lower(concat_ws(' ',r.applicant,u.display_name,live.operators)),lower(:person))>0)";
  String issue=query.getOrDefault("issue","");if(!Set.of("","OVERDUE","NO_TASK","FAILED","ROUTING","LINKAGE","INTERFACE").contains(issue))throw bad("异常类型无效");
  if(issue.equals("INTERFACE")){f.models.require(actor,"connectors:read");from+=" AND jobs.unresolved>0";}
  if(issue.equals("OVERDUE"))from+=" AND live.overdue AND r.paused_at IS NULL";
  if(issue.equals("NO_TASK"))from+=" AND r.status IN ('PENDING','RETURNED') AND coalesce(live.task_count,0)=0";
  if(Set.of("FAILED","ROUTING","LINKAGE").contains(issue)){from+=" AND attempt.outcome='FAILURE' AND r.status IN ('PENDING','RETURNED')";if(!issue.equals("FAILED")){p.put("issueKind",issue);from+=" AND attempt.kind=:issueKind";}}
  for(String key:List.of("from","to")){String raw=query.getOrDefault(key,"");if(!raw.isBlank()){java.time.LocalDate date;try{date=java.time.LocalDate.parse(raw);}catch(Exception e){throw bad("日期格式无效");}p.put(key,java.sql.Timestamp.from((key.equals("to")?date.plusDays(1):date).atStartOfDay(java.time.ZoneId.of("Asia/Shanghai")).toInstant()));from+=" AND r.created_at"+(key.equals("from")?">=":"<")+":"+key;}}
  return from;
 }
 @GetMapping public Map<String,Object> list(@RequestParam Map<String,String> query,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){
  var p=new HashMap<String,Object>();String from=filter(query,p,auth.getName());
  return Pages.query(f.db,"r.id,r.workflow_id,coalesce(rv.name,v.name) AS name,r.version,r.workflow_version,r.workflow_revision,r.record_id,m.number AS record_number,r.applicant,u.display_name AS applicant_name,o.name AS department,r.status,r.paused_at,r.created_at,r.completed_at,coalesce(live.task_count,0) AS task_count,live.node_names,live.entered_at,live.due_at,coalesce(live.overdue,false) AS overdue,live.operators,CASE WHEN attempt.outcome='FAILURE' THEN attempt.kind END AS recent_failure,jobs.unresolved AS interface_issues,attempt.created_at AS last_attempt_at,extract(epoch FROM (coalesce(r.completed_at,now())-r.created_at))::bigint AS elapsed_seconds",from,"r.created_at DESC,r.id DESC",p,page,pageSize);
 }
 @GetMapping("/summary") public Map<String,Object> summary(@RequestParam Map<String,String> query,Authentication auth){
  var p=new HashMap<String,Object>();String from=filter(query,p,auth.getName());
  return f.db.sql("SELECT count(*) AS total,count(*) FILTER(WHERE attempt.outcome='FAILURE' AND r.status IN ('PENDING','RETURNED')) AS failed,count(*) FILTER(WHERE r.status='PENDING' AND r.paused_at IS NULL) AS pending,count(*) FILTER(WHERE r.paused_at IS NOT NULL) AS paused,count(*) FILTER(WHERE live.overdue AND r.paused_at IS NULL) AS overdue,count(*) FILTER(WHERE r.status='RETURNED') AS returned,count(*) FILTER(WHERE r.status IN ('APPROVED','REJECTED','WITHDRAWN','TERMINATED')) AS ended "+from).params(p).query().singleRow();
 }
 @GetMapping("/flows") public Map<String,Object> flows(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q,Authentication auth){
  return Pages.query(f.db,"id,name","FROM workflow_design WHERE deleted_at IS NULL AND id IN (:scopes) AND (:q='' OR strpos(lower(name),lower(:q))>0)","name,id",Map.of("scopes",scopes(f,auth.getName()),"q",s.text(q,100,true)),page,pageSize);
 }
 @GetMapping("/{id}") public Map<String,Object> detail(@PathVariable UUID id,Authentication auth){
  var r=f.run(id,false);require(f,r,auth.getName(),false);var rec=f.record((UUID)r.get("record_id"),false);
  var out=new LinkedHashMap<String,Object>();for(String k:List.of("id","workflow_id","name","status","version","workflow_version","workflow_revision","applicant","created_at","completed_at","paused_at","record_id"))out.put(k,r.get(k));
  if(r.get("paused_at")!=null){
   out.put("pauseReason",f.db.sql("SELECT reason FROM workflow_intervention WHERE run_id=:id AND action='PAUSE' ORDER BY created_at DESC,id DESC LIMIT 1").param("id",id).query(String.class).optional().orElse(""));
  }
  out.put("recordNumber",rec.get("number"));out.put("recordVersion",rec.get("version"));out.put("canIntervene",canIntervene(r,auth.getName()));
  var taskRows=new ArrayList<Map<String,Object>>();for(Task t:f.active(r)){
   var row=new LinkedHashMap<String,Object>();row.put("id",t.getId());row.put("nodeId",t.getTaskDefinitionKey());row.put("name",t.getName());row.put("assignee",t.getAssignee());row.put("createdAt",t.getCreateTime());
   var assigned=new LinkedHashSet<String>();if(t.getAssignee()!=null)assigned.add(t.getAssignee());else f.tasks.getIdentityLinksForTask(t.getId()).stream().filter(l->"candidate".equals(l.getType())).map(l->l.getUserId()).filter(Objects::nonNull).forEach(assigned::add);
   row.put("assigned",assigned);var eligible="revision".equals(t.getTaskDefinitionKey())?Set.of((String)r.get("applicant")):ops.recipients(r,t);row.put("eligible",eligible);
   row.put("people",assigned.isEmpty()?List.of():f.db.sql("SELECT username,display_name,enabled FROM app_user WHERE username IN (:names) ORDER BY username").param("names",assigned).query().listOfRows());
   row.put("clock",f.db.sql("SELECT due_at,remind_at,reminded,escalated,rule_version FROM workflow_task_clock WHERE task_id=:id").param("id",t.getId()).query().listOfRows().stream().findFirst().orElse(null));taskRows.add(row);
  }out.put("tasks",taskRows);
  var d=f.models.parse(r.get("definition_json"));var visited=f.db.sql("SELECT DISTINCT act_id_ FROM act_hi_actinst WHERE proc_inst_id_=:p AND end_time_ IS NOT NULL").param("p",r.get("process_id")).query(String.class).list();
  var nodes=new ArrayList<Map<String,Object>>();for(var n:FlowService.configuredNodes(d)){String nid=(String)n.get("id");nodes.add(Map.of("id",nid,"name",n.get("name"),"kind",n.getOrDefault("kind","APPROVAL"),"mode",FlowOperatorPlan.configured(n)?"MIXED":n.getOrDefault("approvalMode","ANY"),"visited",visited.contains(nid)||visited.contains("auto_"+nid)||(nid.equals("napplication")&&visited.contains("terminal_application")||nid.equals("narchive")&&visited.contains("terminal_archive")),"active",taskRows.stream().anyMatch(t->nid.equals(t.get("nodeId")))));}
  out.put("nodes",nodes);out.put("routing",d.containsKey("routing")?safeRouting(FlowGraph.steps(d.get("routing"))):FlowDefinition.nodes(d).stream().map(n->Map.of("node",n.get("id"))).toList());
  out.put("jumpTargets",jumpTargets(r));out.put("formReadable",formReadable(rec,auth.getName()));return out;
 }
 private List<Map<String,Object>> safeRouting(List<Map<String,Object>> steps){
  var out=new ArrayList<Map<String,Object>>();for(var step:steps){if(step.containsKey("node"))out.add(Map.of("node",step.get("node")));else{var branches=new ArrayList<Map<String,Object>>();for(Object raw:(List<?>)step.get("branches")){var b=FlowDefinition.map(raw);branches.add(Map.of("id",b.get("id"),"name",b.get("name"),"steps",safeRouting(FlowGraph.steps(b.get("steps")))));}out.add(Map.of("id",step.get("id"),"type",step.get("type"),"branches",branches));}}return out;
 }
 private boolean formReadable(Map<String,Object> rec,String user){try{f.modelAccess.record((String)rec.get("model_id"),(UUID)rec.get("id"),user,false,false);return true;}catch(ResponseStatusException ex){if(ex.getStatusCode().value()==403||ex.getStatusCode().value()==404)return false;throw ex;}}
 @GetMapping("/{id}/form") public Map<String,Object> form(@PathVariable UUID id,Authentication auth){
  var r=f.run(id,false);require(f,r,auth.getName(),false);var raw=f.record((UUID)r.get("record_id"),false);String model=(String)raw.get("model_id");var rec=f.modelAccess.record(model,(UUID)r.get("record_id"),auth.getName(),false,false);
  var schema=f.modelAccess.schema(model,auth.getName(),f.models.parse(f.models.release(model,integer(rec,"schema_version")).get("schema_json")));var data=f.modelAccess.visible(model,auth.getName(),f.models.parse(rec.get("data_json")));
  var config=schema.get("presentation") instanceof Map<?,?>?FlowDefinition.map(schema.get("presentation")):Map.<String,Object>of();schema=FormPresentation.render(schema,config,data,Map.of());
  var fields=new ArrayList<Map<String,Object>>();for(var field:ModelSchema.fields(schema)){if(Boolean.TRUE.equals(field.get("hidden")))continue;var item=new LinkedHashMap<String,Object>();item.put("key",field.get("key"));item.put("label",field.get("label"));item.put("type",field.get("type"));item.put("value",data.get(field.get("key")));fields.add(item);}
  return Map.of("fields",fields,"number",rec.get("number"),"readOnly",true);
 }
 @GetMapping("/{id}/history") public Map<String,Object> history(@PathVariable UUID id,@RequestParam(defaultValue="operations") String kind,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){
  var r=f.run(id,false);require(f,r,auth.getName(),false);var p=Map.<String,Object>of("id",id,"process",r.get("process_id"));
  return switch(kind){
   case "operations"->Pages.query(f.db,"i.id,i.actor,i.action,i.task_id,i.reason,i.before_state::text AS before_state,i.after_state::text AS after_state,i.created_at","FROM workflow_intervention i WHERE i.run_id=:id","i.created_at DESC,i.id DESC",p,page,pageSize);
   case "decisions"->Pages.query(f.db,"id,node_id,node_name,actor,delegated_by,decision,created_at","FROM workflow_decision WHERE run_id=:id","id DESC",p,page,pageSize);
   case "activities"->Pages.query(f.db,"id_ AS id,act_id_ AS node_id,act_name_ AS node_name,act_type_ AS kind,assignee_,start_time_,end_time_,duration_","FROM act_hi_actinst WHERE proc_inst_id_=:process AND act_type_ IN ('userTask','startEvent','endEvent','parallelGateway','exclusiveGateway')","start_time_ DESC,id_ DESC",p,page,pageSize);
   case "events"->Pages.query(f.db,"id,actor,action,reason,created_at","FROM workflow_operation WHERE run_id=:id","id DESC",p,page,pageSize);
   default->throw bad("记录类型无效");
  };
 }
 @GetMapping("/{id}/people") public Map<String,Object> people(@PathVariable UUID id,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q,Authentication auth){
  var r=f.run(id,false);require(f,r,auth.getName(),true);
  return Pages.query(f.db,"u.username AS id,concat(u.display_name,'（',u.username,'）') AS name","FROM app_user u WHERE u.enabled AND (:q='' OR strpos(lower(concat_ws(' ',u.username,u.display_name)),lower(:q))>0) AND "+f.policy.permissionSql("u.username",":tasksGrant")+" AND "+f.policy.permissionSql("u.username",":approveGrant"),"u.display_name,u.username",Map.of("q",s.text(q,100,true),"tasksGrant","workflow:tasks","approveGrant","workflow:approve"),page,pageSize);
 }
 @PostMapping("/{id}/interventions") @PreAuthorize("hasAuthority('flows:intervene')") @Transactional
 public Map<String,Object> intervene(@PathVariable UUID id,@RequestBody Map<String,Object> body,Authentication auth){
  f.policy.lockUse();var r=f.run(id,true);require(f,r,auth.getName(),true);
  String action=s.text(body.get("action"),20,false),reason=s.text(body.get("reason"),300,false),taskId=s.text(body.getOrDefault("taskId",""),64,true),target=s.text(body.getOrDefault("target",""),64,true);
  if(!Set.of("URGE","RESUME").contains(action))FlowFeatures.require(f.models.parse(r.get("definition_json")),"intervene");
  if(!Set.of("URGE","REASSIGN","PAUSE","RESUME","RETURN","TERMINATE","JUMP").contains(action))throw bad("干预操作无效");
  UUID request;try{request=UUID.fromString(String.valueOf(body.get("requestId")));}catch(Exception ex){throw bad("缺少幂等请求标识");}
  String fp=CalendarController.hash(f.json.writeValueAsString(List.of(id,action,reason,taskId,target,s.number(body.get("version"),1,Integer.MAX_VALUE),s.number(body.get("recordVersion"),1,Integer.MAX_VALUE),body.getOrDefault("targetNode",""),body.getOrDefault("operators",List.of()),body.getOrDefault("executeBefore",true))));
  f.policy.lockCommand("monitor:"+auth.getName()+":"+request);
  var prior=f.db.sql("SELECT fingerprint,after_state::text AS result FROM workflow_intervention WHERE actor=:u AND request_id=:key").param("u",auth.getName()).param("key",request).query().listOfRows();
  if(!prior.isEmpty()){if(!fp.equals(prior.getFirst().get("fingerprint")))throw stale();return Map.of("duplicate",true,"result",f.models.parse(prior.getFirst().get("result")));}
  var rec=f.record((UUID)r.get("record_id"),true);s.version(r,s.number(body.get("version"),1,Integer.MAX_VALUE));s.version(rec,s.number(body.get("recordVersion"),1,Integer.MAX_VALUE));
  if(!Set.of("PENDING","RETURNED").contains(r.get("status")))throw FlowService.conflict("流程已经结束，不能再次干预");
  var process=f.runtime.createProcessInstanceQuery().processInstanceId((String)r.get("process_id")).singleResult();if(process==null)throw FlowService.conflict("业务状态与流程实例不一致，请先核对");
  boolean paused=r.get("paused_at")!=null;if(paused!=process.isSuspended())throw FlowService.conflict("暂停状态不一致，请先核对");
  if(paused&&!Set.of("RESUME","TERMINATE").contains(action))throw FlowService.conflict("流程已暂停，请先恢复后再处理");
  if(action.equals("RESUME")&&!paused)throw FlowService.conflict("流程未暂停");
  if(Set.of("PAUSE","RETURN","REASSIGN","URGE","JUMP").contains(action)&&!"PENDING".equals(r.get("status")))throw FlowService.conflict("本操作仅用于审批中的流程");
  var tasks=f.active(r);var before=state(r,tasks);var recipients=new LinkedHashSet<String>();recipients.add((String)r.get("applicant"));
  for(Task t:tasks)if(!"revision".equals(t.getTaskDefinitionKey()))recipients.addAll(ops.recipients(r,t));
  Task selected=null;if(Set.of("URGE","REASSIGN").contains(action))selected=tasks.stream().filter(t->taskId.equals(t.getId())&&!"revision".equals(t.getTaskDefinitionKey())).findFirst().orElseThrow(ModelService::missing);
  switch(action){
   case "URGE"->{
    var users=ops.recipients(r,selected);if(users.isEmpty())throw bad("当前没有有效办理人，请先调整办理人");
    if(f.db.sql("SELECT EXISTS(SELECT 1 FROM workflow_urge WHERE run_id=:id AND task_id=:task AND actor=:u AND created_at>now()-interval '10 minutes')").param("id",id).param("task",taskId).param("u",auth.getName()).query(Boolean.class).single())throw bad("该节点已催办，请十分钟后再试");
    f.db.sql("INSERT INTO workflow_urge(id,run_id,task_id,actor,request_id,reason) VALUES (:key,:id,:task,:u,:key,:reason)").param("key",request).param("id",id).param("task",taskId).param("u",auth.getName()).param("reason",reason).update();
    for(String user:users)f.messages.sendTarget("FLOW_URGE",user,"审批事项催办","请进入流程中心查看待办与当前办理要求。",id,"FLOW","monitor-urge:"+request+":"+user,true);
   }
   case "REASSIGN"->{
    if(!f.operatorPlan(selected).isEmpty())throw bad("此节点按操作人规则办理，请使用当前办理人的转办或调整后续版本规则，不能覆盖整节点人员");
    if(target.isBlank()||target.equals(selected.getAssignee())||!f.assignmentAllowed(r,selected,target))throw bad("目标人员无有效审批权限，或不满足本节点自审、重复办理、部门和安全等级限制");
    String node=selected.getTaskDefinitionKey();if(tasks.stream().anyMatch(t->t.getTaskDefinitionKey().equals(node)&&target.equals(t.getAssignee())))throw bad("该人员已在办理本节点的另一会签任务");
    for(var link:f.tasks.getIdentityLinksForTask(selected.getId()))if("candidate".equals(link.getType())&&link.getUserId()!=null)f.tasks.deleteCandidateUser(selected.getId(),link.getUserId());
    f.tasks.setAssignee(selected.getId(),target);recipients.add(target);touch(r);
   }
   case "PAUSE"->{f.runtime.suspendProcessInstanceById(process.getId());f.db.sql("UPDATE workflow_run SET paused_at=now(),version=version+1 WHERE id=:id").param("id",id).update();}
   case "RESUME"->{
    f.runtime.activateProcessInstanceById(process.getId());
    f.db.sql("UPDATE workflow_task_clock c SET due_at=c.due_at+(now()-r.paused_at),remind_at=c.remind_at+(now()-r.paused_at) FROM workflow_run r,act_ru_task t WHERE r.id=:id AND c.run_id=r.id AND t.id_=c.task_id AND t.proc_inst_id_=r.process_id").param("id",id).update();
    f.db.sql("UPDATE workflow_run SET paused_at=NULL,version=version+1 WHERE id=:id").param("id",id).update();
   }
   case "RETURN"->{
    var activities=f.runtime.createExecutionQuery().processInstanceId(process.getId()).onlyChildExecutions().list().stream().map(e->e.getActivityId()).filter(Objects::nonNull).distinct().toList();
    if(activities.isEmpty())throw FlowService.conflict("当前没有可退回的活动节点");
    f.runtime.setVariable(process.getId(),"returned",true);
    f.runtime.createChangeActivityStateBuilder().processInstanceId(process.getId()).moveActivityIdsToSingleActivityId(activities,"revision").changeState();
    var afterTasks=f.active(r);if(afterTasks.size()!=1||!"revision".equals(afterTasks.getFirst().getTaskDefinitionKey()))throw FlowService.conflict("无法完整收敛当前分支，退回未执行");
    f.status(r,"RETURNED");
   }
   case "JUMP"->{
    var destination=jumpDestination(r,body);String node=(String)destination.get("node");var users=(List<String>)destination.get("operators");
    f.runtime.setVariables(process.getId(),Map.of("returned",false,"monitor_jump_node",node,"monitor_jump_users",new ArrayList<>(users),"monitor_jump_hooks",Boolean.TRUE.equals(destination.get("executeBefore"))));
    var activities=f.runtime.createExecutionQuery().processInstanceId(process.getId()).onlyChildExecutions().list().stream().map(e->e.getActivityId()).filter(Objects::nonNull).distinct().toList();
    if(activities.isEmpty())throw FlowService.conflict("当前没有可干预的活动节点");
    f.runtime.createChangeActivityStateBuilder().processInstanceId(process.getId()).moveActivityIdsToSingleActivityId(activities,"prepare_"+node).changeState();
    var moved=f.active(r);if(moved.isEmpty()||moved.stream().anyMatch(t->!node.equals(t.getTaskDefinitionKey())))throw FlowService.conflict("目标节点未正确建立，干预已回滚");
    f.status(r,"PENDING");recipients.addAll(users);
   }
   case "TERMINATE"->{
    f.runtime.deleteProcessInstance(process.getId(),"MONITOR_TERMINATED");
    f.db.sql("UPDATE workflow_run SET paused_at=NULL WHERE id=:id").param("id",id).update();f.status(r,"TERMINATED");
   }
  }
  var updated=f.run(id,false);var after=new LinkedHashMap<>(state(updated,f.active(updated)));if(action.equals("JUMP")){after.put("targetNode",body.get("targetNode"));after.put("operators",body.get("operators"));after.put("executeBefore",body.getOrDefault("executeBefore",true));}UUID event=UUID.randomUUID();
  f.db.sql("INSERT INTO workflow_intervention(id,run_id,actor,request_id,fingerprint,action,task_id,reason,before_state,after_state) VALUES (:event,:id,:u,:key,:fp,:action,:task,:reason,CAST(:before AS jsonb),CAST(:after AS jsonb))").param("event",event).param("id",id).param("u",auth.getName()).param("key",request).param("fp",fp).param("action",action).param("task",taskId.isBlank()?null:taskId).param("reason",reason).param("before",f.json.writeValueAsString(before)).param("after",f.json.writeValueAsString(after)).update();
  f.operation(id,auth.getName(),"MONITOR_"+action,reason);
  if(!action.equals("URGE"))for(String user:recipients)f.messages.sendTarget("FLOW_INTERVENTION",user,"流程监控处理通知","流程管理员已执行“"+label(action)+"”，请查看当前流程状态与操作记录。",id,"FLOW","monitor:"+event+":"+user,true);
  f.event("monitor-"+action.toLowerCase(),id.toString(),"流程监控："+label(action),Map.of("interventionId",event.toString(),"before",before,"after",after,"reasonPresent",true));
  return Map.of("duplicate",false,"result",after);
 }
 private Set<String> parallelNodes(List<Map<String,Object>> steps,boolean inside){
  var result=new HashSet<String>();for(var step:steps){if(step.containsKey("node")){if(inside)result.add((String)step.get("node"));}else for(Object raw:(List<?>)step.get("branches"))result.addAll(parallelNodes(FlowGraph.steps(FlowDefinition.map(raw).get("steps")),inside||"PARALLEL".equals(step.get("type"))));}return result;
 }
 private List<Map<String,Object>> jumpTargets(Map<String,Object> r){
  var d=f.models.parse(r.get("definition_json"));var parallel=d.containsKey("routing")?parallelNodes(FlowGraph.steps(d.get("routing")),false):Set.<String>of();
  return FlowDefinition.nodes(d).stream().filter(n->!"COPY".equals(n.get("kind"))).map(n->Map.<String,Object>of("id",n.get("id"),"name",n.get("name"),"mode",FlowOperatorPlan.configured(n)?"MIXED":n.getOrDefault("approvalMode","ANY"),"allowed",!parallel.contains(n.get("id")),"restriction",parallel.contains(n.get("id"))?"属于并行分支，不能孤立跳入；请退回发起人重走分支或选择汇合后的节点":"")).toList();
 }
 private Map<String,Object> jumpDestination(Map<String,Object> r,Map<String,Object> body){
  String target=s.text(body.get("targetNode"),30,false);var option=jumpTargets(r).stream().filter(n->target.equals(n.get("id"))).findFirst().orElseThrow(()->bad("请选择当前发布版本的办理节点"));
  if(!Boolean.TRUE.equals(option.get("allowed")))throw bad((String)option.get("restriction"));
  var definition=f.models.parse(r.get("definition_json"));var node=FlowDefinition.nodes(definition).stream().filter(n->target.equals(n.get("id"))).findFirst().orElseThrow();
  if(f.repository.getBpmnModel(f.runtime.createProcessInstanceQuery().processInstanceId((String)r.get("process_id")).singleResult().getProcessDefinitionId()).getMainProcess().getFlowElement("prepare_"+target)==null)throw bad("此历史流程尚不支持节点干预，请使用新发布版本");
  var users=new ArrayList<String>();for(Object value:CollaborationSupport.list(body.get("operators"),200)){String u=s.text(value,64,false);if(users.contains(u))throw bad("操作人不能重复");if(!f.assignmentAllowed(r,node,u,false))throw bad("操作人不满足当前审批权限或节点自审、重复办理、部门和等级限制："+u);users.add(u);}if(users.isEmpty())throw bad("请选择目标节点操作人");
  if(!(body.getOrDefault("executeBefore",true) instanceof Boolean))throw bad("节点前附加操作设置无效");
  return Map.of("node",target,"name",node.get("name"),"mode",node.getOrDefault("approvalMode","ANY"),"operators",users,"executeBefore",body.getOrDefault("executeBefore",true));
 }
 @PostMapping("/{id}/preview") @PreAuthorize("hasAuthority('flows:intervene')") @Transactional(readOnly=true)
 public Map<String,Object> preview(@PathVariable UUID id,@RequestBody Map<String,Object> body,Authentication auth){
  var r=f.run(id,false);require(f,r,auth.getName(),true);f.requireNotPaused(r);if(!"PENDING".equals(r.get("status")))throw FlowService.conflict("只有审批中的流程可以流转至指定节点");
  var rec=f.record((UUID)r.get("record_id"),false);var target=jumpDestination(r,body);return Map.of("version",r.get("version"),"recordVersion",rec.get("version"),"destination",target,"affectedTasks",state(r,f.active(r)).get("tasks"),"message","取消当前全部活动任务并进入目标节点；不补写审批通过记录，不执行被取消节点的后置动作；已产生的外部业务不自动撤销。");
 }
 private void touch(Map<String,Object> r){f.db.sql("UPDATE workflow_run SET version=version+1 WHERE id=:id").param("id",r.get("id")).update();}
 private Map<String,Object> state(Map<String,Object> r,List<Task> tasks){return Map.of("status",r.get("status"),"paused",r.get("paused_at")!=null,"version",r.get("version"),"tasks",tasks.stream().map(t->Map.of("id",t.getId(),"node",t.getTaskDefinitionKey(),"assignee",Objects.toString(t.getAssignee(),""),"operators",t.getAssignee()!=null?List.of(t.getAssignee()):f.tasks.getIdentityLinksForTask(t.getId()).stream().filter(l->"candidate".equals(l.getType())).map(l->l.getUserId()).filter(Objects::nonNull).toList())).toList());}
 static String label(String a){return switch(a){case "URGE"->"催办";case "REASSIGN"->"调整办理人";case "PAUSE"->"暂停";case "RESUME"->"恢复";case "RETURN"->"退回发起人";case "TERMINATE"->"终止";case "JUMP"->"流转至指定节点";default->a;};}
}
