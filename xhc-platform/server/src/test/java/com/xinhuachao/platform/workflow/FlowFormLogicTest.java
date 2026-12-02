package com.xinhuachao.platform.workflow;
import java.util.*;
import org.junit.jupiter.api.Test;
import com.xinhuachao.platform.models.FormPresentation;
import static org.junit.jupiter.api.Assertions.*;

class FlowFormLogicTest {
 Map<String,Object> rule(String value){return Map.of("id","r1","name","shared","conditions",List.of(),"match","ALL","effects",List.of(Map.of("type","SET","field","title","value",value)));}
 @Test void sharedRulesOverrideOnlyLogicAndNeverMutateNodeTemplate(){
  var schema=new LinkedHashMap<>(new FlowConnectionsTest().schema());var local=Map.<String,Object>of("columns",3,"fields",Map.of("amount",Map.of("mode","READ")),"rules",List.of(rule("local")),"events",List.of());schema.put("presentation",local);
  var d=Map.<String,Object>of("formLogic",Map.of("rules",List.of(rule("shared")),"dataLinks",List.of()));
  var result=FlowFormLogic.apply(d,schema);var p=FlowDefinition.map(result.get("presentation"));
  assertEquals(3,p.get("columns"));assertSame(local.get("events"),p.get("events"));
  var evaluated=FormPresentation.evaluate(result,p,Map.of("title","input"));assertEquals("shared",evaluated.data().get("title"));assertEquals("READ",evaluated.modes().get("amount"));
  assertEquals(List.of(rule("local")),local.get("rules"));assertSame(schema,FlowFormLogic.apply(Map.of(),schema));
 }
 @Test void emptySharedRulesIntentionallyDisableLegacyRules(){
  var schema=new LinkedHashMap<>(new FlowConnectionsTest().schema());schema.put("presentation",Map.of("rules",List.of(rule("legacy"))));
  var result=FlowFormLogic.apply(Map.of("formLogic",Map.of("rules",List.of(),"dataLinks",List.of())),schema);
  assertEquals("input",FormPresentation.evaluate(result,FlowDefinition.map(result.get("presentation")),Map.of("title","input")).data().get("title"));
 }
 @Test void invalidContractsAndUnknownFieldsAreRejected(){
  var schema=new FlowConnectionsTest().schema();
  for(Object value:List.of("invalid",Map.of("rules",List.of()),Map.of("rules",List.of(),"dataLinks",List.of(),"events",List.of()),Map.of("rules",List.of(),"dataLinks","bad")))assertThrows(RuntimeException.class,()->FlowFormLogic.validate(Map.of("formLogic",value),schema));
  var r=new HashMap<>(rule("x"));r.put("effects",List.of(Map.of("type","SET","field","missing","value","bad")));assertThrows(RuntimeException.class,()->FlowFormLogic.validate(Map.of("formLogic",Map.of("rules",List.of(r),"dataLinks",List.of())),schema));
 }
}
