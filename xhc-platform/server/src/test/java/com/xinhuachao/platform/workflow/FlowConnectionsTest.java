package com.xinhuachao.platform.workflow;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FlowConnectionsTest {
 @Test void generatedBpmnPassesFlowableValidationIncludingSoleConditionalExit(){
  var condition=Map.of("field","amount","op","GT","value",300);
  var graphs=List.of(
   graph(List.of(edge("e1","napplication","narchive",null)),List.of()),
   graph(List.of(edge("e1","napplication","narchive",condition)),List.of()),
   graph(List.of(edge("e1","napplication","nreview",condition),edge("e2","napplication","narchive",Map.of("field","amount","op","LE","value",300)),edge("e3","nreview","narchive",null)),List.of(node("nreview")))
  );
  for(var d:graphs){
   var converter=new org.flowable.bpmn.converter.BpmnXMLConverter();
   byte[] xml=converter.convertToXML(FlowDefinition.bpmn("sample","sample",d));
   var parsed=converter.convertToBpmnModel(new org.flowable.common.engine.impl.util.io.BytesStreamSource(xml),true,true);
   var errors=new org.flowable.validation.ProcessValidatorFactory().createDefaultProcessValidator().validate(parsed);
   assertTrue(errors.isEmpty(),errors.toString());
  }
 }
 Map<String,Object> field(String key,String type){return Map.of("key",key,"label",key,"type",type,"required",false,"width",1,"options",List.of());}
 Map<String,Object> schema(){return Map.of("fields",List.of(field("title","text"),field("amount","number"),field("choice","select")));}
 Map<String,Object> node(String id){var n=new LinkedHashMap<String,Object>();n.put("id",id);n.put("name",id);n.put("approver",Map.of("type","APPLICANT"));n.put("condition",null);n.put("fields",Map.of("title","READ","amount","READ","choice","READ"));n.put("before",List.of());n.put("after",List.of());return n;}
 Map<String,Object> edge(String id,String from,String to,Object condition){var e=new LinkedHashMap<String,Object>();e.put("id",id);e.put("name",id);e.put("from",from);e.put("to",to);e.put("condition",condition);return e;}
 Map<String,Object> graph(List<Map<String,Object>> edges,List<Map<String,Object>> nodes){return new LinkedHashMap<>(Map.of("modelId","sample","modelVersion",1,"nodes",nodes,"connections",edges,"application",node("napplication"),"archive",node("narchive"),"beforeSubmit",List.of("VALIDATE_FORM"),"afterComplete",List.of("WRITE_STATUS")));}
 @Test void directArchiveHasNoInventedApproval(){var d=graph(List.of(edge("e1","napplication","narchive",null)),List.of());assertDoesNotThrow(()->FlowDefinition.validate(d,schema()));var p=FlowDefinition.bpmn("sample","sample",d).getMainProcess();assertNotNull(p.getFlowElement("terminal_archive"));assertNull(p.getFlowElement("nreview"));}
 @Test void exactThresholdAndReconvergencePreserved(){var d=graph(List.of(edge("e1","napplication","nreview",Map.of("field","amount","op","GT","value",300)),edge("e2","napplication","narchive",Map.of("field","amount","op","LE","value",300)),edge("e3","nreview","narchive",null)),List.of(node("nreview")));FlowDefinition.validate(d,schema());assertEquals("e2",FlowConnections.choose(d,"napplication",Map.of("amount",300)));assertEquals("e1",FlowConnections.choose(d,"napplication",Map.of("amount",301)));assertEquals("terminal_archive",((org.flowable.bpmn.model.SequenceFlow)FlowDefinition.bpmn("sample","sample",d).getMainProcess().getFlowElement("e2")).getTargetRef());}
 @Test void ambiguousOrMissingOutletsFailClosed(){var d=graph(List.of(edge("e1","napplication","nreview",null),edge("e2","napplication","narchive",null),edge("e3","nreview","narchive",null)),List.of(node("nreview")));var ambiguous=d;assertThrows(RuntimeException.class,()->FlowConnections.choose(ambiguous,"napplication",Map.of()));d=graph(List.of(edge("e1","napplication","narchive",Map.of("field","amount","op","GT","value",300))),List.of());var missing=d;assertThrows(RuntimeException.class,()->FlowConnections.choose(missing,"napplication",Map.of("amount",1)));}
 @Test void cyclesAndDisconnectedNodesRejected(){var a=node("na");var b=node("nb");assertThrows(RuntimeException.class,()->FlowDefinition.validate(graph(List.of(edge("e1","napplication","na",null),edge("e2","na","nb",null),edge("e3","nb","na",null),edge("e4","nb","narchive",null)),List.of(a,b)),schema()));assertThrows(RuntimeException.class,()->FlowDefinition.validate(graph(List.of(edge("e1","napplication","narchive",null)),List.of(a)),schema()));}
 @Test void groupedAndMultivaluedRulesUseTypedValues(){var c=Map.of("match","ALL","conditions",List.of(Map.of("field","amount","op","GE","value",300),Map.of("field","choice","op","IN","value",List.of("A","B")))) ;assertTrue(FlowConnections.matches(c,Map.of("amount",300.0,"choice",List.of("B","C"))));assertFalse(FlowConnections.matches(c,Map.of("amount",299,"choice","B")));assertFalse(FlowConnections.matches(c,Map.of("amount",300,"choice","AB")));}
 @Test void pendingRulesCannotRunAndScriptsAreRejected(){assertThrows(RuntimeException.class,()->FlowConnections.matches(Map.of("pending","待关联"),Map.of()));assertThrows(RuntimeException.class,()->FlowConnections.condition(Map.of("script","fetch()"),schema(),0,new int[]{0}));var d=graph(List.of(edge("e1","napplication","narchive",Map.of("pending","待关联"))),List.of());assertDoesNotThrow(()->FlowDefinition.validate(d,schema()));assertTrue(FlowConnections.pending(FlowConnections.edges(d).getFirst().get("condition")));}
}
