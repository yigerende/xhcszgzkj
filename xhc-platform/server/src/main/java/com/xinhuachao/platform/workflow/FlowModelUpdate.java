package com.xinhuachao.platform.workflow;

import java.util.*;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;

/** Builds a new draft binding. Published definitions and business records are never rewritten. */
final class FlowModelUpdate {
 private FlowModelUpdate() {}
 static Map<String,Object> candidate(Map<String,Object> definition,Map<String,Object> target,int version){
  var out=new LinkedHashMap<>(definition);out.put("modelVersion",version);
  out.put("nodes",nodes(definition).stream().map(n->node(n,target)).toList());
  for(String key:List.of("application","archive"))if(definition.get(key) instanceof Map<?,?>)out.put(key,node(map(definition.get(key)),target));
  return out;
 }
 private static Map<String,Object> node(Map<String,Object> node,Map<String,Object> target){
  var out=new LinkedHashMap<>(node);var previous=map(node.get("fields"));var rights=new LinkedHashMap<String,Object>();
  for(var field:ModelSchema.fields(target)){String key=(String)field.get("key");rights.put(key,previous.getOrDefault(key,"napplication".equals(node.get("id"))?"EDIT":"HIDDEN"));}
  out.put("fields",rights);return out;
 }
 static boolean sameDataContract(Map<String,Object> before,Map<String,Object> after){return contract(before).equals(contract(after));}
 private static Map<String,Object> contract(Map<String,Object> schema){
  var out=new LinkedHashMap<>(schema);out.keySet().removeAll(Set.of("presentation","columns","view","workspace"));
  var normalized=new TreeMap<String,Object>();
  for(var f:ModelSchema.fields(schema)){var field=new LinkedHashMap<>(f);field.keySet().removeAll(Set.of("label","width","mobileWidth","group","help","tone"));
   if(field.get("config") instanceof Map<?,?> raw&&raw.get("fields") instanceof List<?> children){var c=new LinkedHashMap<>(map(raw));c.put("fields",contract(Map.of("fields",children)).get("fields"));field.put("config",c);}
   normalized.put((String)f.get("key"),field);
  }out.put("fields",normalized);return out;
 }
 static List<Map<String,Object>> changes(Map<String,Object> old,Map<String,Object> target){
  var out=new ArrayList<Map<String,Object>>();var before=fields(old,"");var after=fields(target,"");
  var paths=new LinkedHashSet<>(before.keySet());paths.addAll(after.keySet());
  for(String path:paths){var a=before.get(path);var b=after.get(path);
   if(a==null||b==null){out.add(change(a==null?"ADD":"REMOVE",path,String.valueOf((a==null?b:a).get("label")),a==null?"新增字段":"移除字段"));continue;}
   var keys=new TreeSet<>(a.keySet());keys.addAll(b.keySet());var changed=new ArrayList<String>();
   for(String key:keys)if(!Objects.equals(a.get(key),b.get(key)))changed.add(fieldLabel(key));
   if(!changed.isEmpty())out.add(change("CHANGE",path,String.valueOf(b.get("label")),String.join("、",changed)+"变化"));
  }
  var a=presentation(old);var b=presentation(target);var pkeys=new TreeSet<>(a.keySet());pkeys.addAll(b.keySet());
  for(String key:pkeys)if(!Objects.equals(a.get(key),b.get(key))){String label=switch(key){case "horizontalPadding"->"PC 左右留白";case "mobileHorizontalPadding"->"手机左右留白";case "columns"->"表单列数";case "styleTemplate"->"表单样式模板";case "mobileLayout"->"手机独立布局";case "removedFields"->"已移出表单的字段";case "dividers"->"分隔标题";case "fields"->"字段展示与排列";case "rules"->"建模条件联动";case "dataLinks"->"建模数据联动";case "events"->"表单事件与脚本";case "density"->"表单密度";default->"表单设置 · "+key;};
   String summary=Set.of("horizontalPadding","mobileHorizontalPadding","columns","styleTemplate","density").contains(key)?display(a.get(key))+" → "+display(b.get(key)):"配置已调整";
   out.add(change("LAYOUT","presentation."+key,label,summary));
  }
  var keys=new TreeSet<>(old.keySet());keys.addAll(target.keySet());keys.removeAll(Set.of("fields","presentation","view","workspace"));
  for(String key:keys)if(!Objects.equals(old.get(key),target.get(key)))out.add(change("SCHEMA",key,key.equals("columns")?"基础表单列数":"模型配置 · "+key,key.equals("columns")?display(old.get(key))+" → "+display(target.get(key)):"配置已调整"));
  if(!ModelSchema.fields(old).stream().map(f->f.get("key")).toList().equals(ModelSchema.fields(target).stream().map(f->f.get("key")).toList()))out.add(change("LAYOUT","fieldOrder","字段顺序","字段顺序或数量已调整"));
  return out;
 }
 private static String display(Object value){return value==null?"默认":String.valueOf(value);}
 private static String fieldLabel(String key){return switch(key){case "type"->"类型";case "label"->"名称";case "required"->"必填要求";case "options"->"选项";case "width","mobileWidth"->"宽度";case "readOnly","hidden"->"可见/编辑限制";case "config"->"字段来源或明细配置";case "calculation"->"计算规则";default->key;};}
 private static Map<String,Object> change(String kind,String key,String label,String summary){return Map.of("kind",kind,"key",key,"label",label,"summary",summary);}
 private static Map<String,Map<String,Object>> fields(Map<String,Object> schema,String prefix){
  var result=new LinkedHashMap<String,Map<String,Object>>();
  for(var field:ModelSchema.fields(schema)){String path=prefix+field.get("key");var item=new LinkedHashMap<>(field);
   if(field.get("config") instanceof Map<?,?> raw&&raw.get("fields") instanceof List<?> children){var config=new LinkedHashMap<>(map(raw));config.remove("fields");item.put("config",config);result.put(path,item);result.putAll(fields(Map.of("fields",children),path+"."));}else result.put(path,item);
  }return result;
 }
 private static Map<String,Object> presentation(Map<String,Object> schema){return schema.get("presentation") instanceof Map<?,?> raw?map(raw):Map.of();}
}
