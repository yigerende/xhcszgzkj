package com.xinhuachao.platform.workflow;

import java.util.*;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import jakarta.annotation.PreDestroy;
import org.flowable.engine.*;
import org.flowable.engine.impl.cfg.ProcessEngineConfigurationImpl;
import org.flowable.engine.delegate.*;
import org.flowable.task.api.Task;
import org.flowable.task.service.delegate.*;
import org.springframework.stereotype.Service;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.missing;

/** Bounded, temporary sandbox. No production engine, delegates, records or messages. */
@Service public class FlowTestService {
 private final FlowService s;private final FlowRouteService routes;
 private ProcessEngine engine;
 private final Map<String,Session> sessions=new ConcurrentHashMap<>();
 private final ThreadLocal<Session> current=new ThreadLocal<>();
 public FlowTestService(FlowService s,FlowRouteService routes){this.s=s;this.routes=routes;}
 static final class Session {
  String id=UUID.randomUUID().toString(),owner,flow,name,applicant,source,process,deployment,status="DRAFT",actor;
  int version=1;Instant created=Instant.now();
  Map<String,Object> definition,schema,data=new LinkedHashMap<>();
  Map<String,Map<String,Object>> forms=new HashMap<>();
  Map<String,Integer> visits=new HashMap<>();
  List<Map<String,Object>> log=new ArrayList<>(),history=new ArrayList<>();
 }
 private synchronized ProcessEngine engine(){
  if(engine==null){
   var cfg=(ProcessEngineConfigurationImpl)ProcessEngineConfiguration.createStandaloneInMemProcessEngineConfiguration();
   cfg.setEngineName("xhc-flow-test");cfg.setJdbcUrl("jdbc:h2:mem:xhc_flow_tests;DB_CLOSE_DELAY=-1");cfg.setJdbcUsername("sa");cfg.setJdbcPassword("");cfg.setDatabaseSchemaUpdate("true");cfg.setAsyncExecutorActivate(false);cfg.setHistory("none");
   cfg.setBeans(Map.of("workflowParticipantPreparation",(JavaDelegate)this::prepare,"workflowNodeListener",(org.flowable.task.service.delegate.TaskListener)this::taskCreated,"workflowNodeCompletion",(JavaDelegate)this::completeNode,"workflowAutomaticNode",(JavaDelegate)this::automatic,"workflowRouteEvaluation",(JavaDelegate)this::route));
   engine=cfg.buildProcessEngine();
  }return engine;
 }
 @PreDestroy public synchronized void close(){if(engine!=null)engine.close();sessions.clear();}
 private Session context(){var t=current.get();if(t==null)throw new IllegalStateException("Missing isolated test context");return t;}
 private Map<String,Object> copy(Map<String,Object> m){return s.models.parse(s.json.writeValueAsString(m));}
 private List<Map<String,Object>> copyList(List<Map<String,Object>> xs){return ((List<?>)s.json.readValue(s.json.writeValueAsString(xs),List.class)).stream().map(FlowDefinition::map).collect(java.util.stream.Collectors.toCollection(ArrayList::new));}
 private Map<String,Object> node(Session t,String id){if(id.equals("revision"))id="napplication";final String key=id;return FlowService.configuredNodes(t.definition).stream().filter(n->key.equals(n.get("id"))).findFirst().orElseThrow(()->bad("测试节点不存在"));}
 private FlowParticipants.Context people(Session t){return new FlowParticipants.Context(t.applicant,null,t.data,t.schema,t.history);}
 private void log(Session t,String node,String event,String message){if(event.equals("ENTER"))t.visits.merge(node,1,Integer::sum);if(t.log.size()>=1500)t.log.removeFirst();t.log.add(Map.of("time",Instant.now().toString(),"node",node,"event",event,"message",message,"actor",Objects.toString(t.actor,t.applicant)));}
 private void audit(Session t,String action){s.audit.record(com.xinhuachao.platform.audit.AuditCatalog.op("config","流程测试","flow:test-"+action,"操作隔离测试流程","workflow-test",t.id),"仅测试环境",List.of(),Map.of("workflow",t.flow,"testVersion",t.version,"simulatedActor",Objects.toString(t.actor,t.applicant),"productionWrites",false));}
 private void access(String owner){s.policy.lockUse();s.models.require(owner,"flows:read","flows:write");}
 private Session owned(String id,String owner){var t=sessions.get(id);if(t==null||!t.owner.equals(owner))throw missing();if(t.created.plusSeconds(28800).isBefore(Instant.now())){dispose(t);throw bad("测试已过期，请重新创建");}return t;}
 private void dispose(Session t){synchronized(t){if(engine!=null&&t.deployment!=null)engine.getRepositoryService().deleteDeployment(t.deployment,true);sessions.remove(t.id);}}
 public Map<String,Object> list(String owner,String flow,int page,int size){access(owner);com.xinhuachao.platform.common.Pages.validate(page,size);var all=sessions.values().stream().filter(t->t.owner.equals(owner)&&t.flow.equals(flow)&&t.created.plusSeconds(28800).isAfter(Instant.now())).sorted(Comparator.comparing((Session t)->t.created).reversed()).toList();return Map.of("items",all.stream().skip((long)(page-1)*size).limit(size).map(t->Map.of("id",t.id,"name",t.name,"applicant",t.applicant,"status",t.status,"createdAt",t.created.toString(),"version",t.version)).toList(),"total",all.size(),"page",page,"pageSize",size);}
 public synchronized Map<String,Object> create(String owner,String flow,String source,String applicant){
  access(owner);for(var t:new ArrayList<>(sessions.values()))if(t.created.plusSeconds(28800).isBefore(Instant.now()))dispose(t);
  if(sessions.size()>=30||sessions.values().stream().filter(t->owner.equals(t.owner)).count()>=10)throw bad("临时测试已达上限，请先删除不需要的测试");
  var row=FlowDesignPreviewController.load(s,flow,source);var d=s.models.parse(row.get("definition_json"));s.validate(d,false);
  if(s.db.sql("SELECT count(*) FROM app_user WHERE username=:u AND enabled").param("u",applicant).query(Integer.class).single()!=1)throw bad("请选择有效发起人");
  var t=new Session();t.owner=owner;t.flow=flow;t.name=row.get("name").toString();t.source=source;t.applicant=applicant;t.actor=applicant;t.definition=copy(d);t.schema=copy(s.schema(d));
  // Normalize legacy terminals only in the isolated snapshot, never in the design.
  for(String terminal:List.of("application","archive"))if(!t.definition.containsKey(terminal))t.definition.put(terminal,Map.of("id","n"+terminal,"name",terminal.equals("application")?"发起申请":"归档","fields",ModelSchema.fields(t.schema).stream().collect(java.util.stream.Collectors.toMap(f->f.get("key").toString(),f->terminal.equals("application")?"EDIT":"READ")),"before",List.of(),"after",List.of(),"approver",Map.of("type","APPLICANT","id","","includeDescendants",false)));
  for(var n:FlowService.configuredNodes(t.definition))t.forms.put((String)n.get("id"),copy(s.nodeSchema(t.definition,n)));
  engine();var deployment=engine.getRepositoryService().createDeployment().name("TEST "+t.id).addBpmnModel("test.bpmn20.xml",FlowDefinition.bpmn("test_"+t.id.replace("-",""),t.name,t.definition)).deploy();t.deployment=deployment.getId();sessions.put(t.id,t);
  log(t,"napplication","CREATED","已创建隔离测试，8 小时后过期；服务重启清空。接口、业务写入、通知、子流程、JS 和数据联动不实际执行。");audit(t,"create");return view(t,"",applicant);
 }
 public Map<String,Object> get(String owner,String id,String task,String actor){access(owner);var t=owned(id,owner);synchronized(t){return view(t,task,actor);}}
 public void delete(String owner,String id){access(owner);var t=owned(id,owner);audit(t,"delete");dispose(t);}
 private List<Task> tasks(Session t){return t.process==null?List.of():engine.getTaskService().createTaskQuery().processInstanceId(t.process).orderByTaskCreateTime().asc().list();}
 private List<Map<String,Object>> plan(Task task){Object raw=engine.getTaskService().getVariableLocal(task.getId(),"operatorPlan");return raw==null?List.of():FlowOperatorPlan.parse(raw,s.json);}
 private List<String> actors(Task task){var plan=plan(task);if(!plan.isEmpty())return FlowOperatorPlan.active(plan);if(task.getAssignee()!=null)return List.of(task.getAssignee());return engine.getTaskService().getIdentityLinksForTask(task.getId()).stream().filter(l->"candidate".equals(l.getType())&&l.getUserId()!=null).map(l->l.getUserId()).distinct().toList();}
 private boolean acknowledgement(Session t,Task task,String actor){if(task==null||task.getTaskDefinitionKey().equals("revision"))return false;var n=node(t,task.getTaskDefinitionKey());return FlowOperatorPlan.configured(n)?FlowOperatorPlan.acknowledgement(plan(task),actor):"COPY_ACK".equals(n.get("kind"));}
 private Map<String,Object> form(Session t,String node,String actor){
  var schema=copy(t.forms.get(node.equals("revision")?"napplication":node));String model=(String)t.definition.get("modelId");
  schema=s.modelAccess.schema(model,t.owner,schema);schema=s.modelAccess.schema(model,actor,schema);
  var modes=new HashMap<String,String>();var rights=map(node(t,node).get("fields"));
  for(var f:ModelSchema.fields(schema)){String key=f.get("key").toString();modes.put(key,FormPresentation.restrict(rights.getOrDefault(key,"HIDDEN").toString(),Boolean.TRUE.equals(f.get("readOnly"))?"READ":"EDIT"));}
  schema=FormPresentation.render(schema,schema.get("presentation") instanceof Map<?,?> c?map(c):Map.of(),t.data,modes);
  if(schema.get("presentation") instanceof Map<?,?> c){var config=new LinkedHashMap<>(map(c));config.remove("events");config.remove("dataLinks");schema.put("presentation",config);}schema.put("workflowOpinion",FlowOpinions.settings(node(t,node)));return schema;
 }
 private void requireActor(Session t,Task task,String actor){
  String model=(String)t.definition.get("modelId");s.models.require(actor,"workflow:read","records:read","model:"+model+":read");
  if(task==null||task.getTaskDefinitionKey().equals("revision")){s.models.require(actor,"workflow:start","flow:"+t.flow+":start","records:write","model:"+model+":create");return;}
  s.models.require(actor,"workflow:tasks","workflow:approve");var n=node(t,task.getTaskDefinitionKey());var p=n.get("approverPolicy") instanceof Map<?,?>?map(n.get("approverPolicy")):Map.<String,Object>of();
  if(s.db.sql("SELECT count(*) FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled AND u.security_level BETWEEN :min AND :max").param("u",actor).param("min",p.getOrDefault("minLevel",0)).param("max",p.getOrDefault("maxLevel",100)).query(Integer.class).single()!=1)throw bad("模拟操作人已停用或不再符合节点安全等级");
  String dept=(String)p.getOrDefault("department","");if(!dept.isEmpty()&&!s.people.matches(Map.of("type","DEPARTMENT","id",dept,"includeDescendants",p.getOrDefault("includeDescendants",false)),actor)||!"ALLOW".equals(p.getOrDefault("self","ALLOW"))&&actor.equals(t.applicant)||!FlowOperatorPlan.configured(n)&&!s.people.matchesNode(n,actor))throw bad("模拟操作人已不符合节点人员范围");
 }
 private Map<String,Object> view(Session t,String taskId,String actor){
  var tasks=tasks(t);var selected=tasks.stream().filter(x->x.getId().equals(taskId)).findFirst().orElse(tasks.isEmpty()?null:tasks.getFirst());
  String node=selected==null?(t.status.equals("APPROVED")?"narchive":"napplication"):selected.getTaskDefinitionKey();var eligible=selected==null?List.of(t.applicant):actors(selected);String as=eligible.contains(actor)?actor:eligible.isEmpty()?t.applicant:eligible.getFirst();
  var schema=form(t,node,as);boolean ack=acknowledgement(t,selected,as);if(ack)for(var f:ModelSchema.fields(schema))f.put("readOnly",true);var values=new LinkedHashMap<String,Object>();for(var f:ModelSchema.fields(schema))if(t.data.containsKey(f.get("key")))values.put(f.get("key").toString(),t.data.get(f.get("key")));
  var out=new LinkedHashMap<String,Object>();out.put("id",t.id);out.put("name",t.name);out.put("source",t.source);out.put("version",t.version);out.put("status",t.status);out.put("applicant",t.applicant);out.put("actor",as);out.put("nodeId",node);out.put("nodeName",node(t,node).get("name"));out.put("taskId",selected==null?"":selected.getId());out.put("schema",schema);out.put("data",values);out.put("log",t.log);out.put("history",t.history);out.put("tasks",tasks.stream().map(x->Map.of("id",x.getId(),"nodeId",x.getTaskDefinitionKey(),"name",x.getName(),"actors",actors(x))).toList());
  out.put("nodes",FlowService.configuredNodes(t.definition).stream().map(n->Map.of("id",n.get("id"),"name",n.get("name"),"visits",t.visits.getOrDefault(n.get("id"),0))).toList());
  out.put("acknowledgement",ack);out.put("features",FlowFeatures.settings(t.definition));out.put("graph",testGraph(t,tasks,new HashSet<>(values.keySet())));out.put("previewOnly",true);return out;
 }
 private Map<String,Object> testGraph(Session t,List<Task> tasks,Set<String> visible){var graph=copy(routes.graph(t.definition,people(t),null,visible));markGraph(graph,t,tasks);graph.put("sandbox",true);return graph;}
 private void markGraph(Object value,Session t,List<Task> tasks){
  if(value instanceof Map<?,?> raw){var m=map(raw);if(m.get("id") instanceof String id&&m.containsKey("kind")){
   var active=tasks.stream().filter(x->id.equals(x.getTaskDefinitionKey())).toList();boolean done=t.visits.getOrDefault(id,0)>0;
   if(!active.isEmpty()){m.put("state","ACTIVE");m.put("actual",true);m.put("notice","当前隔离测试任务");var names=new ArrayList<Map<String,Object>>();for(String user:active.stream().flatMap(x->actors(x).stream()).distinct().toList())names.add(Map.of("id",user,"name",s.db.sql("SELECT display_name FROM app_user WHERE username=:u").param("u",user).query(String.class).single()));m.put("people",names);}
   else if(done){m.put("state","HANDLED");m.put("actual",true);m.put("notice","本次测试已经过此节点");}
  }for(Object child:new ArrayList<>(m.values()))markGraph(child,t,tasks);
  }else if(value instanceof List<?> list)for(Object child:list)markGraph(child,t,tasks);
 }
 public Map<String,Object> command(String owner,String id,int version,String action,String taskId,String actor,Map<String,Object> input,String comment){
  access(owner);var t=owned(id,owner);synchronized(t){if(version!=t.version)throw ModelService.stale();if(!Set.of("SAVE","SUBMIT","APPROVE","RETURN","REJECT","RESET").contains(action))throw bad("不支持的测试操作");
   if(action.equals("RESET")){if(t.process!=null&&engine.getRuntimeService().createProcessInstanceQuery().processInstanceId(t.process).count()>0)engine.getRuntimeService().deleteProcessInstance(t.process,"restart test");t.process=null;t.data.clear();t.history.clear();t.log.clear();t.visits.clear();t.status="DRAFT";t.actor=t.applicant;t.version++;log(t,"napplication","RESET","重新开始测试");audit(t,"reset");return view(t,"",t.applicant);}
   var task=tasks(t).stream().filter(x->x.getId().equals(taskId)).findFirst().orElse(null);String node=task==null?"napplication":task.getTaskDefinitionKey();
   if(Set.of("APPROVED","REJECTED").contains(t.status))throw bad("测试已结束，请重新开始");if(t.process!=null&&task==null)throw bad("请选择当前测试任务");if(task!=null&&!actors(task).contains(actor)||task==null&&!t.applicant.equals(actor))throw bad("请选择当前节点的操作人");
   if(task==null&&!Set.of("SAVE","SUBMIT").contains(action)||task!=null&&!Set.of("SAVE","APPROVE","RETURN","REJECT").contains(action))throw bad("当前状态不支持此操作");
   if(t.history.size()>=500)throw bad("本轮测试已达 500 次操作，请重新开始");
   var oldVisits=new HashMap<>(t.visits);var oldData=copy(t.data);var oldLog=copyList(t.log);var oldHistory=copyList(t.history);String oldStatus=t.status,oldProcess=t.process,oldActor=t.actor;int oldVersion=t.version;t.actor=actor;current.set(t);
   try{
    requireActor(t,task,actor);boolean ack=acknowledgement(t,task,actor),negative=Set.of("RETURN","REJECT").contains(action);
    if(negative){if(node.equals("revision"))throw bad("申请人修改节点不能退回或拒绝");FlowFeatures.require(t.definition,action.toLowerCase(java.util.Locale.ROOT));}
    if(node.equals("revision")&&action.equals("APPROVE"))FlowFeatures.require(t.definition,"resubmit");
    if(ack&&!Set.of("SAVE","APPROVE").contains(action))throw bad("抄送确认只能提交已阅，不能退回或拒绝");
    var visible=form(t,node,actor);var allowed=ModelSchema.fields(visible).stream().collect(java.util.stream.Collectors.toMap(f->f.get("key").toString(),f->f));
    for(var entry:input.entrySet())if(!allowed.containsKey(entry.getKey())||Boolean.TRUE.equals(allowed.get(entry.getKey()).get("readOnly"))&&!ModelSchema.equivalent(t.data.get(entry.getKey()),entry.getValue()))throw bad("测试输入包含隐藏或只读字段");
    if((ack||negative)&&input.entrySet().stream().anyMatch(e->!ModelSchema.equivalent(t.data.get(e.getKey()),e.getValue())))throw bad("抄送确认、退回或拒绝不能同时修改表单，请先保存修改");
    if(!ack&&!negative){
     var merged=new LinkedHashMap<>(t.data);merged.putAll(input);var full=t.forms.get(node.equals("revision")?"napplication":node);var config=full.get("presentation");
     var normalized=FormPresentation.enforce(full,config instanceof Map<?,?>?map(config):Map.of(),merged,t.data,action.equals("SAVE"));
     t.data=new LinkedHashMap<>(ModelSchema.data(t.schema,normalized,true));
     s.modelAccess.validateNormalized((String)t.definition.get("modelId"),t.owner,full,t.data,oldData);s.modelAccess.validateNormalized((String)t.definition.get("modelId"),actor,full,t.data,oldData);
     var rights=map(node(t,node).get("fields"));for(var f:ModelSchema.fields(full)){String key=f.get("key").toString();if(!f.containsKey("calculation")&&!ModelSchema.equivalent(oldData.get(key),t.data.get(key))&&!Set.of("EDIT","REQUIRED").contains(rights.getOrDefault(key,"HIDDEN")))throw bad("联动不能修改节点隐藏或只读字段");}
     if(!action.equals("SAVE")){var subset=new LinkedHashMap<String,Object>();for(var f:ModelSchema.fields(visible))if(t.data.containsKey(f.get("key")))subset.put(f.get("key").toString(),t.data.get(f.get("key")));ModelSchema.data(visible,subset,false);}
    }
    if(!action.equals("SAVE"))FlowOpinions.check(node(t,node),action,comment);
    if(action.equals("SUBMIT")||node.equals("revision")&&action.equals("APPROVE"))if(!s.people.applicationAllowed(t.definition,t.applicant,t.data,new HashMap<>()))throw bad("所选发起人不在申请操作组范围内");
    if(action.equals("SAVE")){log(t,node,"SAVE","已保存测试填写内容（仅测试内存）");}
    else if(action.equals("SUBMIT")){
     s.models.require(actor,"workflow:start","flow:"+t.flow+":start","records:read","model:"+t.definition.get("modelId")+":read","records:write","model:"+t.definition.get("modelId")+":create");
     if(!s.people.applicationAllowed(t.definition,t.applicant,t.data,new HashMap<>()))throw bad("所选发起人不在申请操作组范围内");
     var vars=new HashMap<String,Object>(variables(t.definition,t.data));vars.put("applicant",t.applicant);vars.put("returned",false);t.status="RUNNING";t.history.add(Map.of("node","napplication","actor",actor,"decision","SUBMIT","comment",comment));
     var def=engine.getRepositoryService().createProcessDefinitionQuery().deploymentId(t.deployment).singleResult();t.process=engine.getRuntimeService().startProcessInstanceById(def.getId(),t.id,vars).getId();
    }else if(action.equals("RETURN")){
     var activities=engine.getRuntimeService().createExecutionQuery().processInstanceId(t.process).onlyChildExecutions().list().stream().map(e->e.getActivityId()).filter(Objects::nonNull).distinct().toList();
     engine.getRuntimeService().createChangeActivityStateBuilder().processInstanceId(t.process).moveActivityIdsToSingleActivityId(activities,"revision").changeState();t.status="RETURNED";log(t,node,"RETURN","退回申请人修改");t.history.add(Map.of("node",node,"actor",actor,"decision","RETURN","comment",comment));
    }else if(action.equals("REJECT")){engine.getRuntimeService().deleteProcessInstance(t.process,"test reject");t.status="REJECTED";log(t,node,"REJECT","测试流程已拒绝");t.history.add(Map.of("node",node,"actor",actor,"decision","REJECT","comment",comment));}
    else{
     if(!node.equals("revision"))s.models.require(actor,"workflow:tasks","workflow:approve");
     var plan=plan(task);if(ack&&!ModelSchema.equivalent(oldData,t.data))throw bad("抄送确认不能修改表单");
     t.history.add(Map.of("node",node,"actor",actor,"decision",node.equals("revision")?"RESUBMIT":"APPROVE","comment",comment));log(t,node,"APPROVE","模拟操作人已提交");t.status="RUNNING";
     if(!plan.isEmpty()){FlowOperatorPlan.approve(plan,actor);var copies=FlowOperatorPlan.takeCopies(plan);if(!copies.isEmpty())log(t,node,"ISOLATED","抄送已模拟；未发送真实通知");}
     if(!plan.isEmpty()&&!FlowOperatorPlan.active(plan).isEmpty()){engine.getTaskService().setVariableLocal(task.getId(),"operatorPlan",s.json.writeValueAsString(plan));}
     else{var vars=new HashMap<String,Object>(variables(t.definition,t.data));vars.put("decisionActor",actor);vars.put("returned",false);engine.getTaskService().complete(task.getId(),vars);}
    }
   }catch(RuntimeException e){t.visits=oldVisits;t.data=oldData;t.log=oldLog;t.history=oldHistory;t.status=oldStatus;t.process=oldProcess;t.version=oldVersion;t.actor=oldActor;String message=e.getMessage();Throwable cause=e;while(cause.getCause()!=null){cause=cause.getCause();if(cause instanceof org.springframework.web.server.ResponseStatusException r)message=r.getReason();}log(t,node,"ERROR",Objects.toString(message,"测试执行失败"));if(e instanceof org.springframework.web.server.ResponseStatusException r)throw r;throw bad(Objects.toString(message,"测试执行失败"));}finally{current.remove();}
   // Each branch above makes one atomic engine mutation. Its delegates share
   // that transaction. Once it commits, response/audit failure must not restore
   // stale in-memory state over an already-advanced process.
   t.version++;
   if(t.process!=null&&t.status.equals("RUNNING")&&engine.getRuntimeService().createProcessInstanceQuery().processInstanceId(t.process).count()==0){t.status="APPROVED";log(t,"narchive","ARCHIVED","测试归档完成；未生成正式单据或待办");}
   audit(t,action.toLowerCase());return view(t,"",actor);
  }
 }
 private void effects(Session t,Map<String,Object> node,String phase){
  if(node.get("assignments") instanceof Map<?,?> a&&a.get(phase) instanceof List<?> rows&&!rows.isEmpty()){
   String effectActor=(phase.equals("before")&&!"narchive".equals(node.get("id"))||"COPY".equals(node.get("kind"))&&!FlowOperatorPlan.configured(node))?t.applicant:t.actor;String model=(String)t.definition.get("modelId");s.models.require(effectActor,"records:read","records:write","model:"+model+":edit");var previous=copy(t.data);var patch=new LinkedHashMap<String,Object>();var rights=map(node.get("fields"));
   for(Object raw:rows){var m=map(raw);String target=(String)m.get("target");if(!Set.of("EDIT","REQUIRED").contains(rights.getOrDefault(target,"HIDDEN")))throw bad("节点赋值不能修改只读字段");if(m.get("source") instanceof String source&&"HIDDEN".equals(rights.getOrDefault(source,"HIDDEN")))throw bad("节点赋值不能读取隐藏字段");patch.put(target,m.containsKey("source")?previous.get(m.get("source")):m.get("value"));}
   var merged=s.modelAccess.merge(model,effectActor,patch,previous);s.modelAccess.merge(model,t.owner,patch,previous);var full=t.forms.get(node.get("id"));var config=full.get("presentation");var normalized=FormPresentation.enforce(full,config instanceof Map<?,?>?map(config):Map.of(),merged,previous,phase.equals("before"));t.data=new LinkedHashMap<>(ModelSchema.data(t.schema,normalized,phase.equals("before")));s.modelAccess.validateNormalized(model,effectActor,full,t.data,previous);s.modelAccess.validateNormalized(model,t.owner,full,t.data,previous);
   for(var f:ModelSchema.fields(full)){String k=(String)f.get("key");if(!f.containsKey("calculation")&&!ModelSchema.equivalent(previous.get(k),t.data.get(k))&&!Set.of("EDIT","REQUIRED").contains(rights.getOrDefault(k,"HIDDEN")))throw bad("节点赋值联动不能修改只读字段");}
   log(t,node.get("id").toString(),"ASSIGN","已执行测试字段赋值："+phase+"；字段："+String.join("、",patch.keySet()));
  }
  if(node.get("hooks") instanceof Map<?,?> h&&h.get(phase) instanceof List<?> hooks&&!hooks.isEmpty())log(t,node.get("id").toString(),"ISOLATED",phase+" 配置动作 "+hooks.size()+" 项：已隔离，未执行接口、子流程或业务写入");
 }
 private void prepare(DelegateExecution e){var t=context();var n=node(t,e.getCurrentActivityId().substring(8));effects(t,n,"before");if(((List<?>)n.get("before")).contains("VALIDATE_FORM"))ModelSchema.data(t.schema,t.data);e.setVariables(variables(t.definition,t.data));var resolution=s.people.resolveNode(n,people(t));if(resolution.users().isEmpty())throw bad("节点“"+n.get("name")+"”没有有效审批人");e.setVariable("participants_"+n.get("id"),new ArrayList<>(resolution.users()));if(FlowOperatorPlan.configured(n)){var plan=s.people.operatorPlan(n,people(t));var copies=FlowOperatorPlan.takeCopies(plan);if(!copies.isEmpty())log(t,(String)n.get("id"),"ISOLATED","已模拟抄送，未发送消息");e.setVariable("operator_plan_"+n.get("id"),s.json.writeValueAsString(plan));e.setVariable("operator_wait_"+n.get("id"),!FlowOperatorPlan.active(plan).isEmpty());}log(t,(String)n.get("id"),"ENTER","进入 "+n.get("name")+"，操作人："+String.join("、",resolution.users()));}
 private void taskCreated(DelegateTask task){var t=context();var n=node(t,task.getTaskDefinitionKey());if(FlowOperatorPlan.configured(n)){task.setVariableLocal("operatorPlan",task.getVariable("operator_plan_"+n.get("id")));}else if(task.getAssignee()==null)for(Object user:(List<?>)task.getVariable("participants_"+n.get("id")))task.addCandidateUser(user.toString());}
 private void completeNode(DelegateExecution e){var t=context();var n=node(t,e.getCurrentActivityId().substring(9));effects(t,n,"after");e.setVariables(variables(t.definition,t.data));log(t,(String)n.get("id"),"LEAVE","节点办理完成");}
 private void automatic(DelegateExecution e){var t=context();String id=e.getCurrentActivityId();var n=id.startsWith("terminal_")?node(t,"n"+id.substring(9)):node(t,id.substring(5));log(t,(String)n.get("id"),"ENTER","进入 "+n.get("name"));effects(t,n,"before");if(((List<?>)n.get("before")).contains("VALIDATE_FORM"))ModelSchema.data(t.schema,t.data);if(id.equals("terminal_application")&&!s.people.applicationAllowed(t.definition,t.applicant,t.data,new HashMap<>()))throw bad("申请节点赋值后的数据不满足发起操作组条件");if(id.startsWith("auto_")&&s.people.resolveNode(n,people(t)).users().isEmpty())throw bad("抄送节点没有有效接收人");if(id.startsWith("auto_"))log(t,(String)n.get("id"),"ISOLATED","模拟抄送节点，未产生真实消息");effects(t,n,"after");e.setVariables(variables(t.definition,t.data));}
 private void route(DelegateExecution e){var t=context();String group=e.getCurrentActivityId().substring(6);String selected=t.definition.containsKey("connections")?FlowConnections.choose(t.definition,group,t.data):FlowGraph.choose(FlowGraph.find(FlowGraph.steps(t.definition.get("routing")),group),t.data);e.setVariable("branch_"+group,selected);log(t,group,"ROUTE","出口命中："+selected);if(t.definition.containsKey("connections"))for(var edge:FlowConnections.edges(t.definition))if(selected.equals(edge.get("id"))&&edge.get("hooks") instanceof List<?> h&&!h.isEmpty())log(t,group,"ISOLATED","出口动作已隔离，未执行业务写入");}
}
