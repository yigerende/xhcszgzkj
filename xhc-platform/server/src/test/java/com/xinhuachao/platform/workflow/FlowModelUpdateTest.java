package com.xinhuachao.platform.workflow;

import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;

class FlowModelUpdateTest {
 private final FlowConnectionsTest sample=new FlowConnectionsTest();
 @Test void runningModelUpgradeAllowsVisualChangesButNotDataStructureChanges(){
  var old=new LinkedHashMap<>(sample.schema());old.put("columns",2);old.put("presentation",Map.of("horizontalPadding",32));
  var visual=new LinkedHashMap<>(old);visual.put("columns",3);visual.put("presentation",Map.of("horizontalPadding",120));
  assertTrue(FlowModelUpdate.sameDataContract(old,visual));
  var fields=new ArrayList<>(ModelSchemaFields(old));var changed=new LinkedHashMap<>(fields.getFirst());changed.put("required",true);fields.set(0,changed);visual.put("fields",fields);
  assertFalse(FlowModelUpdate.sameDataContract(old,visual));
  visual.put("fields",List.of(sample.field("title","text"),sample.field("amount","money"),sample.field("choice","select")));
  assertFalse(FlowModelUpdate.sameDataContract(old,visual));
 }
 @SuppressWarnings("unchecked") private List<Map<String,Object>> ModelSchemaFields(Map<String,Object> s){return (List<Map<String,Object>>)s.get("fields");}
 @Test void routeConditionAndLineStyleChangesDoNotAlterRunningTopology(){
  var a=sample.graph(List.of(sample.edge("e1","napplication","nreview",Map.of("field","amount","op","GT","value",10)),sample.edge("e2","nreview","narchive",null)),List.of(sample.node("nreview")));
  var b=sample.graph(List.of(sample.edge("e1","napplication","nreview",Map.of("field","amount","op","GT","value",100)),sample.edge("e2","nreview","narchive",null)),List.of(sample.node("nreview")));
  assertEquals(FlowRevisionController.route(a),FlowRevisionController.route(b));
  var c=sample.graph(List.of(sample.edge("e1","napplication","narchive",null)),List.of());assertNotEquals(FlowRevisionController.route(a),FlowRevisionController.route(c));
 }
 @Test void newFieldsAreEditableOnlyOnApplicationAndOldConfigurationIsUntouched(){
  var original=sample.graph(List.of(sample.edge("e1","napplication","nreview",null),sample.edge("e2","nreview","narchive",null)),List.of(sample.node("nreview")));
  var schema=Map.<String,Object>of("fields",List.of(sample.field("title","text"),sample.field("amount","number"),sample.field("added","text")));
  map(original.get("application")).put("fields",Map.of("title","EDIT","amount","REQUIRED","choice","HIDDEN"));
  var custom=Map.of("mode","CUSTOM","config",Map.of("horizontalPadding",80,"mobileLayout",Map.of("horizontalPadding",12)));
  nodes(original).getFirst().put("formView",custom);original.put("formLogic",Map.of("rules",List.of(),"dataLinks",List.of()));
  var updated=FlowModelUpdate.candidate(original,schema,2);
  assertEquals(2,updated.get("modelVersion"));assertEquals(1,original.get("modelVersion"));
  assertEquals("EDIT",map(map(updated.get("application")).get("fields")).get("added"));
  assertEquals("HIDDEN",map(nodes(updated).getFirst().get("fields")).get("added"));
  assertEquals("HIDDEN",map(map(updated.get("archive")).get("fields")).get("added"));
  assertEquals("REQUIRED",map(map(updated.get("application")).get("fields")).get("amount"));
  assertFalse(map(nodes(updated).getFirst().get("fields")).containsKey("choice"));
  assertTrue(map(nodes(original).getFirst().get("fields")).containsKey("choice"));
  assertSame(custom,nodes(updated).getFirst().get("formView"));assertSame(original.get("connections"),updated.get("connections"));assertSame(original.get("formLogic"),updated.get("formLogic"));
  assertDoesNotThrow(()->FlowDefinition.validate(updated,schema));
 }
 @Test void removedFieldReferencedByExitIsNotSilentlyRewritten(){
  var original=sample.graph(List.of(sample.edge("e1","napplication","narchive",Map.of("field","amount","op","GT","value",1))),List.of());
  var target=Map.<String,Object>of("fields",List.of(sample.field("title","text")));
  var candidate=FlowModelUpdate.candidate(original,target,2);
  assertThrows(RuntimeException.class,()->FlowDefinition.validate(candidate,target));
  assertEquals(original.get("connections"),candidate.get("connections"));
 }
 @Test void diffIncludesDeviceSpacingAndNestedDetailChangesWithoutExposingScriptBodies(){
  var detailBefore=Map.of("key","lines","label","明细","type","subtable","config",Map.of("fields",List.of(sample.field("amount","number"))));
  var detailAfter=Map.of("key","lines","label","明细","type","subtable","config",Map.of("fields",List.of(sample.field("amount","money"),sample.field("note","text"))));
  var a=Map.<String,Object>of("fields",List.of(detailBefore),"presentation",Map.of("horizontalPadding",32,"mobileHorizontalPadding",16,"events",List.of(Map.of("script","private script before"))));
  var b=Map.<String,Object>of("fields",List.of(detailAfter),"presentation",Map.of("horizontalPadding",120,"mobileHorizontalPadding",0,"events",List.of(Map.of("script","private script after"))));
  var changes=FlowModelUpdate.changes(a,b);
  assertTrue(changes.stream().anyMatch(c->"lines.note".equals(c.get("key"))&&"ADD".equals(c.get("kind"))));
  assertTrue(changes.stream().anyMatch(c->"lines.amount".equals(c.get("key"))&&"CHANGE".equals(c.get("kind"))));
  assertTrue(changes.stream().anyMatch(c->"32 → 120".equals(c.get("summary"))));
  assertTrue(changes.stream().anyMatch(c->"16 → 0".equals(c.get("summary"))));
  assertFalse(changes.toString().contains("private script"));
 }
}
