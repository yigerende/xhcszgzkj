package com.xinhuachao.platform.models;

import java.util.*;
import java.math.BigDecimal;
import java.time.YearMonth;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;

@Service public class RecordSourceService {
 final ModelService s;final ModelAccessService access;final CrmRecordSources crm;
 public RecordSourceService(ModelService s,ModelAccessService access,CrmRecordSources crm){this.s=s;this.access=access;this.crm=crm;}
 public void lock(Map<String,Object> schema,Map<String,Object> input,Map<String,Object> previous){if(schema.get("serialization") instanceof Map<?,?>){var c=cast(schema.get("serialization"));s.policy.lockCommand("record-domain:"+c.get("group"));var keys=new TreeSet<String>();for(var data:List.of(previous,input)){Object key=DataLinkService.scalar(data.get(c.get("field")));if(key!=null)keys.add("record-scope:"+c.get("group")+":"+key);}keys.forEach(s.policy::lockCommand);}}
 static Object transform(Object raw,String name){Object value=raw instanceof List<?>?raw:DataLinkService.scalar(raw);if(value==null||"NONE".equals(name))return value;try{if(Set.of("PERIOD_START","PERIOD_END").contains(name)){String period=value.toString();YearMonth start;int months;if(period.matches("[0-9]{4}-Q[1-4]")){start=YearMonth.of(Integer.parseInt(period.substring(0,4)),(period.charAt(6)-'1')*3+1);months=3;}else{start=YearMonth.parse(period);months=1;}return "PERIOD_START".equals(name)?start.atDay(1).toString():start.plusMonths(months-1).atEndOfMonth().toString();}var month=YearMonth.parse(value.toString());return switch(name){case "MONTH_START"->month.atDay(1).toString();case "MONTH_END"->month.atEndOfMonth().toString();case "YEAR_START"->month.getYear()+"-01";case "PREVIOUS_PERIOD"->month.minusMonths(1).toString();case "YEAR"->String.valueOf(month.getYear());default->throw bad("不支持的期间转换");};}catch(java.time.DateTimeException e){throw bad("取数期间请填写 YYYY-MM；期间起止支持 YYYY-Q1 至 YYYY-Q4");}}
 public Map<String,Object> apply(Map<String,Object> schema,Map<String,Object> input,Map<String,Object> previous,String actor,boolean draft){
  lock(schema,input,previous);var out=new LinkedHashMap<>(input);
  for(Object raw:(List<?>)schema.getOrDefault("recordSources",List.of())){var q=cast(raw);if(q.get("when") instanceof Map<?,?> w&&!equivalent(out.get(w.get("field")),w.get("value"))){for(Object item:(List<?>)q.getOrDefault("mappings",List.of())){String key=(String)cast(item).get("target");out.put(key,previous.get(key));}continue;}var conditions=(List<?>)q.get("conditions");boolean incomplete=conditions.stream().map(ModelSchema::cast).anyMatch(c->c.containsKey("source")&&!"$record".equals(c.get("source"))&&(DataLinkService.scalar(out.get(c.get("source")))==null||"".equals(DataLinkService.scalar(out.get(c.get("source"))))));
   if(incomplete){if(!draft)throw bad(q.get("name")+"：请先填写取数条件");for(Object item:(List<?>)q.getOrDefault("mappings",List.of()))out.put((String)cast(item).get("target"),null);continue;}
   var localRights=new HashMap<String,String>();Object rid=s.trace.context().get("recordId");if(rid!=null){var mids=s.db.sql("SELECT model_id FROM model_record WHERE id=:r").param("r",UUID.fromString(rid.toString())).query(String.class).list();if(!mids.isEmpty())localRights.putAll(access.fields(mids.getFirst(),actor));}var node=cast(s.trace.context().getOrDefault("modes",Map.of()));for(Object item:conditions){var c=cast(item);if(c.get("source") instanceof String field&&!"$record".equals(field)&&("HIDDEN".equals(localRights.get(field))||"HIDDEN".equals(node.get(field))))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"取数条件包含不可见字段");}var before=new LinkedHashMap<>(out);var records=query(q,out,actor);String mode=(String)q.get("mode");String message=Objects.toString(q.get("message"),q.get("name")+"：来源数据不满足配置要求");
   if("ASSERT_EMPTY".equals(mode)){if(!records.isEmpty())throw bad(message);continue;}
   if(records.isEmpty()&&"ERROR".equals(q.getOrDefault("empty","ERROR")))throw bad(message);
   if("ONE".equals(mode)&&records.size()>1)throw bad(q.get("name")+"：存在重复有效来源，请先核对");
   for(Object item:(List<?>)q.get("mappings")){var m=cast(item);String target=(String)m.get("target"),op=(String)m.get("op");Object value=m.get("default");
    if("COUNT".equals(op))value=records.size();
    else if("SUM".equals(op)){BigDecimal sum=BigDecimal.ZERO;for(var r:records){Object n=cast(r.get("data")).get(m.get("field"));if(n==null)throw bad(q.get("name")+"：历史记录缺少汇总字段，请核对版本");sum=sum.add(new BigDecimal(n.toString()));}value=sum;}
    else if(!records.isEmpty()){var r=records.getFirst();if("REFERENCE".equals(op))value=Map.of("id",r.get("id").toString(),"label",r.get("label"));else{value=cast(r.get("data")).get(m.get("field"));if(!cast(r.get("data")).containsKey(m.get("field")))throw bad(q.get("name")+"：历史记录缺少来源字段，请核对版本");}}
    out.put(target,value);
   }
   s.trace.step("RECORD_SOURCE",before,out,Map.of("sourceType",q.getOrDefault("sourceType","MODEL"),"sourceId",q.get("id"),"modelId",q.get("modelId"),"sourceCount",records.size()));
  }return out;
 }
 public List<Map<String,Object>> query(Map<String,Object> q,Map<String,Object> input,String actor){
  if("CRM".equals(q.get("sourceType")))return crm.query(q,input,actor);
  String model=(String)q.get("modelId");s.model(model,false);s.require(actor,"records:read","model:"+model+":read");var source=s.parse(s.release(model,((Number)q.get("version")).intValue()).get("schema_json"));var rights=access.fields(model,actor);var scope=access.scope(model,actor,"read");if(Boolean.TRUE.equals(q.get("requireAll"))&&!"true".equals(scope.sql()))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"本取数需要完整来源数据范围，不能按局部数据核算");
  var needed=new HashSet<String>();var params=new HashMap<>(scope.params());params.put("sourceModel",model);params.put("sourceVersion",q.get("version"));String where="r.model_id=:sourceModel AND NOT r.archived AND "+scope.sql();int i=0;
  for(Object raw:(List<?>)q.get("conditions")){var c=cast(raw);String f=(String)c.get("field");needed.add(f);var field=Set.of("$approval","$id").contains(f)?Map.<String,Object>of("type","text"):RecordSources.field(source,f);String key="src"+i++;params.put(key,f);Object value=transform(c.containsKey("source")?("$record".equals(c.get("source"))?s.trace.context().get("recordId"):input.get(c.get("source"))):c.get("value"),Objects.toString(c.get("transform"),"NONE"));if(value==null)throw bad("取数条件不能为空");params.put(key+"V",value instanceof List<?> items?items.stream().map(Object::toString).toList():value.toString());String expression="$id".equals(f)?"r.id::text":"$approval".equals(f)?"r.approval_status":Set.of("person","department","reference").contains(field.get("type"))?"r.data->:"+key+"->>'id'":"r.data->>:"+key;String operator=switch((String)c.get("op")){case "EQ"->"=";case "NE"->"<>";case "LT"->"<";case "LE"->"<=";case "GT"->">";case "GE"->">=";case "IN"->" IN ";default->throw bad("取数条件无效");};String comparison="IN".equals(c.get("op"))?expression+" IN (:"+key+"V)":expression+operator+":"+key+"V";if(!"IN".equals(c.get("op"))&&Set.of("number","money").contains(field.get("type")))comparison="CAST("+expression+" AS numeric)"+operator+"CAST(:"+key+"V AS numeric)";where+=" AND ("+comparison+(Boolean.TRUE.equals(c.get("allowEmpty"))?" OR "+expression+" IS NULL OR "+expression+"=''":"")+")";}
  String order="r.id";if(q.get("orderBy") instanceof String f){RecordSources.field(source,f);needed.add(f);params.put("sourceOrder",f);order="r.data->>:sourceOrder DESC,r.id";}
  for(Object raw:(List<?>)q.getOrDefault("mappings",List.of())){var m=cast(raw);if(m.get("field") instanceof String f){RecordSources.field(source,f);needed.add(f);}if("REFERENCE".equals(m.get("op")))needed.add((String)source.get("titleField"));}
  if(needed.stream().anyMatch(f->"HIDDEN".equals(rights.get(f))))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"取数来源包含不可见字段");
  var rows=s.db.sql("SELECT r.id,r.schema_version,r.data::text AS source_data FROM model_record r WHERE "+where+" ORDER BY "+order+" LIMIT 1001").params(params).query().listOfRows();if(rows.size()>1000)throw bad("取数超过 1000 条，请缩小期间或范围");
  var result=new ArrayList<Map<String,Object>>();for(var r:rows){if(integer(r,"schema_version")>((Number)q.get("version")).intValue())throw bad("来源表单已升级，请核对并发布最新取数配置，不能遗漏新版本记录");var data=s.parse(r.get("source_data"));var safe=new LinkedHashMap<String,Object>();for(String f:needed)if(data.containsKey(f))safe.put(f,data.get(f));result.add(Map.of("id",r.get("id"),"data",safe,"label",Objects.toString(data.get(source.get("titleField")),"未命名记录")));}return result;
 }
}
