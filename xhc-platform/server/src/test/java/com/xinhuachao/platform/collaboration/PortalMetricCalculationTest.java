package com.xinhuachao.platform.collaboration;

import java.math.BigDecimal;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class PortalMetricCalculationTest {
 Map<String,Object> calculation(String op){return Map.of("operation",op,"numerator",List.of("revenue"),"denominator",List.of("cost","expense"));}
 Map<String,Object> definition(String id,String source){var m=new HashMap<String,Object>();m.putAll(Map.of("id",id,"sourceType",source,"unit","元","currency","CNY","timeMode","period"));if(source.equals("calculated"))m.put("calculation",calculation("divide"));return m;}
 Map<String,Object> value(Number value,String status){var m=new HashMap<String,Object>();m.put("value",value);m.put("status",status);m.put("previous",value);return m;}
 Map<String,Map<String,Object>> data(){return new HashMap<>(Map.of("revenue",value(1000,"CONNECTED"),"cost",value(600,"CONNECTED"),"expense",value(200,"CONNECTED")));}
 @Test void computesFromAggregateAmountsAndNotAverageRatios(){
  var m=definition("result","calculated");var r=PortalMetricCalculation.evaluate(m,data());assertEquals(0,new BigDecimal("1.25").compareTo((BigDecimal)r.get("value")));assertEquals(r.get("value"),r.get("previous"));
  m.put("calculation",calculation("returnRate"));r=PortalMetricCalculation.evaluate(m,data());assertEquals(0,new BigDecimal("25").compareTo((BigDecimal)r.get("value")));
  m.put("calculation",calculation("percentage"));r=PortalMetricCalculation.evaluate(m,data());assertEquals(0,new BigDecimal("125").compareTo((BigDecimal)r.get("value")));
 }
 @Test void missingDeniedAndPartialInputsDoNotProduceRatios(){
  for(String state:List.of("DENIED","EMPTY","PARTIAL","PENDING","UNATTRIBUTED","INVALID")){var data=data();data.put("expense",value(200,state));var r=PortalMetricCalculation.evaluate(definition("r","calculated"),data);assertEquals(state,r.get("status"));assertNull(r.get("value"));assertNull(r.get("previous"));}
  for(int cost:List.of(-200,-300)){var data=data();data.put("cost",value(cost,"CONNECTED"));var r=PortalMetricCalculation.evaluate(definition("r","calculated"),data);assertEquals("UNAVAILABLE",r.get("status"));assertNull(r.get("value"));}
 }
 @Test void refusesCyclesMissingReferencesMixedUnitsAndTime(){
  var r=definition("result","calculated");var revenue=definition("revenue","model");var cost=definition("cost","model");var expense=definition("expense","model");var all=List.of(r,revenue,cost,expense);
  assertDoesNotThrow(()->PortalMetricCalculation.validate(all,"kpi"));
  expense.put("sourceType","calculated");assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.validate(all,"kpi"));expense.put("sourceType","model");
  expense.put("unit","人");assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.validate(all,"kpi"));expense.put("unit","元");
  expense.put("timeMode","snapshot");assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.validate(all,"kpi"));expense.put("timeMode","period");
  assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.validate(List.of(r,revenue,cost),"kpi"));assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.validate(all,"trend"));
 }
 @Test void configurationRejectsUnboundedOrExecutableExpressions(){
  assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.normalize(Map.of("operation","eval","numerator",List.of("revenue"),"denominator",List.of("cost"))));
  assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.normalize(Map.of("operation","divide","numerator",List.of("revenue","revenue"),"denominator",List.of("cost"))));
  assertThrows(ResponseStatusException.class,()->PortalMetricCalculation.normalize(Map.of("operation","divide","numerator",List.of("a","b","c","d","e"),"denominator",List.of("cost"))));
 }
}
