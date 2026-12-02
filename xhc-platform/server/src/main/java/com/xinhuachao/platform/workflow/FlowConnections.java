package com.xinhuachao.platform.workflow;

import java.util.*;
import org.flowable.bpmn.model.*;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;

/** Explicit acyclic connections. One token, exactly one matching outlet; never guess a fallback. */
public final class FlowConnections {
 private FlowConnections() {}
 @SuppressWarnings("unchecked") public static List<Map<String,Object>> edges(Map<String,Object> d){return (List<Map<String,Object>>)d.get("connections");}
 public static void validate(Map<String,Object> d,Map<String,Object> schema){
  if(d.containsKey("routing")||!(d.get("connections") instanceof List<?> raw)||raw.isEmpty()||raw.size()>240||!d.containsKey("application")||!d.containsKey("archive"))throw bad("连线流程须有申请、归档及 1–240 条连线，不能同时使用分支树");
  var ids=new LinkedHashSet<String>(List.of("napplication","narchive"));nodes(d).forEach(n->{if(!ids.add((String)n.get("id")))throw bad("节点标识与申请或归档重复");if(n.get("condition")!=null)throw bad("连线流程请在出口设置条件");});
  var links=new HashSet<String>();
  for(Object o:raw){if(!(o instanceof Map<?,?> e)||(!e.keySet().containsAll(Set.of("id","name","from","to","condition"))||!Set.of("id","name","from","to","condition","hooks").containsAll(e.keySet()))||!(e.get("id") instanceof String id)||!id.matches("e[a-z0-9_]{1,39}")||!links.add(id)||!ids.contains(e.get("from"))||!ids.contains(e.get("to"))||"narchive".equals(e.get("from"))||"napplication".equals(e.get("to")))throw bad("流程连线标识、起点或终点无效");text(e.get("name"),100);condition(e.get("condition"),schema,0,new int[]{0});}
  var visited=new HashSet<String>();visit("napplication",d,new HashSet<>(),visited);
  if(!visited.equals(ids))throw bad("每个节点必须从申请节点可达");
  for(String id:ids)if(!id.equals("narchive")&&edges(d).stream().noneMatch(e->id.equals(e.get("from"))))throw bad("每个办理节点必须有通向归档的出口");
 }
 private static void visit(String id,Map<String,Object> d,Set<String> active,Set<String> seen){if(active.contains(id))throw bad("前向连线不允许成环，退回请使用办理操作");if(!seen.add(id))return;active.add(id);for(var e:edges(d))if(id.equals(e.get("from")))visit((String)e.get("to"),d,active,seen);active.remove(id);}
 public static void condition(Object raw,Map<String,Object> schema,int depth,int[] count){
  if(raw==null)return;if(depth>8||++count[0]>120||!(raw instanceof Map<?,?> c))throw bad("出口条件过深或格式无效");
  if(c.keySet().equals(Set.of("pending"))){text(c.get("pending"),500);return;}
  if(c.keySet().equals(Set.of("match","conditions"))){if(!Set.of("ALL","ANY").contains(c.get("match"))||!(c.get("conditions") instanceof List<?> children)||children.isEmpty()||children.size()>30)throw bad("出口条件组无效");children.forEach(x->condition(x,schema,depth+1,count));return;}
  if(!c.keySet().equals(Set.of("field","op","value"))||!(c.get("field") instanceof String f)||ModelSchema.fields(schema).stream().noneMatch(x->f.equals(x.get("key"))&&!Set.of("section","subtable","attachment","location").contains(x.get("type")))||!Set.of("EQ","NE","GT","GE","LT","LE","IN","NOT_IN","EMPTY","NOT_EMPTY","CONTAINS").contains(c.get("op")))throw bad("出口条件字段或比较方式无效");
  Object value=c.get("value");if(Set.of("IN","NOT_IN").contains(c.get("op"))){if(!(value instanceof List<?> list)||list.isEmpty()||list.size()>200)throw bad("属于条件需配置比较值");for(Object x:list)scalar(x);}else scalar(value);
 }
 private static void scalar(Object v){if(!(v==null||v instanceof String||v instanceof Boolean||v instanceof Number)||String.valueOf(v).length()>500)throw bad("出口比较值格式无效");}
 public static boolean pending(Object raw){if(!(raw instanceof Map<?,?> c))return false;if(c.containsKey("pending"))return true;return c.get("conditions") instanceof List<?> xs&&xs.stream().anyMatch(FlowConnections::pending);}
 public static Set<String> dependencies(Object raw){var out=new HashSet<String>();if(raw instanceof Map<?,?> c){if(c.get("field") instanceof String f)out.add(f);if(c.get("conditions") instanceof List<?> xs)xs.forEach(x->out.addAll(dependencies(x)));}return out;}
 private static Object id(Object v){return v instanceof Map<?,?> m?m.get("id"):v;}
 public static boolean matches(Object raw,Map<String,Object> data){
  if(raw==null)return true;var c=map(raw);if(c.containsKey("pending"))throw bad("出口条件尚待配置");
  if(c.get("conditions") instanceof List<?> children)return "ALL".equals(c.get("match"))?children.stream().allMatch(x->matches(x,data)):children.stream().anyMatch(x->matches(x,data));
  String op=(String)c.get("op");if(Set.of("IN","NOT_IN").contains(op)){Object v=data.get(c.get("field"));var values=v instanceof List<?> l?l:Collections.singletonList(v);boolean found=values.stream().map(FlowConnections::id).anyMatch(x->((List<?>)c.get("value")).stream().anyMatch(y->ModelSchema.equivalent(x,y)));return op.equals("IN")?found:!found;}
  return FormPresentation.matches(c,data);
 }
 public static String choose(Map<String,Object> d,String from,Map<String,Object> data){var matching=edges(d).stream().filter(e->from.equals(e.get("from"))&&matches(e.get("condition"),data)).toList();if(matching.size()!=1){com.xinhuachao.platform.audit.AuditContext.detail("flowFailure","ROUTING");throw bad(matching.isEmpty()?"找不到流转节点：当前节点没有符合条件的出口，请核对表单和流程配置":"找不到唯一的流转节点：当前节点有多个出口同时满足条件，请核对出口条件");}return (String)matching.getFirst().get("id");}
 public static Set<String> ancestors(Map<String,Object> d,String id){var out=new HashSet<String>();var queue=new ArrayDeque<String>();queue.add(id);while(!queue.isEmpty()){String current=queue.removeFirst();for(var e:edges(d))if(current.equals(e.get("to"))){String from=(String)e.get("from");if(out.add(from))queue.add(from);}}return out;}
 public static BpmnModel bpmn(String key,String name,Map<String,Object> d){
  var model=new BpmnModel();var p=new org.flowable.bpmn.model.Process();p.setId(key);p.setName(name);p.setExecutable(true);model.addProcess(p);
  var start=new StartEvent();start.setId("start");p.addFlowElement(start);var end=new EndEvent();end.setId("end");p.addFlowElement(end);
  var revision=new UserTask();revision.setId("revision");revision.setName("退回修改");revision.setAssignee("${applicant}");p.addFlowElement(revision);
  FlowGraph.service(p,"terminal_application","${workflowAutomaticNode}");FlowGraph.service(p,"terminal_archive","${workflowAutomaticNode}");edge(p,"start","terminal_application",null);edge(p,"revision","terminal_application",null);edge(p,"terminal_archive","end",null);
  var froms=new LinkedHashSet<String>(List.of("napplication"));for(var n:nodes(d)){String id=(String)n.get("id");froms.add(id);FlowGraph.node(p,n,"route_"+id);}
  edge(p,"terminal_application","route_napplication",null);
  for(String from:froms){
   FlowGraph.service(p,"route_"+from,"${workflowRouteEvaluation}");
   var split=new ExclusiveGateway();split.setId("out_"+from);p.addFlowElement(split);edge(p,"route_"+from,split.getId(),null);
   var outlets=edges(d).stream().filter(e->from.equals(e.get("from"))).toList();
   for(var e:outlets){
    String to=(String)e.get("to");var link=new SequenceFlow(split.getId(),to.equals("narchive")?"terminal_archive":"gate_"+to);link.setId((String)e.get("id"));link.setName((String)e.get("name"));
    // Flowable forbids a condition on a single gateway exit. The preceding route
    // delegate still enforces exactly one match, including a sole conditional exit.
    if(outlets.size()>1)link.setConditionExpression("${branch_"+from+" == '"+e.get("id")+"'}");
    p.addFlowElement(link);
   }
  }
  return model;
 }
}
