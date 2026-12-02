package com.xinhuachao.platform.models;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.web.server.ResponseStatusException;
class RecordSourcesTest {
 Map<String,Object> field(String key,String type){return Map.of("key",key,"type",type);}
 Map<String,Object> schema(){return new LinkedHashMap<>(Map.of("fields",List.of(field("period","text"),field("amount","money")),"recordSources",List.of(Map.of("id","prior","name","历史累计","modelId","ledger","version",2,"mode","LAST","orderBy","period","conditions",List.of(Map.of("field","period","source","period","op","LT")),"mappings",List.of(Map.of("target","amount","field","amount","op","VALUE","default",0))))));}
 @Test void calendarBoundaries(){assertEquals("2024-02-29",RecordSourceService.transform("2024-02","MONTH_END"));assertEquals("2025-12",RecordSourceService.transform("2026-01","PREVIOUS_PERIOD"));assertEquals("2026-01",RecordSourceService.transform("2026-12","YEAR_START"));assertThrows(ResponseStatusException.class,()->RecordSourceService.transform("2026-13","MONTH_END"));}
 @Test void validatedClosedQueries(){assertDoesNotThrow(()->RecordSources.validate(schema()));var bad=schema();bad.put("serialization",List.of("invalid"));assertThrows(ResponseStatusException.class,()->RecordSources.validate(bad));}
 @Test void cannotOverwriteSerializationField(){var s=schema();s.put("serialization",Map.of("group","payroll","field","period"));var q=new LinkedHashMap<>(ModelSchema.cast(((List<?>)s.get("recordSources")).getFirst()));q.put("mappings",List.of(Map.of("target","period","field","period","op","VALUE")));s.put("recordSources",List.of(q));assertThrows(ResponseStatusException.class,()->RecordSources.validate(s));}
 @Test void closureRequiresAllCounts(){var s=Map.<String,Object>of("constraints",List.of(Map.of("type","FIELD_COMPARE","left","expected","right","confirmed","op","EQ","when",Map.of("field","status","value","closed"),"message","人数不一致")));assertDoesNotThrow(()->ModelConstraints.enforce(s,Map.of("expected",2,"confirmed",1,"status","open"),false));assertThrows(ResponseStatusException.class,()->ModelConstraints.enforce(s,Map.of("expected",2,"confirmed",1,"status","closed"),false));assertDoesNotThrow(()->ModelConstraints.enforce(s,Map.of("expected",2,"confirmed",new java.math.BigDecimal("2.00"),"status","closed"),false));}
 @Test void malformedSelectorsReturnValidationErrors(){
  for(String key:List.of("mode","empty")){var s=schema();var q=new LinkedHashMap<>(ModelSchema.cast(((List<?>)s.get("recordSources")).getFirst()));q.put(key,null);s.put("recordSources",List.of(q));assertThrows(ResponseStatusException.class,()->RecordSources.validate(s));}
  for(String key:List.of("op","field","transform")){var s=schema();var q=new LinkedHashMap<>(ModelSchema.cast(((List<?>)s.get("recordSources")).getFirst()));var c=new LinkedHashMap<>(ModelSchema.cast(((List<?>)q.get("conditions")).getFirst()));c.put(key,null);q.put("conditions",List.of(c));s.put("recordSources",List.of(q));assertThrows(ResponseStatusException.class,()->RecordSources.validate(s));}
 }
}
