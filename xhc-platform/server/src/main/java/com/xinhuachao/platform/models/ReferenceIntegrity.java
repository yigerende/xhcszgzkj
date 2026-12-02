package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Reference invariants are current model policy, independently of a record's form snapshot. */
@Service public class ReferenceIntegrity {
 final ModelService s;
 public ReferenceIntegrity(ModelService s){this.s=s;}
 public static boolean rule(Map<String,Object> c){return Set.of("REFERENCE_GUARD","REFERENCE_LIMIT").contains(c.get("type"));}
 public static List<Map<String,Object>> rules(Map<String,Object> schema){return ((List<?>)schema.getOrDefault("constraints",List.of())).stream().map(ModelSchema::cast).filter(ReferenceIntegrity::rule).toList();}
 public static void shape(Map<String,Object> schema,Map<String,Object> c){
  var ref=RecordSources.field(schema,c.get("reference"));if(!"reference".equals(ref.get("type"))||!"MODEL".equals(config(ref).get("source")))throw bad("前置校验请选择建模关联记录");
  if(!(schema.get("serialization") instanceof Map<?,?>))throw bad("跨单据校验须先设置同一并发保护组");
  if("REFERENCE_GUARD".equals(c.get("type"))){if(!(c.getOrDefault("approved",false) instanceof Boolean))throw bad("来源审批设置无效");if(c.containsKey("stateField")){ModelWorkspaceSchema.identifier(c.get("stateField"));var states=ModelWorkspaceSchema.list(c.get("states"),30);if(states.isEmpty()||states.stream().anyMatch(v->!(v instanceof String)))throw bad("请选择允许的来源状态");}if(!Boolean.TRUE.equals(c.get("approved"))&&!c.containsKey("stateField"))throw bad("至少要求来源审批通过或指定状态");}
  else{ModelWorkspaceSchema.identifier(c.get("source"));if(c.containsKey("rows"))ModelWorkspaceSchema.identifier(c.get("rows"));var local=rowSchema(schema,c.get("targetRows"));numeric(RecordSources.field(local,c.get("field")));if(!(c.getOrDefault("mappings",Map.of()) instanceof Map<?,?> m)||m.size()>5)throw bad("数量分组匹配最多 5 项");for(var e:cast(c.getOrDefault("mappings",Map.of())).entrySet()){ModelWorkspaceSchema.identifier(e.getKey());RecordSources.field(local,e.getValue());}if((c.containsKey("rows")||c.containsKey("targetRows"))&&cast(c.getOrDefault("mappings",Map.of())).isEmpty())throw bad("明细累计须指定物料等分组匹配字段");}
 }
 static Map<String,Object> rowSchema(Map<String,Object> schema,Object rows){if(rows==null)return schema;var f=RecordSources.field(schema,rows);if(!"subtable".equals(f.get("type")))throw bad("累计明细必须选择明细表");return config(f);}
 static void numeric(Map<String,Object> field){if(!Set.of("number","money").contains(field.get("type")))throw bad("累计数量须为数值字段");}
 public void publish(String model,Map<String,Object> schema){
  var previous=s.model(model,false);int version=ModelService.integer(previous,"published_version");
  if(version>0){var old=s.parse(s.release(model,version).get("schema_json"));var oldRules=rules(old);if(!rules(schema).containsAll(oldRules))throw bad("已启用的跨单据规则不能删除或修改；应先进行受审计的数据迁移");if(!oldRules.isEmpty()&&!equivalent(old.get("serialization"),schema.get("serialization")))throw bad("已启用的跨单据并发保护组不能变更");}
  for(var related:s.db.sql("SELECT m.id,r.schema::text AS schema_json FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.deleted_at IS NULL AND r.schema->'constraints' @> '[{\"type\":\"REFERENCE_LIMIT\"}]'::jsonb OR m.deleted_at IS NULL AND r.schema->'constraints' @> '[{\"type\":\"REFERENCE_GUARD\"}]'::jsonb").query().listOfRows()){
   var dependent=s.parse(related.get("schema_json"));for(var c:rules(dependent)){var f=RecordSources.field(dependent,c.get("reference"));if(!model.equals(config(f).get("target")))continue;if(!Objects.equals(cast(dependent.get("serialization")).get("group"),cast(schema.getOrDefault("serialization",Map.of())).get("group")))throw bad("已有下游规则使用此并发保护组，不能变更");if("REFERENCE_LIMIT".equals(c.get("type")))numeric(RecordSources.field(rowSchema(schema,c.get("rows")),c.get("source")));else if(c.containsKey("stateField"))RecordSources.field(schema,c.get("stateField"));}
  }
  for(var item:(List<?>)schema.getOrDefault("constraints",List.of())){
   var c=cast(item);
   if("PREDECESSOR".equals(c.get("type"))&&!model.equals(config(RecordSources.field(schema,c.get("reference"))).get("target")))throw bad("前置记录必须引用当前模型");
  }
  for(var c:rules(schema)){
   var ref=RecordSources.field(schema,c.get("reference"));String source=config(ref).get("target").toString();if(source.equals(model))throw bad("累计来源不能是自身模型");
   var m=s.model(source,false);int sourceVersion=ModelService.integer(m,"published_version");if(sourceVersion<1)throw bad("请先发布关联来源模型");var sourceSchema=s.parse(s.release(source,sourceVersion).get("schema_json"));
   if(!Objects.equals(cast(schema.get("serialization")).get("group"),cast(sourceSchema.getOrDefault("serialization",Map.of())).get("group")))throw bad("来源与当前模型必须使用相同并发保护组");
   if("REFERENCE_GUARD".equals(c.get("type"))&&c.containsKey("stateField")){var field=RecordSources.field(sourceSchema,c.get("stateField"));if(!"select".equals(field.get("type"))||!((List<?>)field.get("options")).containsAll((List<?>)c.get("states")))throw bad("来源允许状态不匹配");}
   if("REFERENCE_LIMIT".equals(c.get("type"))){var from=rowSchema(sourceSchema,c.get("rows"));numeric(RecordSources.field(from,c.get("source")));var to=rowSchema(schema,c.get("targetRows"));for(var e:cast(c.getOrDefault("mappings",Map.of())).entrySet()){var a=RecordSources.field(from,e.getKey());var b=RecordSources.field(to,e.getValue());if(!a.get("type").equals(b.get("type"))||"reference".equals(a.get("type"))&&!equivalent(config(a),config(b)))throw bad("累计匹配字段类型或来源不一致");}}
  }
 }
 public void verifyExisting(String model){
  s.db.sql("""
   SELECT xhc_check_predecessor(r.model_id,r.id,r.data,r.archived,c)
   FROM business_model m JOIN model_release v ON v.model_id=m.id AND v.version=m.published_version
   CROSS JOIN LATERAL jsonb_array_elements(v.schema->'constraints') c
   JOIN model_record r ON r.model_id=:m AND NOT r.archived WHERE m.id=:m AND c->>'type'='PREDECESSOR'
   """).param("m",model).query().listOfRows();
  // No sums or hidden values are returned. Database policy checks the complete set, independent of viewer scope.
  s.db.sql("SELECT xhc_reference_check(model_id,id,data) FROM model_record WHERE model_id=:m AND NOT archived").param("m",model).query().listOfRows();
  s.db.sql("SELECT xhc_reference_dependents(id,model_id) FROM model_record WHERE model_id=:m AND NOT archived").param("m",model).query().listOfRows();
 }
}
