package com.xinhuachao.platform.workflow;

import java.util.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Opinion visibility is enforced before returning history, including print and copy. */
public final class FlowOpinions {
 private FlowOpinions() {}
 public static Map<String,Object> settings(Map<String,Object> node){
  return node!=null&&node.get("opinion") instanceof Map<?,?> m?map(m):Map.of("required","NEGATIVE","hideHistory",false,"visibleNodes",List.of(),"hidePeer",false,"placeholder","请填写签字意见","phrases",List.of());
 }
 public static void validate(Map<String,Object> node){
  if(!node.containsKey("opinion"))return;
  if(!(node.get("opinion") instanceof Map<?,?>))throw bad("签字意见配置无效");var p=settings(node);
  if(!p.keySet().equals(Set.of("required","hideHistory","visibleNodes","hidePeer","placeholder","phrases"))||!Set.of("OPTIONAL","NEGATIVE","ALL").contains(p.get("required"))||!(p.get("hideHistory") instanceof Boolean)||!(p.get("hidePeer") instanceof Boolean)||!(p.get("placeholder") instanceof String text)||text.length()>200)throw bad("签字意见配置无效");
  if(!(p.get("visibleNodes") instanceof List<?> nodes)||nodes.size()>62||nodes.stream().anyMatch(v->!(v instanceof String s)||!s.matches("n[a-z0-9_]{1,29}"))||new HashSet<>(nodes).size()!=nodes.size())throw bad("意见显示节点无效");
  if(!(p.get("phrases") instanceof List<?> phrases)||phrases.size()>12||phrases.stream().anyMatch(v->!(v instanceof String s)||s.isBlank()||s.length()>100))throw bad("最多设置 12 条、每条 100 字的常用意见");
 }
 public static String check(Map<String,Object> node,String action,String comment){
  String value=comment==null?"":comment.trim();if(value.length()>1000)throw bad("签字意见最多 1000 字");
  if(value.isBlank()&&("ALL".equals(settings(node).get("required"))||Set.of("RETURN","REJECT").contains(action)))throw bad("请填写签字意见；退回、拒绝必须说明原因");return value;
 }
 public static List<Map<String,Object>> visible(List<Map<String,Object>> history,Map<String,Object> node,String user){
  var p=settings(node);var selected=(List<?>)p.get("visibleNodes");
  return history.stream().map(h->{var result=new LinkedHashMap<>(h);Object nodeId="revision".equals(h.get("node_id"))?"napplication":h.get("node_id");
   boolean hide=Boolean.TRUE.equals(p.get("hideHistory"))||!selected.isEmpty()&&!selected.contains(nodeId)||Boolean.TRUE.equals(p.get("hidePeer"))&&node!=null&&Objects.equals(nodeId,node.get("id"))&&!user.equals(h.get("actor"));
   if(hide){result.put("comment","");result.put("commentHidden",true);}return (Map<String,Object>)result;
  }).toList();
 }
}
