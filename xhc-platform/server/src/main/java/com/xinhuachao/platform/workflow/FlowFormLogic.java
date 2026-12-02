package com.xinhuachao.platform.workflow;

import java.util.*;
import com.xinhuachao.platform.models.FormPresentation;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** One versioned rule set for the complete workflow; node layout/events stay independent. */
public final class FlowFormLogic {
 private FlowFormLogic(){}
 public static void validate(Map<String,Object> definition,Map<String,Object> schema){
  if(!definition.containsKey("formLogic"))return;
  if(!(definition.get("formLogic") instanceof Map<?,?> logic)||!logic.keySet().equals(Set.of("rules","dataLinks")))throw bad("流程统一联动只允许条件联动和数据联动");
  FormPresentation.validate(cast(logic),schema);
 }
 public static Map<String,Object> apply(Map<String,Object> definition,Map<String,Object> schema){
  if(!definition.containsKey("formLogic"))return schema; // Immutable legacy releases keep their original behavior.
  validate(definition,schema);
  var presentation=new LinkedHashMap<String,Object>(schema.get("presentation") instanceof Map<?,?>?cast(schema.get("presentation")):Map.of());
  presentation.putAll(cast(definition.get("formLogic")));
  var result=new LinkedHashMap<>(schema);result.put("presentation",presentation);return result;
 }
}
