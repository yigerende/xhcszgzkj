package com.xinhuachao.platform.models;

import java.util.*;
import java.math.BigDecimal;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Typed, parameterized list filters. The caller must authorize each field before calling. */
public final class ModelFilters {
 private ModelFilters(){}
 public static String clause(Map<String,Object> field,Object raw,String key,Map<String,Object> params){
  String type=Objects.toString(field.get("type")),op="eq";Object value=raw;
  if(raw instanceof Map<?,?> m){if(!Set.of("op","value").containsAll(m.keySet())||!(m.get("op") instanceof String))throw bad("筛选格式无效");op=(String)m.get("op");value=m.get("value");}
  if(!Set.of("eq","contains","empty","notEmpty","in","between","gte","lte").contains(op))throw bad("筛选方式无效");
  params.put(key,field.get("key"));String json="r.data->:"+key,scalar="r.data->>:"+key;
  boolean reference=Set.of("person","department","reference","browser").contains(type),multiple=Set.of("browser","multiselect").contains(type);
  if(reference)scalar=json+"->>'id'";
  String empty="("+json+" IS NULL OR "+json+" IN ('null'::jsonb,'\"\"'::jsonb,'[]'::jsonb))";
  if(op.equals("empty"))return empty;if(op.equals("notEmpty"))return "NOT "+empty;
  if(value instanceof String text&&text.isBlank())return "true";
  if(op.equals("between")||op.equals("gte")||op.equals("lte")){
   if(!Set.of("number","money","date","datetime","month","time").contains(type))throw bad("该字段不支持范围筛选");
   var bounds=op.equals("between")?value instanceof List<?> list&&list.size()==2?list:null:Collections.singletonList(value);
   if(bounds==null)throw bad("范围筛选需要起止值");
   boolean numeric=Set.of("number","money").contains(type);String expression=numeric?"(CASE WHEN jsonb_typeof("+json+")='number' THEN (r.data->>:"+key+")::numeric END)":scalar;
   var clauses=new ArrayList<String>();for(int i=0;i<bounds.size();i++){String text=text(bounds.get(i));if(text.isBlank())continue;Object parsed=text;
    if(numeric){try{parsed=new BigDecimal(text);}catch(Exception e){throw bad("范围筛选请输入数字");}}
    else {try{switch(type){case "date"->java.time.LocalDate.parse(text);case "datetime"->java.time.LocalDateTime.parse(text);case "month"->java.time.YearMonth.parse(text);case "time"->java.time.LocalTime.parse(text);default->throw new IllegalArgumentException();}}catch(Exception e){throw bad("范围筛选的日期或时间无效");}}
    String param=key+"Bound"+i;params.put(param,parsed);clauses.add(expression+((op.equals("lte")||op.equals("between")&&i==1)?"<=":" >=")+":"+param);
   }return clauses.isEmpty()?"true":"("+String.join(" AND ",clauses)+")";
  }
  if(op.equals("contains")){if(!Set.of("text","textarea","select","email","phone").contains(type))throw bad("该字段不支持包含筛选");params.put(key+"Value",text(value));return "strpos(lower(coalesce("+scalar+",'')),lower(:"+key+"Value))>0";}
  var values=op.equals("in")?value instanceof List<?> list?list:null:Collections.singletonList(value);
  if(values==null||values.size()>50||values.isEmpty())throw bad("请选择 1 至 50 个筛选值");
  var normalized=values.stream().map(ModelFilters::text).toList();params.put(key+"Values",normalized);
  if(multiple)return "EXISTS(SELECT 1 FROM jsonb_array_elements(CASE WHEN jsonb_typeof("+json+")='array' THEN "+json+" ELSE '[]'::jsonb END) item WHERE "+(reference?"item->>'id'":"item#>>'{}'")+" IN (:"+key+"Values))";
  return scalar+" IN (:"+key+"Values)";
 }
 private static String text(Object value){if(!(value instanceof String||value instanceof Number||value instanceof Boolean)||value.toString().length()>200)throw bad("筛选值无效");return value.toString();}
}
