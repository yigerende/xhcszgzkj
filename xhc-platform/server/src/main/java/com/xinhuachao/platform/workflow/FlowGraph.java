package com.xinhuachao.platform.workflow;
import java.util.*;
import org.flowable.bpmn.model.*;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Structured acyclic routes compile to real Flowable gateways and joins. */
public final class FlowGraph {
 private FlowGraph(){}
 @SuppressWarnings("unchecked") public static List<Map<String,Object>> steps(Object raw){return (List<Map<String,Object>>)raw;}
 public static void validate(Map<String,Object> d,Map<String,Object> schema){if(!d.containsKey("routing"))return;var seen=new HashSet<String>();var ids=new HashSet<String>();validateSteps(d.get("routing"),schema,seen,ids,0);var all=new HashSet<>(nodes(d).stream().map(n->(String)n.get("id")).toList());if(!all.equals(seen))throw bad("每个业务节点必须且只能连接到一处流程路径");}
 private static void validateSteps(Object raw,Map<String,Object> schema,Set<String> seen,Set<String> ids,int depth){
  if(depth>4||!(raw instanceof List<?> list)||list.size()>60)throw bad("流程路径最多嵌套 4 层，每段最多 60 项");
  for(Object item:list){if(!(item instanceof Map<?,?> m))throw bad("流程路径格式无效");if(m.keySet().equals(Set.of("node"))){if(!(m.get("node") instanceof String id)||!seen.add(id))throw bad("流程节点不能重复连接");continue;}
   if(!m.keySet().equals(Set.of("id","type","branches"))||!(m.get("id") instanceof String id)||!id.matches("g[a-z0-9_]{1,29}")||!ids.add(id)||ids.stream().filter(x->x.startsWith("g")).count()>20||!Set.of("CONDITION","PARALLEL").contains(m.get("type"))||!(m.get("branches") instanceof List<?> branches)||branches.size()<2||branches.size()>8)throw bad("分支需配置 2–8 条路径，分支组标识须唯一");
   int defaults=0;for(int i=0;i<branches.size();i++){if(!(branches.get(i) instanceof Map<?,?> b)||!b.keySet().equals(Set.of("id","name","conditions","match","default","steps"))||!(b.get("id") instanceof String bid)||!bid.matches("b[a-z0-9_]{1,29}")||!ids.add(bid)||!(b.get("default") instanceof Boolean)||!(b.get("conditions") instanceof List<?> conditions)||conditions.size()>12||!Set.of("ALL","ANY").contains(b.get("match")))throw bad("分支条件格式无效");text(b.get("name"),80);
    boolean fallback=Boolean.TRUE.equals(b.get("default"));if("CONDITION".equals(m.get("type"))){if(fallback){defaults++;if(i!=branches.size()-1||!conditions.isEmpty())throw bad("其他情况分支必须放在末尾且不设置条件");}else if(conditions.isEmpty())throw bad("条件分支至少配置一个条件");}else if(fallback||!conditions.isEmpty())throw bad("并行分支全部执行，不配置筛选条件");
    for(Object c:conditions){if(!(c instanceof Map<?,?> condition)||!Set.of("field","op","value").containsAll(condition.keySet())||!Set.of("EQ","NE","GT","GE","LT","LE","EMPTY","NOT_EMPTY","CONTAINS").contains(condition.get("op"))||ModelSchema.fields(schema).stream().noneMatch(f->Objects.equals(f.get("key"),condition.get("field"))&&!Set.of("section","subtable","attachment","location").contains(f.get("type"))))throw bad("分支条件字段或比较方式无效");Object value=condition.get("value");if(!(value==null||value instanceof String||value instanceof Number||value instanceof Boolean)||String.valueOf(value).length()>500)throw bad("分支比较值无效");}
    validateSteps(b.get("steps"),schema,seen,ids,depth+1);
   }if("CONDITION".equals(m.get("type"))&&defaults!=1)throw bad("条件分支必须有且只有一个其他情况分支");
  }
 }
 public static Map<String,Object> find(List<Map<String,Object>> steps,String id){for(var step:steps)if(step.containsKey("branches")){if(id.equals(step.get("id")))return step;for(Object b:(List<?>)step.get("branches")){var found=find(steps(map(b).get("steps")),id);if(found!=null)return found;}}return null;}
 public static String choose(Map<String,Object> group,Map<String,Object> data){for(Object raw:(List<?>)group.get("branches")){var b=map(raw);var conditions=(List<?>)b.get("conditions");if(Boolean.TRUE.equals(b.get("default"))||("ANY".equals(b.get("match"))?conditions.stream().anyMatch(c->FormPresentation.matches(map(c),data)):conditions.stream().allMatch(c->FormPresentation.matches(map(c),data))))return (String)b.get("id");}throw bad("条件分支缺少默认路径");}
 public static BpmnModel bpmn(String key,String name,Map<String,Object> d){var model=new BpmnModel();var p=new org.flowable.bpmn.model.Process();p.setId(key);p.setName(name);p.setExecutable(true);model.addProcess(p);var start=new StartEvent();start.setId("start");p.addFlowElement(start);var end=new EndEvent();end.setId("end");p.addFlowElement(end);var revision=new UserTask();revision.setId("revision");revision.setName("退回修改");revision.setAssignee("${applicant}");p.addFlowElement(revision);
  String tail="end";if(d.containsKey("archive")){service(p,"terminal_archive","${workflowAutomaticNode}");edge(p,"terminal_archive",tail,null);tail="terminal_archive";}
  String entry=sequence(p,steps(d.get("routing")),tail,d);if(d.containsKey("application")){service(p,"terminal_application","${workflowAutomaticNode}");edge(p,"terminal_application",entry,null);entry="terminal_application";}
  // A parallel split must have one incoming sequence: otherwise Flowable waits for
  // both start and resubmit tokens. Merge those alternative entries with XOR first.
  var merge=new ExclusiveGateway();merge.setId("entry");p.addFlowElement(merge);
  edge(p,"start","entry",null);edge(p,"revision","entry",null);edge(p,"entry",entry,null);return model;
 }
 private static String sequence(org.flowable.bpmn.model.Process p,List<Map<String,Object>> steps,String next,Map<String,Object> d){for(int i=steps.size()-1;i>=0;i--){var step=steps.get(i);if(step.containsKey("node")){String id=(String)step.get("node");var node=nodes(d).stream().filter(n->id.equals(n.get("id"))).findFirst().orElseThrow();node(p,node,next);next="gate_"+id;}else{String id=(String)step.get("id"),join="join_"+id,split="split_"+id;boolean parallel="PARALLEL".equals(step.get("type"));Gateway out=parallel?new ParallelGateway():new ExclusiveGateway(),in=parallel?new ParallelGateway():new ExclusiveGateway();out.setId(split);in.setId(join);p.addFlowElement(out);p.addFlowElement(in);edge(p,join,next,null);
    for(Object raw:(List<?>)step.get("branches")){var b=map(raw);String pass="pass_"+b.get("id");var gateway=new ExclusiveGateway();gateway.setId(pass);p.addFlowElement(gateway);edge(p,pass,join,null);String target=sequence(p,steps(b.get("steps")),pass,d);edge(p,split,target,parallel?null:"${branch_"+id+" == '"+b.get("id")+"'}");}
    if(parallel)next=split;else{String route="route_"+id;service(p,route,"${workflowRouteEvaluation}");edge(p,route,split,null);next=route;}
   }}return next;}
 static void node(org.flowable.bpmn.model.Process p,Map<String,Object> n,String next){String id=(String)n.get("id");var gate=new ExclusiveGateway();gate.setId("gate_"+id);p.addFlowElement(gate);edge(p,gate.getId(),next,"${take_"+id+" == false}");
  if("COPY".equals(n.get("kind"))&&!FlowOperatorPlan.configured(n)){service(p,"auto_"+id,"${workflowAutomaticNode}");edge(p,gate.getId(),"auto_"+id,"${take_"+id+" == true}");edge(p,"auto_"+id,next,null);return;}
  service(p,"prepare_"+id,"${workflowParticipantPreparation}");edge(p,gate.getId(),"prepare_"+id,"${take_"+id+" == true}");if(FlowOperatorPlan.configured(n)){var dispatch=new ExclusiveGateway();dispatch.setId("operators_"+id);p.addFlowElement(dispatch);edge(p,"prepare_"+id,dispatch.getId(),null);edge(p,dispatch.getId(),id,"${operator_wait_"+id+" == true}");edge(p,dispatch.getId(),"complete_"+id,"${operator_wait_"+id+" == false}");}else edge(p,"prepare_"+id,id,null);var task=new UserTask();task.setId(id);task.setName((String)n.get("name"));String mode=(String)n.getOrDefault("approvalMode","ANY");if(!FlowOperatorPlan.configured(n)&&!mode.equals("ANY")){var multi=new MultiInstanceLoopCharacteristics();multi.setSequential(mode.equals("SEQUENTIAL"));multi.setInputDataItem("participants_"+id);multi.setElementVariable("approvalUser");task.setLoopCharacteristics(multi);task.setAssignee("${approvalUser}");}
  var listener=new FlowableListener();listener.setEvent("create");listener.setImplementationType("delegateExpression");listener.setImplementation("${workflowNodeListener}");task.setTaskListeners(List.of(listener));p.addFlowElement(task);service(p,"complete_"+id,"${workflowNodeCompletion}");edge(p,id,"complete_"+id,null);edge(p,"complete_"+id,next,null);
 }
 static void service(org.flowable.bpmn.model.Process p,String id,String expression){var task=new ServiceTask();task.setId(id);task.setImplementationType("delegateExpression");task.setImplementation(expression);p.addFlowElement(task);}
}
