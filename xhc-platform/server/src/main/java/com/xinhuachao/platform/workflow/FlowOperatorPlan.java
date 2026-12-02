package com.xinhuachao.platform.workflow;

import java.util.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.map;

/** A frozen rule plan. Same-batch rules must all finish; ANY is local to its source. */
public final class FlowOperatorPlan {
 private FlowOperatorPlan(){}
 public static boolean configured(Map<String,Object> node){return node.containsKey("approver")&&FlowOperatorGroups.sources(node,false).stream().anyMatch(s->s.containsKey("processingMode")||s.containsKey("batch")||s.containsKey("condition"));}
 public static String mode(Map<String,Object> node,Map<String,Object> source){return (String)source.getOrDefault("processingMode",Set.of("COPY","COPY_ACK").contains(node.getOrDefault("kind","APPROVAL"))?node.get("kind"):node.getOrDefault("approvalMode","ANY"));}
 public static List<Map<String,Object>> parse(Object raw,tools.jackson.databind.ObjectMapper json){return ((List<?>)json.readValue(raw.toString(),List.class)).stream().map(FlowDefinition::map).toList();}
 public static boolean done(Map<String,Object> rule){var completed=(List<?>)rule.get("done");return "COPY".equals(rule.get("mode"))?Boolean.TRUE.equals(rule.get("sent")):("ANY".equals(rule.get("mode"))?!completed.isEmpty():completed.containsAll((List<?>)rule.get("users")));}
 public static int batch(List<Map<String,Object>> plan){return plan.stream().filter(r->!done(r)).mapToInt(r->((Number)r.get("batch")).intValue()).min().orElse(-1);}
 public static List<String> pending(Map<String,Object> r){var users=((List<?>)r.get("users")).stream().map(Object::toString).filter(u->!((List<?>)r.get("done")).contains(u)).toList();return "SEQUENTIAL".equals(r.get("mode"))&&!users.isEmpty()?users.subList(0,1):users;}
 public static List<String> active(List<Map<String,Object>> plan){int batch=batch(plan);return plan.stream().filter(r->!done(r)&&!"COPY".equals(r.get("mode"))&&((Number)r.get("batch")).intValue()==batch).flatMap(r->pending(r).stream()).distinct().toList();}
 public static boolean acknowledgement(List<Map<String,Object>> plan,String user){int batch=batch(plan);var current=plan.stream().filter(r->!done(r)&&((Number)r.get("batch")).intValue()==batch&&pending(r).contains(user)).toList();return !current.isEmpty()&&current.stream().allMatch(r->"COPY_ACK".equals(r.get("mode")));}
 public static List<String> takeCopies(List<Map<String,Object>> plan){var result=new LinkedHashSet<String>();for(int i=0;i<=plan.size();i++){int batch=batch(plan);if(batch<0)break;boolean sent=false;for(var r:plan)if(!done(r)&&"COPY".equals(r.get("mode"))&&((Number)r.get("batch")).intValue()==batch){result.addAll((List<String>)r.get("users"));r.put("sent",true);sent=true;}if(!sent||!active(plan).isEmpty())break;}return List.copyOf(result);}
 public static void approve(List<Map<String,Object>> plan,String user){int batch=batch(plan);boolean found=false;for(var r:plan)if(!done(r)&&((Number)r.get("batch")).intValue()==batch&&pending(r).contains(user)){((List<String>)r.get("done")).add(user);found=true;}if(!found)throw com.xinhuachao.platform.models.ModelSchema.bad("此操作人当前没有可提交的规则或批次");}
 public static void replace(List<Map<String,Object>> plan,String from,String to){int batch=batch(plan);for(var r:plan)if(!done(r)&&((Number)r.get("batch")).intValue()==batch&&pending(r).contains(from)){var users=(List<String>)r.get("users");if(users.contains(to))throw com.xinhuachao.platform.models.ModelSchema.bad("目标人员已在当前操作人规则中");users.set(users.indexOf(from),to);}}
}
