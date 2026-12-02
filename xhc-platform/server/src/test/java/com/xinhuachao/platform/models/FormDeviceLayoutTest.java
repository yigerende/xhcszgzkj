package com.xinhuachao.platform.models;

import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FormDeviceLayoutTest {
 private final Map<String,Object> schema=Map.of("columns",2,"fields",List.of(Map.of("key","title","width",1),Map.of("key","secret","width",1)));
 @Test void independentMobileLayoutKeepsSharedSemantics(){
  var config=Map.<String,Object>of("columns",2,"fields",Map.of("title",Map.of("mode","READ")),"mobileLayout",Map.of("columns",4,"order",List.of("secret","title"),"fields",Map.of("title",Map.of("width",3,"label","手机标题"))));
  assertDoesNotThrow(()->FormPresentation.validate(config,schema));
  assertEquals("READ",FormPresentation.evaluate(schema,config,Map.of()).modes().get("title"));
 }
 @Test void mobileLayoutCannotInjectPermissionsRulesOrNestedOverrides(){
  for(var layout:List.of(Map.of("fields",Map.of("title",Map.of("mode","EDIT"))),Map.of("rules",List.of()),Map.of("events",List.of()),Map.of("dataLinks",List.of()),Map.of("mobileLayout",Map.of())))
   assertThrows(RuntimeException.class,()->FormPresentation.validate(Map.of("mobileLayout",layout),schema));
 }
 @Test void mobileLayoutValidatesColumnsWidthAndFieldIdentity(){
  for(var layout:List.of(Map.of("columns",41),Map.of("columns",2,"fields",Map.of("title",Map.of("width",3))),Map.of("order",List.of("missing")),Map.of("fields",Map.of("missing",Map.of("label","bad")))))
   assertThrows(RuntimeException.class,()->FormPresentation.validate(Map.of("mobileLayout",layout),schema));
 }
 @Test void hiddenMetadataIsFilteredInBothDeviceLayouts(){
  var layout=Map.<String,Object>of("order",List.of("title","secret"),"fields",Map.of("title",Map.of("width",1),"secret",Map.of("label","private")));
  var safe=FormPresentation.clientConfig(Map.of("order",layout.get("order"),"fields",layout.get("fields"),"mobileLayout",layout),Map.of("fields",List.of(Map.of("key","title"))));
  assertEquals(List.of("title"),safe.get("order"));
  var mobile=ModelSchema.cast(safe.get("mobileLayout"));assertEquals(List.of("title"),mobile.get("order"));assertFalse(ModelSchema.cast(mobile.get("fields")).containsKey("secret"));
 }
 @Test void oldConfigurationsRemainValid(){assertDoesNotThrow(()->FormPresentation.validate(Map.of("columns",3,"mobileHorizontalPadding",8),schema));}
}
