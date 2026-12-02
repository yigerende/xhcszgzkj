package com.xinhuachao.platform.models;

import java.util.*;
import java.math.RoundingMode;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Bounded record commands: no SQL or JavaScript provided by administrators is executed. */
@Service public class DataTransferActionService {
 final ModelService s;final ModelAccessService access;final ModelValueService values;final ActionBundleService bundles;
 public DataTransferActionService(ModelService s,ModelAccessService access,ModelValueService values,ActionBundleService bundles){this.s=s;this.access=access;this.values=values;this.bundles=bundles;}
 Map<String,Object> target(Map<String,Object> d){if(!(d.get("targetModel") instanceof String id)||!(d.get("targetVersion") instanceof Number v)||v.intValue()<1||v.doubleValue()!=v.intValue())throw bad("请选择目标台账版本");s.model(id,false);return s.parse(s.release(id,v.intValue()).get("schema_json"));}
 public void validate(Map<String,Object> source,Map<String,Object> d){
  if(!"HOOK".equals(d.get("placement"))||!Set.of("INSERT","UPDATE","UPSERT","BATCH_INSERT").contains(d.get("operation")))throw bad("请选择流程转数据操作类型");var target=target(d);
  if(!(d.get("fields") instanceof Map<?,?> mappings)||mappings.isEmpty()||mappings.size()>256)throw bad("请配置 1–256 个字段映射");Map<String,Object> rowSchema=null;
  if("BATCH_INSERT".equals(d.get("operation"))){var row=RecordSources.field(source,d.get("rows"));if(!"subtable".equals(row.get("type")))throw bad("批量插入请选择明细表");rowSchema=config(row);}else if(d.containsKey("rows"))throw bad("只有批量插入使用明细表");
  for(var entry:mappings.entrySet()){
   var f=RecordSources.field(target,entry.getKey());if(f.containsKey("calculation")||"section".equals(f.get("type")))throw bad("目标字段不能是计算字段或分组");if(!(entry.getValue() instanceof Map<?,?> raw))throw bad("字段映射格式无效");var m=cast(raw);var keys=new HashSet<>(m.keySet());keys.remove("ifEmpty");if(keys.size()!=1||!Set.of("source","value","context","row","expression").containsAll(keys)||m.containsKey("ifEmpty")&&!(m.get("ifEmpty") instanceof Boolean))throw bad("映射须使用一个来源或表达式");
   if(m.containsKey("source"))RecordSources.field(source,m.get("source"));if(m.containsKey("row")){if(rowSchema==null)throw bad("明细取值仅用于批量插入");RecordSources.field(rowSchema,m.get("row"));}
   if(m.containsKey("context"))ActionBundleService.contextName(m.get("context"));if(m.containsKey("value")&&m.get("value")!=null&&!(m.get("value") instanceof String||m.get("value") instanceof Number||m.get("value") instanceof Boolean))throw bad("固定值类型无效");
   if(m.containsKey("expression")){if(!Set.of("number","money").contains(f.get("type")))throw bad("赋值表达式仅用于数字或金额字段");for(String key:DecimalFormula.parse(m.get("expression")).dependencies())if(!Set.of("number","money").contains(RecordSources.field(source,key).get("type")))throw bad("表达式只能引用主表数字字段");}
  }
  if(Set.of("UPDATE","UPSERT").contains(d.get("operation"))){if(!(d.get("matchFields") instanceof List<?> keys)||keys.isEmpty()||keys.size()>4||new HashSet<>(keys).size()!=keys.size())throw bad("更新与插入并更新须配置 1–4 个唯一匹配字段");for(Object key:keys){var f=RecordSources.field(target,key);if(!mappings.containsKey(key)||!Set.of("text","number","money","date","select","boolean","person","department","reference").contains(f.get("type")))throw bad("匹配字段须为已映射的单值字段");}}
  if(d.containsKey("resultField")){var f=RecordSources.field(source,d.get("resultField"));if(!Set.of("text","textarea").contains(f.get("type"))||f.containsKey("calculation")||RecordSources.outputs(source).contains(d.get("resultField")))throw bad("生成数据 ID 只能回写普通主表文本字段");if("BATCH_INSERT".equals(d.get("operation"))&&!"textarea".equals(f.get("type")))throw bad("批量生成 ID 请回写多行文本字段");}
  if(!Set.of("ACTOR","OWNER","FIELD").contains(d.getOrDefault("creator","ACTOR")))throw bad("数据创建人设置无效");if("FIELD".equals(d.get("creator"))&&!"person".equals(RecordSources.field(source,d.get("creatorField")).get("type")))throw bad("数据创建人请选择主表人员字段");
 }
 void visible(String model,String actor,String key,Map<String,Object> rights){bundles.visible(model,actor,key,rights,true);}
 public Map<String,Object> execute(Map<String,Object> d,Map<String,Object> source,String actor,Map<String,Object> rights,UUID execution,String action){
  String model=(String)source.get("model_id"),target=(String)d.get("targetModel"),operation=(String)d.get("operation");int version=((Number)d.get("targetVersion")).intValue();var schema=target(d);var sourceSchema=s.parse(s.release(model,integer(source,"schema_version")).get("schema_json"));validate(sourceSchema,d);
  s.require(actor,"records:read","records:write","model:"+target+":read");s.lockModel(target);s.policy.lockCommand("flow-transfer:"+target);
  var data=s.parse(source.get("data_json"));List<?> rows=List.of(Map.of());Map<String,Object> rowSchema=Map.of();
  if(operation.equals("BATCH_INSERT")){String key=(String)d.get("rows");visible(model,actor,key,rights);rows=data.get(key) instanceof List<?> list?list:List.of();rowSchema=config(RecordSources.field(sourceSchema,key));if(rows.size()>120)throw bad("一次批量转换最多 120 行");}
  var results=new ArrayList<String>();int inserted=0,updated=0;
  for(Object raw:rows){var row=cast(raw);var input=new LinkedHashMap<String,Object>();var files=new HashSet<String>();
   for(var e:cast(d.get("fields")).entrySet()){
    var m=cast(e.getValue());Object value=m.get("value");Map<String,Object> sourceField=null;
    if(m.get("source") instanceof String key){visible(model,actor,key,rights);value=data.get(key);sourceField=RecordSources.field(sourceSchema,key);}
    if(m.get("row") instanceof String key){value=row.get(key);sourceField=RecordSources.field(rowSchema,key);}
    if(m.get("context") instanceof String c){if(c.equals("RECORD"))visible(model,actor,(String)sourceSchema.get("titleField"),rights);value=bundles.context(c,source,actor);}
    if(m.containsKey("expression")){var parsed=DecimalFormula.parse(m.get("expression"));for(String key:parsed.dependencies())visible(model,actor,key,rights);value=parsed.node().value(key->DecimalFormula.number(data.get(key))).setScale(6,RoundingMode.HALF_UP);}
    if(sourceField!=null&&"attachment".equals(sourceField.get("type"))&&"attachment".equals(RecordSources.field(schema,e.getKey()).get("type"))&&value instanceof List<?> fs)for(Object file:fs)files.add(cast(file).get("id").toString());
    input.put(e.getKey(),value);
   }
   UUID id=null;
   if(Set.of("UPDATE","UPSERT").contains(operation)){
    var params=new HashMap<String,Object>();params.put("model",target);String where="model_id=:model AND NOT archived";int i=0;
    for(Object key:(List<?>)d.get("matchFields")){if("HIDDEN".equals(access.fields(target,actor).get(key)))throw bad("无权使用目标匹配字段");Object value=DataLinkService.scalar(input.get(key));if(value==null||value.toString().isBlank())throw bad("更新匹配值不能为空");String p="f"+i++;params.put(p,key);params.put(p+"v",value.toString());String type=(String)RecordSources.field(schema,key).get("type");where+=" AND "+(Set.of("number","money").contains(type)?"CAST(data->>:"+p+" AS numeric)=CAST(:"+p+"v AS numeric)":(Set.of("person","department","reference").contains(type)?"data->:"+p+"->>'id'":"data->>:"+p)+"=:"+p+"v");}
    var matches=s.db.sql("SELECT id FROM model_record WHERE "+where+" ORDER BY id LIMIT 2").params(params).query(UUID.class).list();if(matches.size()>1)throw bad("目标匹配不唯一，转换已停止");if(matches.isEmpty()&&operation.equals("UPDATE"))throw bad("未找到唯一的目标台账数据");if(!matches.isEmpty())id=matches.getFirst();
   }
   if(id==null){s.require(actor,"model:"+target+":create");String owner=actor;if("OWNER".equals(d.get("creator")))owner=(String)source.get("owner");else if("FIELD".equals(d.get("creator"))){String key=(String)d.get("creatorField");visible(model,actor,key,rights);if(!(data.get(key) instanceof Map<?,?> person)||!(person.get("id") instanceof String))throw bad("数据创建人字段为空");owner=(String)person.get("id");}if(!s.db.sql("SELECT EXISTS(SELECT 1 FROM app_user WHERE username=:u AND enabled)").param("u",owner).query(Boolean.class).single())throw bad("数据创建人不可用");id=UUID.randomUUID();
    try(var trace=s.trace.creation(id,actor,schema,action,true)){var normalized=values.normalizeTransferred(schema,access.merge(target,actor,input,Map.of()),Map.of(),actor,false,null,files);access.validateNormalized(target,actor,schema,normalized,Map.of());s.db.sql("INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key) VALUES (:id,:m,:v,:owner,(SELECT org_id FROM app_user WHERE username=:owner),CAST(:d AS jsonb),:key)").param("id",id).param("m",target).param("v",version).param("owner",owner).param("d",s.json.writeValueAsString(normalized)).param("key",UUID.nameUUIDFromBytes((execution+":"+results.size()).getBytes(java.nio.charset.StandardCharsets.UTF_8))).update();values.attach(id,schema,normalized);}inserted++;
   }else{
    var record=access.record(target,id,actor,true,true);if(integer(record,"schema_version")!=version||!Set.of("DRAFT","RETURNED","WITHDRAWN").contains(record.get("approval_status")))throw bad("目标版本不一致或处于审批锁定状态，不能更新");var previous=s.parse(record.get("data_json"));for(var e:cast(d.get("fields")).entrySet())if(Boolean.TRUE.equals(cast(e.getValue()).get("ifEmpty"))&&previous.get(e.getKey())!=null)input.remove(e.getKey());
    try(var trace=s.trace.open(id,null,actor,"record","流程转数据更新",null,"DATA_TRANSFER",schema,Map.of())){var normalized=values.normalizeTransferred(schema,access.merge(target,actor,input,previous),previous,actor,false,input.keySet(),files);access.validateNormalized(target,actor,schema,normalized,previous);s.db.sql("UPDATE model_record SET data=CAST(:d AS jsonb),version=version+1,updated_at=now() WHERE id=:id").param("id",id).param("d",s.json.writeValueAsString(normalized)).update();values.attach(id,schema,normalized);}updated++;
   }
   results.add(id.toString());s.audit.record(op("business","流程引擎","flow:data-transfer","流程数据转换到台账","model-record",id.toString()),"流程转数据",List.of(),Map.of("actionId",action,"sourceRecordId",source.get("id").toString(),"operation",operation,"valuesOmitted",true));
  }
  if(d.get("resultField") instanceof String field){s.require(actor,"records:write","model:"+model+":edit");if(!Set.of("EDIT","REQUIRED").contains(rights.getOrDefault(field,"HIDDEN")))throw bad("生成数据 ID 回写字段在当前节点不可编辑");var previous=s.parse(s.db.sql("SELECT data::text FROM model_record WHERE id=:id").param("id",source.get("id")).query(String.class).single());var patch=Map.<String,Object>of(field,String.join("\n",results));var normalized=values.normalize(sourceSchema,access.merge(model,actor,patch,previous),previous,actor,false,patch.keySet());access.validateNormalized(model,actor,sourceSchema,normalized,previous);for(var f:ModelSchema.fields(sourceSchema)){String key=(String)f.get("key");if(!f.containsKey("calculation")&&!ModelSchema.equivalent(previous.get(key),normalized.get(key))&&!Set.of("EDIT","REQUIRED").contains(rights.getOrDefault(key,"HIDDEN")))throw bad("ID 回写联动不能修改当前节点只读字段");}s.db.sql("UPDATE model_record SET data=CAST(:data AS jsonb),version=version+1,updated_at=now() WHERE id=:id").param("data",s.json.writeValueAsString(normalized)).param("id",source.get("id")).update();s.trace.snapshot((UUID)source.get("id"),"TRANSFER_ID_WRITEBACK",Map.of("field",field,"count",results.size()));}
  return Map.of("recordIds",results,"createdCount",inserted,"updatedCount",updated);
 }
}
