package com.xinhuachao.platform.workflow;
import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Visual coordinates only. Never used when compiling or executing workflow routing. */
final class FlowLayout {
 private FlowLayout(){}
 static void validate(Map<String,Object> definition){
  if(!definition.containsKey("layout"))return;
  if(!(definition.get("layout") instanceof Map<?,?> layout)||!layout.keySet().containsAll(Set.of("nodes","edges"))||!Set.of("nodes","edges","anchors").containsAll(layout.keySet()))throw bad("画布布局无效");
  for(String kind:List.of("nodes","edges")){
   if(!(layout.get(kind) instanceof Map<?,?> points)||points.size()>240)throw bad("画布布局数量超限");
   for(var entry:points.entrySet()){
    if(!(entry.getKey() instanceof String id)||!id.matches("[a-z][a-z0-9_]{0,139}")||!(entry.getValue() instanceof Map<?,?> point)||!point.keySet().equals(Set.of("x","y")))throw bad("画布坐标格式无效");
    for(Object value:point.values())if(!(value instanceof Number n)||!Double.isFinite(n.doubleValue())||n.doubleValue()<0||n.doubleValue()>16000)throw bad("画布坐标超出范围");
   }
  }
  if(layout.containsKey("anchors")){
   if(!(layout.get("anchors") instanceof Map<?,?> anchors)||anchors.size()>240)throw bad("连接端点数量超限");
   for(var entry:anchors.entrySet()){
    if(!(entry.getKey() instanceof String id)||!id.matches("[a-z][a-z0-9_]{0,139}")||!(entry.getValue() instanceof Map<?,?> ends)||!Set.of("from","to").containsAll(ends.keySet()))throw bad("连接端点配置无效");
    for(Object raw:ends.values()){
     if(!(raw instanceof Map<?,?> anchor)||!anchor.keySet().equals(Set.of("side","offset"))||!Set.of("top","right","bottom","left").contains(anchor.get("side"))||!(anchor.get("offset") instanceof Number n)||!Double.isFinite(n.doubleValue())||n.doubleValue()<0||n.doubleValue()>1)throw bad("连接端点请选择节点边缘的有效位置");
    }
   }
  }
 }
}
