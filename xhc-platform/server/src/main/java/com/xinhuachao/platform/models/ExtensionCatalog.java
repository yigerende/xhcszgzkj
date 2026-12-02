package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;

@Service public class ExtensionCatalog {
 final ModelService s;final DataLinkService links;public ExtensionCatalog(ModelService s,DataLinkService links){this.s=s;this.links=links;}
 public static final Set<String> EVENTS=Set.of("LOAD","CHANGE","ROW_ADD","ROW_REMOVE","BEFORE_SAVE","AFTER_SAVE","BEFORE_SUBMIT","AFTER_SUBMIT","BEFORE_APPROVE","AFTER_APPROVE","BEFORE_RETURN","AFTER_RETURN","BEFORE_REJECT","AFTER_REJECT","BEFORE_RESUBMIT","AFTER_RESUBMIT","BUTTON");
 public static void validateShape(Object raw,Map<String,Object> schema){if(!(raw instanceof List<?> list)||list.size()>20)throw bad("每个视图最多 20 个事件绑定");for(Object item:list){if(!(item instanceof Map<?,?> b)||!Set.of("event","scriptId","version","field").containsAll(b.keySet())||!(b.get("event") instanceof String)||!EVENTS.contains(b.get("event"))||!(b.get("scriptId") instanceof String id)||!id.matches("[a-z][a-z0-9_]{1,39}")||!(b.get("version") instanceof Number v)||v.intValue()<1||v.intValue()!=v.doubleValue())throw bad("脚本事件绑定无效");if(b.containsKey("field")&&!"".equals(b.get("field"))&&!FormPresentation.path(schema,b.get("field")))throw bad("事件字段无效");}}
 public void validate(Map<String,Object> schema){links.validate(schema);if(!(schema.get("presentation") instanceof Map<?,?> p)||!(p.get("events") instanceof List<?> events))return;validateShape(events,schema);for(Object raw:events){var b=cast(raw);release((String)b.get("scriptId"),((Number)b.get("version")).intValue(),true);}}
 public Map<String,Object> release(String id,int version,boolean enabled){return s.db.sql("SELECT r.*,e.enabled FROM form_extension_release r JOIN form_extension e ON e.id=r.extension_id WHERE r.extension_id=:id AND r.version=:v"+(enabled?" AND e.enabled":"")).param("id",id).param("v",version).query().listOfRows().stream().findFirst().orElseThrow(()->bad("脚本不存在、未发布或已停用："+id));}
}
