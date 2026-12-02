package com.xinhuachao.platform.models;

import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class DateTimeOrderTest {
 Map<String,Object> schema(String a,String b){return Map.of("fields",List.of(Map.of("key","start","type",a),Map.of("key","end","type",b)),"constraints",List.of(Map.of("type","DATE_ORDER","start","start","end","end","message","结束不能早于开始")));}
 @Test void comparesDateTimesSemanticallyAndRejectsMixedTypes(){
  var s=schema("datetime","datetime");
  assertDoesNotThrow(()->ModelConstraints.validate(s));
  assertDoesNotThrow(()->ModelConstraints.enforce(s,Map.of("start","2026-11-10T09:00:00","end","2026-11-10T09:00"),false));
  assertThrows(ResponseStatusException.class,()->ModelConstraints.enforce(s,Map.of("start","2026-11-10T09:01","end","2026-11-10T09:00"),false));
  assertThrows(ResponseStatusException.class,()->ModelConstraints.validate(schema("date","datetime")));
  assertDoesNotThrow(()->ModelConstraints.enforce(schema("date","date"),Map.of("start","2026-11-10","end","2026-11-11"),false));
 }
}
