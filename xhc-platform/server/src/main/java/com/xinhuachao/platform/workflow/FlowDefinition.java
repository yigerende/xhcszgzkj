package com.xinhuachao.platform.workflow;

import java.util.*;
import java.math.BigDecimal;
import org.flowable.bpmn.model.*;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Closed configuration compiled into BPMN. No user-supplied scripts, XML or expressions. */
public final class FlowDefinition {
 private FlowDefinition() {}
 @SuppressWarnings("unchecked") public static List<Map<String,Object>> nodes(Map<String,Object> d){return (List<Map<String,Object>>)d.get("nodes");}
 @SuppressWarnings("unchecked") public static Map<String,Object> map(Object o){return (Map<String,Object>)o;}
 static String text(Object v,int max){if(!(v instanceof String s)||s.isBlank()||s.length()>max||!s.equals(s.trim())||s.contains("${")||s.contains("#{"))throw bad("流程名称或标识格式错误；不允许表达式");return (String)v;}
 static boolean choice(Object value,String... choices){return value instanceof String s&&Arrays.asList(choices).contains(s);}
 public static void validate(Map<String,Object> d,Map<String,Object> schema){
  if(d==null||(!d.keySet().containsAll(Set.of("modelId","modelVersion","nodes","beforeSubmit","afterComplete"))||!Set.of("modelId","modelVersion","nodes","beforeSubmit","afterComplete","routing","application","archive","connections","preparation","layout","formLogic","features","withdrawal","startMode").containsAll(d.keySet())))throw bad("流程配置包含不支持的内容");
  if(d.containsKey("startMode")&&!choice(d.get("startMode"),"MANUAL","BUSINESS"))throw bad("发起方式无效");
  text(d.get("modelId"),40);
  if(!(d.get("modelVersion") instanceof Number v)||v.intValue()<1||v.doubleValue()!=v.intValue())throw bad("请选择已发布的表单版本");
  if(!(d.get("nodes") instanceof List<?> list)||list.size()>60)throw bad("最多配置 60 个业务节点");
  if(!List.of("VALIDATE_FORM").equals(d.get("beforeSubmit"))||!List.of("WRITE_STATUS").equals(d.get("afterComplete")))throw bad("仅支持平台内置提交校验与完成回写");
  var keys=new HashSet<String>();ModelSchema.fields(schema).forEach(f->keys.add((String)f.get("key")));var ids=new HashSet<String>();
  for(var raw:list){
   if(!(raw instanceof Map<?,?> node)||!node.keySet().containsAll(Set.of("id","name","approver","condition","fields","before","after"))||!Set.of("id","name","approver","condition","fields","before","after","approvalMode","approverPolicy","formView","hooks","kind","opinion","assignments","reclaim").containsAll(node.keySet()))throw bad("审批节点配置不正确");
   if(!choice(map(node).getOrDefault("kind","APPROVAL"),"APPROVAL","HANDLE","COPY","COPY_ACK"))throw bad("节点类型无效");
   if(!FlowOperatorPlan.configured(map(node))&&"COPY_ACK".equals(node.get("kind"))&&(!"ALL".equals(node.get("approvalMode"))||!(node.get("fields") instanceof Map<?,?> rights)||rights.values().stream().anyMatch(v2->!choice(v2,"READ","HIDDEN"))))throw bad("抄送需提交节点必须全部人员确认，表单字段仅允许查看或隐藏");
   String id=text(node.get("id"),30);if(!id.matches("n[a-z0-9_]{1,29}")||!ids.add(id))throw bad("节点标识必须唯一且以 n 开头");text(node.get("name"),80);
   if(!(node.get("approver") instanceof Map<?,?>))throw bad("请选择审批来源");FlowParticipants.validatePolicy(map(node),schema);FlowOpinions.validate(map(node));FlowReclaimPolicy.validateNode(map(node));
   if(!(node.get("fields") instanceof Map<?,?> f)||!f.keySet().equals(keys)||!f.values().stream().allMatch(x->choice(x,"HIDDEN","READ","EDIT","REQUIRED")))throw bad("请配置每个字段的节点权限");
   if(!(node.get("before") instanceof List<?> before)||before.size()>1||!before.stream().allMatch(x->choice(x,"VALIDATE_FORM"))||!(node.get("after") instanceof List<?> after)||after.size()>1||!after.stream().allMatch(x->choice(x,"RECORD_CHECKPOINT")))throw bad("节点动作仅支持平台内置动作");
   if(node.get("condition")!=null){
    if(!(node.get("condition") instanceof Map<?,?> c)||!c.keySet().equals(Set.of("field","op","value"))||!choice(c.get("op"),"GE","GT","LE","LT","EQ")||!(c.get("value") instanceof Number))throw bad("条件仅支持数字字段比较");
    if(ModelSchema.fields(schema).stream().noneMatch(f2->Objects.equals(f2.get("key"),c.get("field"))&&Set.of("number","money").contains(f2.get("type"))))throw bad("条件字段必须为金额或数字");
    try{var n=new BigDecimal(c.get("value").toString());if(n.abs().compareTo(new BigDecimal("999999999999.99"))>0||n.scale()>6)throw new IllegalArgumentException();}catch(Exception e){throw bad("条件阈值无效");}
   }
  }
  if(d.containsKey("connections"))FlowConnections.validate(d,schema);else FlowGraph.validate(d,schema);
  if(list.isEmpty()&&(!d.containsKey("application")||!d.containsKey("archive")))throw bad("直归档流程必须配置申请和归档节点");
  FlowFeatures.validate(d);FlowReclaimPolicy.validate(d);
  FlowLayout.validate(d);
  FlowFormLogic.validate(d,schema);
  if(d.containsKey("preparation")){if(!(d.get("preparation") instanceof List<?> notes)||notes.size()>200)throw bad("配置准备清单过长");for(Object note:notes){if(!(note instanceof Map<?,?> n)||!n.keySet().equals(Set.of("id","detail","resolved"))||!(n.get("resolved") instanceof Boolean))throw bad("配置准备项目格式无效");text(n.get("id"),100);text(n.get("detail"),2000);}}
  for(String key:List.of("application","archive"))if(d.containsKey(key)){if(!(d.get(key) instanceof Map<?,?>))throw bad("申请或归档节点无效");var terminal=map(d.get(key));if(!("n"+key).equals(terminal.get("id"))||!(terminal.get("approver") instanceof Map<?,?> actor)||terminal.get("condition")!=null||!"APPROVAL".equals(terminal.getOrDefault("kind","APPROVAL")))throw bad("申请归档节点配置无效");var basic=new LinkedHashMap<String,Object>();for(String k:List.of("modelId","modelVersion","beforeSubmit","afterComplete"))basic.put(k,d.get(k));basic.put("nodes",List.of(terminal));validate(basic,schema);if(terminal.get("approverPolicy") instanceof Map<?,?> scope&&(!"ALLOW".equals(scope.getOrDefault("self",null)==null?"ALLOW":scope.get("self"))||!"ALLOW".equals(scope.getOrDefault("repeat",null)==null?"ALLOW":scope.get("repeat"))||scope.get("fallback")!=null))throw bad("申请和归档操作组不使用审批自审、重复审批或候补策略");for(var source:FlowOperatorGroups.sources(terminal,true))if(!"ANY".equals(source.getOrDefault("processingMode","ANY"))||((Number)source.getOrDefault("batch",0)).intValue()!=0)throw bad("申请和归档操作组设置人员范围，不设置审批处理方式或批次");}
  if(!nodes(d).isEmpty()&&!d.containsKey("connections")&&!d.containsKey("routing")&&nodes(d).stream().allMatch(n->n.get("condition")!=null))throw bad("至少需要一个无条件审批节点");
 }
 public static Map<String,Object> variables(Map<String,Object> d,Map<String,Object> data){
  var out=new HashMap<String,Object>();for(var n:nodes(d)){boolean matches=true;if(n.get("condition")!=null){var c=map(n.get("condition"));Object value=data.get(c.get("field"));matches=false;if(value instanceof Number){int cmp=new BigDecimal(value.toString()).compareTo(new BigDecimal(c.get("value").toString()));matches=switch((String)c.get("op")){case "GE"->cmp>=0;case "GT"->cmp>0;case "LE"->cmp<=0;case "LT"->cmp<0;default->cmp==0;};}}out.put("take_"+n.get("id"),matches);}return out;
 }
 public static BpmnModel bpmn(String key,String name,Map<String,Object> d){
  if(d.containsKey("connections"))return FlowConnections.bpmn(key,name,d);
  if(d.containsKey("routing")||d.containsKey("application")||d.containsKey("archive")||nodes(d).stream().anyMatch(n->n.containsKey("kind")||FlowOperatorPlan.configured(n))){var graph=new LinkedHashMap<>(d);graph.putIfAbsent("routing",nodes(d).stream().map(n->Map.of("node",n.get("id"))).toList());return FlowGraph.bpmn(key,name,graph);}
  var model=new BpmnModel();var p=new org.flowable.bpmn.model.Process();p.setId(key);p.setName(name);p.setExecutable(true);model.addProcess(p);
  var start=new StartEvent();start.setId("start");p.addFlowElement(start);var end=new EndEvent();end.setId("end");p.addFlowElement(end);
  var revision=new UserTask();revision.setId("revision");revision.setName("退回修改");revision.setAssignee("${applicant}");p.addFlowElement(revision);
  var ns=nodes(d);edge(p,"start","gate_"+ns.getFirst().get("id"),null);edge(p,"revision","gate_"+ns.getFirst().get("id"),null);
  for(int i=0;i<ns.size();i++){
   var n=ns.get(i);String id=(String)n.get("id"),next=i+1<ns.size()?"gate_"+ns.get(i+1).get("id"):"end";
   var gate=new ExclusiveGateway();gate.setId("gate_"+id);p.addFlowElement(gate);
   var prepare=new ServiceTask();prepare.setId("prepare_"+id);prepare.setImplementationType("delegateExpression");prepare.setImplementation("${workflowParticipantPreparation}");p.addFlowElement(prepare);
   var task=new UserTask();task.setId(id);task.setName((String)n.get("name"));
   String mode=(String)n.getOrDefault("approvalMode","ANY");if(!mode.equals("ANY")){var multi=new MultiInstanceLoopCharacteristics();multi.setSequential(mode.equals("SEQUENTIAL"));multi.setInputDataItem("participants_"+id);multi.setElementVariable("approvalUser");multi.setCompletionCondition("${returned == true}");task.setLoopCharacteristics(multi);task.setAssignee("${approvalUser}");}
   var listener=new FlowableListener();listener.setEvent("create");listener.setImplementationType("delegateExpression");listener.setImplementation("${workflowNodeListener}");task.setTaskListeners(List.of(listener));p.addFlowElement(task);
   var complete=new ServiceTask();complete.setId("complete_"+id);complete.setImplementationType("delegateExpression");complete.setImplementation("${workflowNodeCompletion}");p.addFlowElement(complete);
   var decision=new ExclusiveGateway();decision.setId("decision_"+id);p.addFlowElement(decision);
   edge(p,gate.getId(),prepare.getId(),"${take_"+id+" == true}");edge(p,prepare.getId(),id,null);edge(p,gate.getId(),next,"${take_"+id+" == false}");edge(p,id,decision.getId(),null);
   edge(p,decision.getId(),complete.getId(),"${returned == false}");edge(p,complete.getId(),next,null);edge(p,decision.getId(),"revision","${returned == true}");
  }return model;
 }
 static void edge(org.flowable.bpmn.model.Process p,String from,String to,String expression){var f=new SequenceFlow(from,to);f.setId("f_"+from+"_"+to);f.setConditionExpression(expression);p.addFlowElement(f);}
}
