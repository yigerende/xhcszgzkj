package com.xinhuachao.platform.collaboration;

import java.math.BigDecimal;
import java.math.MathContext;
import java.util.*;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** A bounded calculation over already-authorized aggregates. No expressions or further queries. */
public final class PortalMetricCalculation {
 private PortalMetricCalculation() {}
 public static Map<String,Object> normalize(Object raw) {
  var c=map(raw);
  if(!Set.of("operation","numerator","denominator").containsAll(c.keySet()))throw bad("计算指标配置无效");
  String operation=Objects.toString(c.get("operation"),"");
  if(!Set.of("divide","percentage","returnRate").contains(operation))throw bad("请选择倍数、百分比或投入收益率");
  var out=new LinkedHashMap<String,Object>();out.put("operation",operation);
  for(String side:List.of("numerator","denominator")) {
   var ids=new ArrayList<String>();
   for(Object id:list(c.get(side),4)) {
    if(!(id instanceof String s)||!s.matches("[a-zA-Z0-9_-]{1,50}")||ids.contains(s))throw bad("计算项须为不重复的指标标识");
    ids.add(s);
   }
   if(ids.isEmpty())throw bad("计算指标的分子和分母均须选择来源指标");
   out.put(side,ids);
  }
  return out;
 }
 public static void validate(List<Map<String,Object>> metrics,String type) {
  for(var m:metrics)if("calculated".equals(m.get("sourceType"))) {
   if(!Set.of("kpi","targets","risks").contains(type))throw bad("计算指标仅用于指标卡、目标或预警");
   var c=map(m.get("calculation"));String snapshotOrigin=null;
   for(String side:List.of("numerator","denominator")) {
    String unit=null;
    for(Object id:list(c.get(side),4)) {
     var source=metrics.stream().filter(v->id.equals(v.get("id"))).findFirst().orElseThrow(()->bad("计算来源已移除，请重新绑定"));
     if("calculated".equals(source.get("sourceType")))throw bad("计算指标只允许引用基础指标，不能循环或嵌套");
     if(!Objects.equals(m.get("timeMode"),source.get("timeMode"))||!Objects.equals(m.get("currency"),source.get("currency")))throw bad("计算项须使用同一时间口径和币种");
     if("snapshot".equals(m.get("timeMode"))) {String origin=source.get("sourceType")+":"+source.get("sourceId")+":"+source.get("schemaVersion")+":"+source.get("snapshotMode")+":"+source.get("dateField");if(snapshotOrigin!=null&&!snapshotOrigin.equals(origin))throw bad("快照计算须绑定同一来源版本和快照日期口径");snapshotOrigin=origin;}
     if(unit!=null&&!unit.equals(source.get("unit")))throw bad("同侧相加的计算项必须使用相同单位");
     unit=Objects.toString(source.get("unit"),"");
    }
   }
  }
 }
 public static Map<String,Object> evaluate(Map<String,Object> metric,Map<String,Map<String,Object>> results) {
  var c=map(metric.get("calculation"));var dependencies=new ArrayList<Map<String,Object>>();
  for(String side:List.of("numerator","denominator"))for(Object id:list(c.get(side),4)) {
   var r=results.get(id);if(r==null)throw bad("计算来源已失效");dependencies.add(r);
  }
  var out=new LinkedHashMap<String,Object>();out.put("value",null);out.put("previous",null);
  out.put("sourceType","calculated");out.put("source","当前组件的授权基础指标计算");out.put("calculation",c);
  if(dependencies.stream().anyMatch(r->r.containsKey("monthValue"))) {
   // A week with no activity can still have valid month-to-date comparisons.
   out.put("monthValue",periodRatio(c,results,"monthValue"));
   out.put("previous",periodRatio(c,results,"previous"));
  }
  int samples=dependencies.stream().filter(r->r.get("history") instanceof List<?>).mapToInt(r->((List<?>)r.get("history")).size()).max().orElse(0);
  if(samples>0){
   var history=new ArrayList<BigDecimal>(samples);
   for(int i=0;i<samples;i++){
    var readings=new HashMap<String,Map<String,Object>>();
    for(var dependency:dependencies){
     if(dependency.get("history") instanceof List<?> series && i<series.size() && series.get(i) instanceof Number v)
      readings.put((String)dependency.get("id"),Map.of("value",v));
     else readings.put((String)dependency.get("id"),Map.of());
    }
    history.add(periodRatio(c,readings,"value"));
   }
   out.put("history",history);
   out.put("previous",history.get(samples-2));
  }
  // Failure in either side must not create a plausible ratio from an incomplete cohort.
  for(String state:List.of("DENIED","INVALID","UNATTRIBUTED","PENDING","PARTIAL","EMPTY"))if(dependencies.stream().anyMatch(r->state.equals(r.get("status")))) {
   out.put("status",state);out.put("message","计算来源未齐备，未以零或部分值计算比率；请展开对应基础指标核对。");return out;
  }
  BigDecimal a=total(c,"numerator",results,"value"),b=total(c,"denominator",results,"value");
  if(a==null||b==null||b.signum()<=0) {
   out.put("status","UNAVAILABLE");out.put("message","计算来源缺值或投入合计不大于零，暂不计算。");return out;
  }
  out.put("value",ratio(a,b,c.get("operation")));out.put("status","CONNECTED");
  BigDecimal oldA=total(c,"numerator",results,"previous"),oldB=total(c,"denominator",results,"previous");
  if(oldA!=null&&oldB!=null&&oldB.signum()>0)out.put("previous",ratio(oldA,oldB,c.get("operation")));
  return out;
 }
 private static BigDecimal periodRatio(Map<String,Object> calculation,Map<String,Map<String,Object>> results,String key){
  BigDecimal a=total(calculation,"numerator",results,key),b=total(calculation,"denominator",results,key);
  return a!=null&&b!=null&&b.signum()>0?ratio(a,b,calculation.get("operation")):null;
 }
 static BigDecimal total(Map<String,Object> c,String side,Map<String,Map<String,Object>> results,String key) {
  BigDecimal sum=BigDecimal.ZERO;
  for(Object id:list(c.get(side),4)) {Object value=results.get(id).get(key);if(!(value instanceof Number))return null;sum=sum.add(new BigDecimal(value.toString()));}
  return sum;
 }
 static BigDecimal ratio(BigDecimal a,BigDecimal b,Object operation) {
  if("percentage".equals(operation))return a.divide(b,MathContext.DECIMAL128).multiply(BigDecimal.valueOf(100));
  return "returnRate".equals(operation)?a.subtract(b).divide(b,MathContext.DECIMAL128).multiply(BigDecimal.valueOf(100)):a.divide(b,MathContext.DECIMAL128);
 }
}
