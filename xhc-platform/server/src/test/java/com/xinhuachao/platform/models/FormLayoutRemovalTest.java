package com.xinhuachao.platform.models;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
class FormLayoutRemovalTest {
 Map<String,Object> schema(){return Map.of("fields",List.of(Map.of("key","title","type","text","label","标题","width",1,"required",true,"options",List.of()),Map.of("key","amount","type","money","label","金额","width",1,"required",false,"options",List.of())));}
 @Test void removedControlsRemainBusinessFieldsAndDoNotChangePermissions(){var c=Map.<String,Object>of("removedFields",List.of("amount"),"mobileLayout",Map.of("removedFields",List.of("title")));assertDoesNotThrow(()->FormPresentation.validate(c,schema()));var rendered=FormPresentation.render(schema(),c,Map.of(),Map.of());assertEquals(2,ModelSchema.fields(rendered).size());assertEquals(false,ModelSchema.fields(rendered).get(1).get("readOnly"));}
 @Test void invalidOrDuplicateRemovedFieldsAreRejected(){for(Object value:List.of("amount",List.of("missing"),List.of("amount","amount")))assertThrows(ResponseStatusException.class,()->FormPresentation.validate(Map.of("removedFields",value),schema()));assertThrows(ResponseStatusException.class,()->FormPresentation.validate(Map.of("mobileLayout",Map.of("removedFields",List.of("missing"))),schema()));}
 @Test void inaccessibleFieldNamesDoNotLeakThroughLayout(){var c=Map.<String,Object>of("removedFields",List.of("amount"),"mobileLayout",Map.of("removedFields",List.of("amount")));var filtered=FormPresentation.clientConfig(c,Map.of("fields",List.of(ModelSchema.fields(schema()).getFirst())));assertEquals(List.of(),filtered.get("removedFields"));assertEquals(List.of(),ModelSchema.cast(filtered.get("mobileLayout")).get("removedFields"));}
}
