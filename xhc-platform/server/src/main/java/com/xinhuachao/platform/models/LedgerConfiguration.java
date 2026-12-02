package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Ledger presentation references a form release; it never mutates the source form or workflow. */
@Service public class LedgerConfiguration {
 private final ModelService s;
 public LedgerConfiguration(ModelService s){this.s=s;}
 public static final Set<String> FLOW_KEYS=Set.of("workflowId","createWorkflow");
 public static final Set<String> BASE_KEYS=Set.of("workflowId","createWorkflow","entryReference","entryMappings");
 public Map<String,Object> get(String model){
  var m=s.model(model,false);int source=ModelService.integer(m,"published_version");
  if(source<1)throw bad("请先在建模管理发布基础模型");
  var schema=s.parse(s.release(model,source).get("schema_json"));
  var rows=s.db.sql("SELECT version,model_version,configuration::text AS config FROM model_ledger_configuration WHERE model_id=:m").param("m",model).query().listOfRows();
  Map<String,Object> cfg=extract(schema);int version=0,savedSource=source;
  if(!rows.isEmpty()){var r=rows.getFirst();cfg=s.parse(r.get("config"));version=ModelService.integer(r,"version");savedSource=ModelService.integer(r,"model_version");}
  return Map.of("modelId",model,"name",m.get("name"),"modelVersion",source,"savedModelVersion",savedSource,"version",version,"configuration",cfg,"schema",schema);
 }
 public static Map<String,Object> extract(Map<String,Object> schema){
  var result=new LinkedHashMap<String,Object>();
  if(schema.containsKey("view"))result.put("view",schema.get("view"));
  if(schema.containsKey("workspace")){var w=new LinkedHashMap<>(cast(schema.get("workspace")));BASE_KEYS.forEach(w::remove);result.put("workspace",w);}
  return result;
 }
 public static Map<String,Object> merge(Map<String,Object> schema,Map<String,Object> cfg){
  if(!Set.of("view","workspace").containsAll(cfg.keySet()))throw bad("台账配置只能修改查询列表和应用视图，字段与流程请到对应管理页面设置");
  var result=new LinkedHashMap<>(schema);result.remove("view");result.remove("workspace");
  if(cfg.containsKey("view"))result.put("view",cfg.get("view"));
  var w=new LinkedHashMap<String,Object>();
  if(cfg.containsKey("workspace")){
   if(!(cfg.get("workspace") instanceof Map<?,?>))throw bad("台账视图格式无效");
   w.putAll(cast(cfg.get("workspace")));if(BASE_KEYS.stream().anyMatch(w::containsKey))throw bad("流程绑定在流程管理维护，来源带值在建模数据规则维护");
  }
  var original=ModelWorkspaceSchema.config(schema);for(String key:BASE_KEYS)if(original.containsKey(key))w.put(key,original.get(key));
  if(!w.isEmpty())result.put("workspace",w);
  ModelSchema.validate(result);return result;
 }
 public Map<String,Object> apply(String model,int version,Map<String,Object> schema){
  var rows=s.db.sql("SELECT configuration::text AS config FROM model_ledger_configuration WHERE model_id=:m AND model_version<=:v").param("m",model).param("v",version).query(String.class).list();
  return rows.isEmpty()?schema:merge(schema,s.parse(rows.getFirst()));
 }
 public void validatePublish(String model,Map<String,Object> schema){
  var rows=s.db.sql("SELECT configuration::text AS config FROM model_ledger_configuration WHERE model_id=:m").param("m",model).query(String.class).list();
  if(!rows.isEmpty())validateReferences(model,merge(schema,s.parse(rows.getFirst())));
 }
 public void validateReferences(String model,Map<String,Object> schema){
  var w=ModelWorkspaceSchema.config(schema);var sources=new HashMap<String,Map<String,Object>>();sources.put("SELF",schema);
  for(Object raw:(List<?>)w.getOrDefault("relations",List.of())){
   var r=cast(raw);String target=r.get("model").toString();var m=s.model(target,false);int version=ModelService.integer(m,"published_version");if(version<1)throw bad("关联子台账须引用已发布模型");
   var child=target.equals(model)?schema:s.parse(s.release(target,version).get("schema_json"));var field=RecordSources.field(child,r.get("field"));
   if(!"reference".equals(field.get("type"))||!"MODEL".equals(config(field).get("source"))||!model.equals(config(field).get("target")))throw bad("子台账关联字段必须指向当前模型");
   for(Object column:(List<?>)r.getOrDefault("columns",List.of()))RecordSources.field(child,column);sources.put(r.get("id").toString(),child);
  }
  for(Object raw:(List<?>)w.getOrDefault("metrics",List.of())){
   var metric=cast(raw);var source=sources.get(metric.get("source"));if(source==null)throw bad("统计来源无效");
   if(!"COUNT".equals(metric.get("op"))&&!Set.of("number","money").contains(RecordSources.field(source,metric.get("field")).get("type")))throw bad("汇总和平均值必须选择数值字段");
   for(String key:cast(metric.getOrDefault("filters",Map.of())).keySet())RecordSources.field(source,key);
  }
 }
 public Map<String,Object> current(String model,Map<String,Object> schema){return apply(model,ModelService.integer(s.model(model,false),"published_version"),schema);}
}
