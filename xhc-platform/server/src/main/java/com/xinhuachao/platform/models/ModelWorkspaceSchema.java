package com.xinhuachao.platform.models;
import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Versioned, data-only list/detail/board/schedule configuration. */
public final class ModelWorkspaceSchema {
 private ModelWorkspaceSchema(){}
 public static String identifier(Object value){if(!(value instanceof String t)||!t.matches("[a-z][a-z0-9_]{0,39}"))throw bad("配置标识应为小写英文和下划线");return t;}
 public static String text(Object value,int max){if(!(value instanceof String t)||t.isBlank()||t.length()>max)throw bad("配置文字长度无效");return t;}
 public static List<?> list(Object raw,int max){if(!(raw instanceof List<?> l)||l.size()>max)throw bad("配置项数量超出限制");return l;}
 public static void validate(Map<String,Object> schema){
  if(!schema.containsKey("workspace"))return;if(!(schema.get("workspace") instanceof Map<?,?>))throw bad("应用视图配置无效");var w=cast(schema.get("workspace"));
  if(!Set.of("subtitle","eyebrow","statusField","priorityField","ownerField","planStart","planEnd","actualStart","actualEnd","summaryFields","detailFields","views","relations","metrics","createLabel","workflowId","sourceNotice","appearance","entryReference","entryMappings","navigationMode","createWorkflow").containsAll(w.keySet()))throw bad("应用视图包含未支持的配置");
  WorkspacePresentation.validate(schema,w);if(w.containsKey("entryReference")){var entry=RecordSources.field(schema,w.get("entryReference"));if(!"reference".equals(entry.get("type")))throw bad("关联入口请选择关联记录字段");}
  if(w.containsKey("entryMappings")){if(!w.containsKey("entryReference")||!(w.get("entryMappings") instanceof Map<?,?> m)||m.size()>30)throw bad("来源带值需要关联入口和最多 30 项映射");for(var e:cast(w.get("entryMappings")).entrySet()){RecordSources.field(schema,e.getKey());ModelWorkspaceSchema.identifier(e.getValue());}}
  var fs=new HashMap<String,Map<String,Object>>();fields(schema).forEach(f->fs.put((String)f.get("key"),f));
  for(String k:List.of("subtitle","eyebrow","createLabel","sourceNotice"))if(w.containsKey(k)&&!"".equals(w.get(k)))text(w.get(k),k.equals("sourceNotice")?500:200);
  for(String k:List.of("statusField","priorityField","ownerField","planStart","planEnd","actualStart","actualEnd"))if(w.containsKey(k)&&!"".equals(w.get(k))&&!fs.containsKey(w.get(k)))throw bad("应用视图字段不存在："+k);
  for(String k:List.of("planStart","planEnd","actualStart","actualEnd"))if(w.get(k) instanceof String key&&!key.isBlank()&&!"date".equals(fs.get(key).get("type")))throw bad("排期必须绑定日期字段");
  for(String k:List.of("summaryFields","detailFields"))if(w.containsKey(k))for(Object f:list(w.get(k),16))if(!fs.containsKey(f))throw bad("展示字段不存在");
  if(w.containsKey("workflowId")&&!"".equals(w.get("workflowId")))identifier(w.get("workflowId"));
  if(w.containsKey("createWorkflow")&&!"".equals(w.get("createWorkflow")))identifier(w.get("createWorkflow"));
  var ids=new HashSet<String>();
  for(Object raw:list(w.getOrDefault("views",List.of()),12)){
   var v=cast(raw);if(!Set.of("id","name","type","columns","filters","userField","groupField","accessMode","enabled","content").containsAll(v.keySet())||!ids.add(identifier(v.get("id")))||!Set.of("LIST","BOARD","SCHEDULE","ANALYSIS","PAGE").contains(Objects.toString(v.get("type"),"")))throw bad("视图配置或标识无效");text(v.get("name"),80);ModelViewPages.validateContent(v);
   if(!Set.of("INHERIT","RESTRICTED").contains(v.getOrDefault("accessMode","INHERIT"))||!(v.getOrDefault("enabled",true) instanceof Boolean))throw bad("视图访问配置无效");
   for(Object f:list(v.getOrDefault("columns",List.of()),16))if(!fs.containsKey(f))throw bad("视图列不存在");
   filters(v.getOrDefault("filters",Map.of()),fs);
   for(String k:List.of("userField","groupField"))if(v.containsKey(k)&&!"".equals(v.get(k))&&!fs.containsKey(v.get(k)))throw bad("视图分组/人员字段不存在");
   if(v.get("userField") instanceof String f&&!f.isBlank()&&!"person".equals(fs.get(f).get("type")))throw bad("我的记录必须绑定人员字段");
   if("BOARD".equals(v.get("type"))&&(!(v.get("groupField") instanceof String f)||!fs.containsKey(f)||!"select".equals(fs.get(f).get("type"))))throw bad("看板必须绑定下拉状态字段");
  }
  var relationIds=new HashSet<String>();
  for(Object raw:list(w.getOrDefault("relations",List.of()),12)){
   var r=cast(raw);if(!Set.of("id","title","model","field","columns","create","order").containsAll(r.keySet())||!relationIds.add(identifier(r.get("id"))))throw bad("关联子表配置无效");text(r.get("title"),80);identifier(r.get("model"));identifier(r.get("field"));for(Object f:list(r.getOrDefault("columns",List.of()),15))identifier(f);if(!(r.getOrDefault("create",false) instanceof Boolean))throw bad("关联新增开关无效");
  }
  var metricIds=new HashSet<String>();
  for(Object raw:list(w.getOrDefault("metrics",List.of()),12)){
   var m=cast(raw);if(!Set.of("id","label","source","op","field","filters","unit","pendingSource","icon","description","tone").containsAll(m.keySet())||!metricIds.add(identifier(m.get("id")))||!Set.of("COUNT","SUM","AVG").contains(Objects.toString(m.get("op"),"")))throw bad("指标配置无效");text(m.get("label"),80);if(m.containsKey("icon")&&!com.xinhuachao.platform.identity.PortalPages.ICONS.contains(m.get("icon")))throw bad("指标图标无效");if(m.containsKey("description"))text(m.get("description"),160);if(m.containsKey("tone")&&!WorkspacePresentation.TONES.contains(m.get("tone")))throw bad("指标颜色无效");if(!"SELF".equals(m.get("source"))&&!relationIds.contains(m.get("source")))throw bad("指标请选择当前模型或关联子表");if(!"COUNT".equals(m.get("op")))identifier(m.get("field"));if(m.containsKey("unit"))text(m.get("unit"),20);if(m.containsKey("pendingSource"))text(m.get("pendingSource"),100);if(!(m.getOrDefault("filters",Map.of()) instanceof Map<?,?> f)||f.size()>8)throw bad("指标筛选配置无效");
  }
 }
 public static void filters(Object raw,Map<String,Map<String,Object>> fields){if(!(raw instanceof Map<?,?> m)||m.size()>8)throw bad("固定筛选配置无效");for(var e:m.entrySet())if(!fields.containsKey(e.getKey())||!(e.getValue() instanceof String||e.getValue() instanceof Number||e.getValue() instanceof Boolean))throw bad("固定筛选字段无效");}
 public static Map<String,Object> config(Map<String,Object> schema){return schema.get("workspace") instanceof Map<?,?>?cast(schema.get("workspace")):Map.of();}
}
