package com.xinhuachao.platform.workflow;

import java.util.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Optional named participant groups. Absent groups retain the original source policy. */
public final class FlowOperatorGroups {
 private FlowOperatorGroups() {}
 public static boolean configured(Map<String,Object> node){return node.get("approverPolicy") instanceof Map<?,?> p&&p.containsKey("groups");}
 public static List<Map<String,Object>> groups(Map<String,Object> node){return configured(node)?((List<?>)map(node.get("approverPolicy")).get("groups")).stream().map(FlowDefinition::map).toList():List.of();}
 public static void validate(Map<String,Object> node,Map<String,Object> schema){
  if(!configured(node))return;
  var raw=map(node.get("approverPolicy")).get("groups");
  if(!(raw instanceof List<?> list)||list.isEmpty()||list.size()>10)throw bad("操作组需配置 1–10 组");
  var ids=new HashSet<String>();int count=0;
  for(Object item:list){
   if(!(item instanceof Map<?,?> g)||!g.keySet().equals(Set.of("id","name","condition","sources"))||!(g.get("id") instanceof String id)||!id.matches("og[a-z0-9_]{1,30}")||!ids.add(id))throw bad("操作组标识或配置无效");
   text(g.get("name"),80);FlowConnections.condition(g.get("condition"),schema,0,new int[]{0});
   if(!(g.get("sources") instanceof List<?> sources)||sources.isEmpty()||sources.size()>10)throw bad("每个操作组需配置 1–10 个人员来源");
   count+=sources.size();if(count>30)throw bad("一个节点最多配置 30 个操作组人员来源");
   for(Object source:sources){if(!(source instanceof Map<?,?>))throw bad("操作组人员来源无效");FlowParticipants.validate(map(source),schema,0);}
  }
 }
 public static List<Map<String,Object>> sources(Map<String,Object> node,boolean fallback){
  var result=new ArrayList<Map<String,Object>>();
  var p=node.get("approverPolicy") instanceof Map<?,?>?map(node.get("approverPolicy")):Map.<String,Object>of();
  if(configured(node)){for(var g:groups(node))for(Object a:(List<?>)g.get("sources"))result.add(map(a));}
  else{result.add(map(node.get("approver")));if(p.get("additionalSources") instanceof List<?> list)for(Object a:list)result.add(map(a));}
  if(fallback&&p.get("fallback") instanceof Map<?,?>)result.add(map(p.get("fallback")));
  return result;
 }
 public static boolean visible(Object condition,Set<String> fields){
  if(condition==null)return true;var c=map(condition);if(c.containsKey("pending"))return false;
  if(c.get("conditions") instanceof List<?> children)return children.stream().allMatch(x->visible(x,fields));
  return fields.contains(c.get("field"));
 }
}
