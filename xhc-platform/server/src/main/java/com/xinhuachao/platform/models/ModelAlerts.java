package com.xinhuachao.platform.models;
import java.util.*;
import java.math.BigDecimal;
import java.time.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Closed conditions, with no expressions, SQL, scripts or remote calls. */
public final class ModelAlerts {
 private ModelAlerts(){}
 public static List<Map<String,Object>> rules(Map<String,Object> schema){return ((List<?>)schema.getOrDefault("alerts",List.of())).stream().map(ModelSchema::cast).toList();}
 public static void validate(Map<String,Object> schema){
  if(!(schema.getOrDefault("alerts",List.of()) instanceof List<?> list)||list.size()>12)throw bad("每个模型最多 12 项预警");var ids=new HashSet<String>();
  for(var r:rules(schema)){
   if(!Set.of("id","name","enabled","pendingSource","conditions","ownerField","roles","asOfField","maxAgeDays","aggregate").containsAll(r.keySet())||!ids.add(ModelWorkspaceSchema.identifier(r.get("id")))||!(r.get("enabled") instanceof Boolean))throw bad("预警标识或配置无效");ModelWorkspaceSchema.text(r.get("name"),80);
   if(r.containsKey("pendingSource"))ModelWorkspaceSchema.text(r.get("pendingSource"),100);
   if(r.containsKey("ownerField")&&!"person".equals(RecordSources.field(schema,r.get("ownerField")).get("type")))throw bad("预警负责人请选择人员字段");
   var roles=ModelWorkspaceSchema.list(r.getOrDefault("roles",List.of()),8);for(Object role:roles)if(!(role instanceof String t)||!t.matches("[A-Z][A-Z0-9_]{1,39}"))throw bad("预警岗位无效");if(roles.isEmpty()&&!r.containsKey("ownerField"))throw bad("请选择预警负责人或责任岗位");
   if(r.containsKey("asOfField")){if(!"date".equals(RecordSources.field(schema,r.get("asOfField")).get("type"))||!(r.get("maxAgeDays") instanceof Number n)||n.intValue()<0||n.intValue()>365||n.doubleValue()!=n.intValue())throw bad("数据截止日期与有效天数无效");}
   if(r.containsKey("aggregate")){var a=RecordSources.object(r.get("aggregate"));if(!a.keySet().equals(Set.of("field","groupBy")))throw bad("预警汇总配置无效");var value=RecordSources.field(schema,a.get("field"));if(!Set.of("number","money").contains(value.get("type")))throw bad("预警汇总必须选择数值字段");var keys=ModelWorkspaceSchema.list(a.get("groupBy"),6);if(keys.isEmpty())throw bad("请选择汇总分组");for(Object key:keys){var f=RecordSources.field(schema,key);if(!Set.of("reference","text","select","date","person","department").contains(f.get("type")))throw bad("汇总分组字段无效");}}
   var conditions=ModelWorkspaceSchema.list(r.get("conditions"),8);if(conditions.isEmpty())throw bad("请配置预警触发条件");
   for(Object raw:conditions){var c=RecordSources.object(raw);if(!Set.of("field","op","value","compareField").containsAll(c.keySet())||c.containsKey("value")==c.containsKey("compareField")||!Set.of("EQ","NE","LT","LE","GT","GE","DAYS_BEFORE","DAYS_AFTER").contains(c.get("op")))throw bad("预警条件无效");var f=RecordSources.field(schema,c.get("field"));String op=c.get("op").toString();if(op.startsWith("DAYS_")&&!"date".equals(f.get("type")))throw bad("日期预警请选择日期字段");if(c.containsKey("compareField")){var to=RecordSources.field(schema,c.get("compareField"));if(!Set.of("number","money").contains(to.get("type")))throw bad("对比阈值必须为数字字段");}else if(!(c.get("value") instanceof String||c.get("value") instanceof Number||c.get("value") instanceof Boolean))throw bad("预警阈值无效");if(!Set.of("EQ","NE").contains(op)&&!op.startsWith("DAYS_")&&!Set.of("number","money").contains(f.get("type")))throw bad("数值比较请选择数量字段");}
  }
 }
 public static Set<String> dependencies(Map<String,Object> rule){var keys=new HashSet<String>();if(rule.get("aggregate") instanceof Map<?,?> a){keys.add(a.get("field").toString());for(Object key:(List<?>)a.get("groupBy"))keys.add(key.toString());}for(String k:List.of("asOfField","ownerField"))if(rule.get(k) instanceof String f)keys.add(f);for(Object raw:(List<?>)rule.get("conditions")){var c=cast(raw);keys.add(c.get("field").toString());if(c.get("compareField") instanceof String f)keys.add(f);}return keys;}
 public static String evaluate(Map<String,Object> rule,Map<String,Object> data,LocalDate today){
  if(rule.get("asOfField") instanceof String key){try{LocalDate asOf=LocalDate.parse(Objects.toString(data.get(key),""));long age=java.time.temporal.ChronoUnit.DAYS.between(asOf,today);if(age<0||age>((Number)rule.get("maxAgeDays")).intValue())return "STALE_SOURCE";}catch(Exception e){return "STALE_SOURCE";}}
  for(Object raw:(List<?>)rule.get("conditions")){var c=cast(raw);Object left=data.get(c.get("field")),right=c.containsKey("compareField")?data.get(c.get("compareField")):c.get("value");if(left==null||right==null)return "INCOMPLETE";String op=c.get("op").toString();boolean hit;
   try{if(op.startsWith("DAYS_")){long days=java.time.temporal.ChronoUnit.DAYS.between(today,LocalDate.parse(left.toString()));var threshold=new BigDecimal(right.toString());hit=op.equals("DAYS_BEFORE")?days>=0&&BigDecimal.valueOf(days).compareTo(threshold)<=0:BigDecimal.valueOf(-days).compareTo(threshold)>=0;}
    else if(op.equals("EQ")||op.equals("NE")){hit=equivalent(DataLinkService.scalar(left),right);if(op.equals("NE"))hit=!hit;}
    else{int cmp=new BigDecimal(left.toString()).compareTo(new BigDecimal(right.toString()));hit=switch(op){case "LT"->cmp<0;case "LE"->cmp<=0;case "GT"->cmp>0;case "GE"->cmp>=0;default->false;};}
   }catch(Exception e){return "INCOMPLETE";}if(!hit)return "CLEAR";
  }return "HIT";
 }
}
