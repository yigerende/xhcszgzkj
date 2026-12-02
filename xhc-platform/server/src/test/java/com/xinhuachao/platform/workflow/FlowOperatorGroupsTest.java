package com.xinhuachao.platform.workflow;

import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FlowOperatorGroupsTest {
 private final FlowConnectionsTest fixture=new FlowConnectionsTest();
 Map<String,Object> source(){return Map.of("type","USER","id","admin");}
 Map<String,Object> group(String id){var g=new LinkedHashMap<String,Object>();g.put("id",id);g.put("name","操作组");g.put("condition",null);g.put("sources",List.of(source()));return g;}
 Map<String,Object> node(List<Map<String,Object>> groups){var n=fixture.node("nreview");n.put("approverPolicy",Map.of("groups",groups));return n;}
 @Test void invalidGroupsFailAtConfigurationBoundary(){
  assertThrows(RuntimeException.class,()->FlowOperatorGroups.validate(node(List.of()),fixture.schema()));
  assertThrows(RuntimeException.class,()->FlowOperatorGroups.validate(node(List.of(group("ogsame"),group("ogsame"))),fixture.schema()));
  var g=group("ogfirst");g.put("sources",List.of());assertThrows(RuntimeException.class,()->FlowOperatorGroups.validate(node(List.of(g)),fixture.schema()));
  g.put("sources",List.of(source()));g.put("condition",Map.of("field","unknown","op","EQ","value","a"));assertThrows(RuntimeException.class,()->FlowOperatorGroups.validate(node(List.of(g)),fixture.schema()));
  var unknown=group("ogsecond");unknown.put("script","execute()");assertThrows(RuntimeException.class,()->FlowOperatorGroups.validate(node(List.of(unknown)),fixture.schema()));
 }
 @Test void explicitGroupsReplaceLegacySourcesWithoutDroppingFallback(){
  var n=node(List.of(group("ogfirst")));var p=new LinkedHashMap<>(FlowDefinition.map(n.get("approverPolicy")));p.put("additionalSources",List.of(Map.of("type","USER","id","legacy")));p.put("fallback",Map.of("type","USER","id","fallback"));n.put("approverPolicy",p);
  assertDoesNotThrow(()->FlowParticipants.validatePolicy(n,fixture.schema()));
  assertEquals(List.of(source()),FlowOperatorGroups.sources(n,false));
  assertEquals(2,FlowOperatorGroups.sources(n,true).size());
 }
 @Test void previewCannotUseHiddenConditionalFields(){
  var condition=Map.of("match","ALL","conditions",List.of(Map.of("field","amount","op","GE","value",100),Map.of("field","choice","op","EQ","value","A")));
  assertFalse(FlowOperatorGroups.visible(condition,Set.of("amount")));
  assertTrue(FlowOperatorGroups.visible(condition,Set.of("amount","choice")));
 }
 @Test void acknowledgementIsARealAllParticipantsUserTaskAndCannotWriteFields(){
  var n=fixture.node("nreview");n.put("kind","COPY_ACK");n.put("approvalMode","ALL");
  var d=fixture.graph(List.of(fixture.edge("e1","napplication","nreview",null),fixture.edge("e2","nreview","narchive",null)),List.of(n));
  assertDoesNotThrow(()->FlowDefinition.validate(d,fixture.schema()));
  var task=(org.flowable.bpmn.model.UserTask)FlowDefinition.bpmn("sample","sample",d).getMainProcess().getFlowElement("nreview");assertNotNull(task.getLoopCharacteristics());assertFalse(task.getLoopCharacteristics().isSequential());
  n.put("approvalMode","ANY");assertThrows(RuntimeException.class,()->FlowDefinition.validate(d,fixture.schema()));n.put("approvalMode","ALL");n.put("fields",Map.of("title","EDIT","amount","READ","choice","READ"));assertThrows(RuntimeException.class,()->FlowDefinition.validate(d,fixture.schema()));
 }
}
