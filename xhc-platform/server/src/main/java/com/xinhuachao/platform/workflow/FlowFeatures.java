package com.xinhuachao.platform.workflow;

import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Optional per-workflow restrictions; these never grant an account permission. */
public final class FlowFeatures {
 private FlowFeatures(){}
 public static final Set<String> KEYS=Set.of("withdraw","transfer","copy","return","reject","resubmit","intervene");
 public static void validate(Map<String,Object> definition){
  if(!definition.containsKey("features"))return;
  if(!(definition.get("features") instanceof Map<?,?> settings)||!KEYS.containsAll(settings.keySet())||settings.values().stream().anyMatch(v->!(v instanceof Boolean)))throw bad("流程功能开关配置无效");
 }
 public static boolean allowed(Map<String,Object> definition,String key){return !(definition.get("features") instanceof Map<?,?> settings)||!Boolean.FALSE.equals(settings.get(key));}
 public static void require(Map<String,Object> definition,String key){if(!allowed(definition,key))throw bad("此流程已在功能管理中关闭该操作");}
 public static Map<String,Boolean> settings(Map<String,Object> definition){var out=new LinkedHashMap<String,Boolean>();for(String k:KEYS)out.put(k,allowed(definition,k));return out;}
}
