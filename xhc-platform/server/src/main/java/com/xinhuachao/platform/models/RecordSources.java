package com.xinhuachao.platform.models;

import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Closed query/aggregate definitions. Business model names exist only in configuration. */
public final class RecordSources {
 private RecordSources(){}
 public static Set<String> outputs(Map<String,Object> schema){var out=new HashSet<String>();for(Object raw:(List<?>)schema.getOrDefault("recordSources",List.of()))for(Object m:(List<?>)cast(raw).getOrDefault("mappings",List.of()))out.add((String)cast(m).get("target"));return out;}
 public static void validate(Map<String,Object> schema){
  if(schema.containsKey("serialization")){var c=object(schema.get("serialization"));if(!c.keySet().equals(Set.of("group","field")))throw bad("串行范围配置无效");ModelWorkspaceSchema.identifier(c.get("group"));var f=field(schema,c.get("field"));if(!Arrays.asList("text","person","reference").contains(f.get("type")))throw bad("并发保护请选择文本或单选对象字段");}
  var ids=new HashSet<String>();var targets=new HashSet<String>();
  for(Object raw:ModelWorkspaceSchema.list(schema.getOrDefault("recordSources",List.of()),8)){
   if(!(raw instanceof Map<?,?>))throw bad("期间取数配置无效");var q=cast(raw);
   if(!Set.of("sourceType","id","name","modelId","version","conditions","mode","orderBy","empty","mappings","requireAll","message","when").containsAll(q.keySet())||!ids.add(ModelWorkspaceSchema.identifier(q.get("id"))))throw bad("取数配置或标识无效");
   if(!Set.of("MODEL","CRM").contains(q.getOrDefault("sourceType","MODEL")))throw bad("取数来源类型无效");
   if(q.containsKey("when")){var w=object(q.get("when"));if(!w.keySet().equals(Set.of("field","value")))throw bad("取数启用条件无效");field(schema,w.get("field"));}
   ModelWorkspaceSchema.text(q.get("name"),80);ModelWorkspaceSchema.identifier(q.get("modelId"));if(!(q.get("version") instanceof Number v)||v.intValue()<1||v.doubleValue()!=v.intValue())throw bad("取数来源版本无效");
   if(!Arrays.asList("ONE","LAST","AGGREGATE","ASSERT_EMPTY").contains(q.get("mode"))||!Arrays.asList("ERROR","DEFAULT").contains(q.getOrDefault("empty","ERROR"))||!(q.getOrDefault("requireAll",false) instanceof Boolean))throw bad("取数方式无效");
   if(q.containsKey("message"))ModelWorkspaceSchema.text(q.get("message"),180);
   if("LAST".equals(q.get("mode")))ModelWorkspaceSchema.identifier(q.get("orderBy"));
   var conditions=ModelWorkspaceSchema.list(q.get("conditions"),12);if(conditions.isEmpty())throw bad("取数必须设置筛选条件");
   for(Object item:conditions){var c=object(item);if(!Set.of("field","op","source","value","transform","allowEmpty").containsAll(c.keySet())||c.containsKey("source")==c.containsKey("value")||!Arrays.asList("EQ","NE","LT","LE","GT","GE","IN").contains(c.get("op")))throw bad("取数筛选无效");if(!Arrays.asList("$approval","$id").contains(c.get("field")))ModelWorkspaceSchema.identifier(c.get("field"));if(c.containsKey("source")&&!"$record".equals(c.get("source")))field(schema,c.get("source"));if(c.containsKey("value")&&!(c.get("value") instanceof String||c.get("value") instanceof Number||c.get("value") instanceof Boolean||"IN".equals(c.get("op"))&&c.get("value") instanceof List<?> values&&!values.isEmpty()&&values.size()<=20&&values.stream().allMatch(itemValue->itemValue instanceof String||itemValue instanceof Number)))throw bad("取数常量无效");if("IN".equals(c.get("op"))&&(!(c.get("value") instanceof List<?>)||!"NONE".equals(c.getOrDefault("transform","NONE"))))throw bad("多选筛选请选择固定值列表且不使用期间转换");if(!Arrays.asList("NONE","MONTH_START","MONTH_END","YEAR_START","PREVIOUS_PERIOD","YEAR","PERIOD_START","PERIOD_END").contains(c.getOrDefault("transform","NONE"))||!(c.getOrDefault("allowEmpty",false) instanceof Boolean))throw bad("取数期间转换无效");}
   var mappings=ModelWorkspaceSchema.list(q.getOrDefault("mappings",List.of()),40);if(!"ASSERT_EMPTY".equals(q.get("mode"))&&mappings.isEmpty())throw bad("请设置带出字段");
   for(Object item:mappings){var m=object(item);if(!Set.of("target","field","op","default").containsAll(m.keySet())||!Arrays.asList("VALUE","SUM","COUNT","REFERENCE").contains(m.get("op")))throw bad("取数映射无效");var f=field(schema,m.get("target"));if(f.containsKey("calculation")||schema.get("serialization") instanceof Map<?,?> z&&Objects.equals(z.get("field"),m.get("target"))||!targets.add((String)m.get("target")))throw bad("取数不能写入计算字段或重复目标");if(m.containsKey("field"))ModelWorkspaceSchema.identifier(m.get("field"));if(Arrays.asList("VALUE","SUM").contains(m.get("op"))&&!m.containsKey("field"))throw bad("请选择来源字段");if("SUM".equals(m.get("op"))||"COUNT".equals(m.get("op"))){if(!Arrays.asList("number","money").contains(f.get("type")))throw bad("汇总目标必须是数字或金额");}if("AGGREGATE".equals(q.get("mode"))&&!Arrays.asList("SUM","COUNT").contains(m.get("op")))throw bad("多条汇总只支持合计或计数");if("REFERENCE".equals(m.get("op"))&&(!"reference".equals(f.get("type"))||!Objects.equals(config(f).get("source"),q.getOrDefault("sourceType","MODEL"))||!Objects.equals(config(f).get("target"),q.get("modelId"))))throw bad("关联带出目标不匹配");if(m.containsKey("default")&&m.get("default")!=null&&!(m.get("default") instanceof String||m.get("default") instanceof Number||m.get("default") instanceof Boolean))throw bad("取数默认值无效");}
  }
 }
 public static Map<String,Object> object(Object value){if(!(value instanceof Map<?,?>))throw bad("取数配置必须是对象");return cast(value);}
 public static Map<String,Object> field(Map<String,Object> schema,Object key){return fields(schema).stream().filter(f->Objects.equals(f.get("key"),key)).findFirst().orElseThrow(()->bad("取数字段不存在"));}
}
