package com.xinhuachao.platform.models;

import java.util.*;
import com.xinhuachao.platform.identity.PortalPages;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Shared enterprise list appearance. Only data bindings and closed style tokens are accepted. */
public final class WorkspacePresentation {
 private WorkspacePresentation(){}
 public static final Set<String> TONES=Set.of("blue","teal","violet","amber","red","gray");
 public static void validate(Map<String,Object> schema,Map<String,Object> workspace){
  if(!workspace.containsKey("appearance"))return;
  var a=RecordSources.object(workspace.get("appearance"));
  if(!Set.of("icon","accent","density","secondaryFields","columnStyles","showCounts","showViewTabs","metricRows","mobileMetricRows","metricsVisible").containsAll(a.keySet()))throw bad("台账外观配置无效");
  if(a.containsKey("icon")&&!PortalPages.ICONS.contains(a.get("icon")))throw bad("请选择内置台账图标");
  if(!TONES.contains(a.getOrDefault("accent","blue"))||!Set.of("comfortable","compact").contains(a.getOrDefault("density","comfortable"))||!(a.getOrDefault("showCounts",true) instanceof Boolean))throw bad("台账样式选项无效");
  for(Object key:ModelWorkspaceSchema.list(a.getOrDefault("secondaryFields",List.of()),3))RecordSources.field(schema,key);
  for(String key:List.of("metricRows","mobileMetricRows"))if(a.containsKey(key)&&(!(a.get(key) instanceof Number n)||n.intValue()<1||n.intValue()>12||n.doubleValue()!=n.intValue()))throw bad("统计卡片显示行数须为 1–12 的整数");
  if(!(a.getOrDefault("metricsVisible",true) instanceof Boolean))throw bad("统计卡片显示开关无效");
  if(!(a.getOrDefault("showViewTabs",true) instanceof Boolean))throw bad("视图页签显示开关无效");
  var seen=new HashSet<String>();
  for(Object raw:ModelWorkspaceSchema.list(a.getOrDefault("columnStyles",List.of()),16)){
   var c=RecordSources.object(raw);var f=RecordSources.field(schema,c.get("field"));
   if(!Set.of("field","width","tones").containsAll(c.keySet())||!seen.add((String)c.get("field")))throw bad("台账列样式无效或重复");
   if(c.containsKey("width")&&(!(c.get("width") instanceof Number n)||n.intValue()<80||n.intValue()>600||n.doubleValue()!=n.intValue()))throw bad("台账列宽须为 80–600 像素");
   if(c.containsKey("tones")){
    var tones=RecordSources.object(c.get("tones"));
    if(!"select".equals(f.get("type"))||tones.size()>50)throw bad("状态颜色只能配置下拉字段");
    for(var entry:tones.entrySet())if(!((List<?>)f.get("options")).contains(entry.getKey())||!TONES.contains(entry.getValue()))throw bad("状态颜色选项无效");
   }
  }
 }
}
