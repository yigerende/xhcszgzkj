package com.xinhuachao.platform.models;
import java.util.*;
import java.math.BigDecimal;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Small declarative validators; enforced for forms, workflow saves and action-created records alike. */
public final class ModelConstraints {
 private ModelConstraints(){}
 public static void validate(Map<String,Object> schema){
  if(!schema.containsKey("constraints"))return;
  if(!(schema.get("constraints") instanceof List<?> list)||list.size()>20)throw bad("业务校验最多配置 20 条");
  var fs=new HashMap<String,Map<String,Object>>();fields(schema).forEach(f->fs.put((String)f.get("key"),f));
  var uniqueIds=new HashSet<String>();
  for(Object raw:list){if(!(raw instanceof Map<?,?>))throw bad("业务校验格式无效");var c=cast(raw);String type=Objects.toString(c.get("type"),"");
   if(!Set.of("type","field","min","max","start","end","message","initial","rules","reference","source","target","overridePermission","id","fields","values","except","format","actions","hookOnly","mappings","left","right","op","when","actionOnly","approved","stateField","states","rows","targetRows").containsAll(c.keySet())||!(c.get("message") instanceof String m)||m.isBlank()||m.length()>200)throw bad("请填写业务校验说明");
   if(type.equals("PREDECESSOR")){
    var ref=RecordSources.field(schema,c.get("reference"));var group=RecordSources.field(schema,c.get("field"));
    if(!"reference".equals(ref.get("type")) || !"MODEL".equals(config(ref).get("source")) || ref==group || !Set.of("text","select","reference","person","department").contains(group.get("type")))throw bad("请选择前置记录和分组字段");
   }
   else if(type.equals("TABLE_MATCH")){TableMatchConstraint.validate(schema,c);}
   else if(ReferenceIntegrity.rule(c)){ReferenceIntegrity.shape(schema,c);}
   else if(type.equals("RANGE")){var f=fs.get(c.get("field"));if(f==null||!Set.of("number","money").contains(f.get("type"))||!(c.get("min") instanceof Number)||!(c.get("max") instanceof Number)||new BigDecimal(c.get("min").toString()).compareTo(new BigDecimal(c.get("max").toString()))>0)throw bad("数值范围校验配置无效");}
   else if(type.equals("DATE_ORDER")){for(String k:List.of("start","end")){var f=fs.get(c.get(k));if(f==null||!Set.of("date","datetime").contains(f.get("type")))throw bad("日期顺序校验请选择日期或日期时间字段");}if(!Objects.equals(fs.get(c.get("start")).get("type"),fs.get(c.get("end")).get("type")))throw bad("起止字段必须使用相同日期类型");}
   else if(type.equals("TRANSITION")){if(!(c.getOrDefault("actionOnly",false) instanceof Boolean))throw bad("状态动作保护配置无效");var f=fs.get(c.get("field"));if(f==null||!"select".equals(f.get("type")))throw bad("状态规则请选择下拉字段");var opts=(List<?>)f.get("options");if(!opts.contains(c.get("initial")))throw bad("初始状态无效");for(Object rule:ModelWorkspaceSchema.list(c.get("rules"),40)){var r=cast(rule);if(!r.keySet().equals(Set.of("from","to","permission"))||!opts.contains(r.get("from"))||!opts.contains(r.get("to"))||!(r.get("permission") instanceof String p)||!p.matches("action:[a-z][a-z0-9_]{1,39}:execute"))throw bad("状态变更规则无效");}}
   else if(type.equals("ACTOR_MATCH")){var f=fs.get(c.get("field"));if(f==null||!"person".equals(f.get("type"))||!(c.get("overridePermission") instanceof String p)||!p.matches("action:[a-z][a-z0-9_]{1,39}:execute"))throw bad("当前人员校验配置无效");}
   else if(type.equals("REFERENCE_MATCH")){var f=fs.get(c.get("reference"));if(f==null||!"reference".equals(f.get("type"))||!"MODEL".equals(config(f).get("source"))||!fs.containsKey(c.get("target")))throw bad("关联一致性配置无效");ModelWorkspaceSchema.identifier(c.get("source"));}
   else if(type.equals("REFERENCE_FIELDS")){var f=fs.get(c.get("reference"));if(f==null||!"reference".equals(f.get("type"))||!Set.of("MODEL","CRM").contains(config(f).get("source"))||!(c.get("mappings") instanceof Map<?,?> mappings)||mappings.isEmpty()||mappings.size()>30)throw bad("请选择关联记录与 1–30 项一致性映射");for(var e:mappings.entrySet()){ModelWorkspaceSchema.identifier(e.getKey());if(!fs.containsKey(e.getValue()))throw bad("一致性目标字段不存在");}}
   else if(type.equals("CREATION_ACTION")){if(!(c.get("actions") instanceof List<?> actions)||actions.isEmpty()||actions.size()>8||!(c.getOrDefault("hookOnly",false) instanceof Boolean))throw bad("请选择允许创建记录的业务动作");for(Object action:actions)ModelWorkspaceSchema.identifier(action);}
   else if(type.equals("UNIQUE")){if(!uniqueIds.add(ModelWorkspaceSchema.identifier(c.get("id"))))throw bad("唯一键标识不能重复");if(!(c.get("fields") instanceof List<?> keys)||keys.isEmpty()||keys.size()>4||new HashSet<>(keys).size()!=keys.size())throw bad("唯一键请选择 1–4 个不重复字段");for(Object key:keys){var f=fs.get(key);if(f==null||!Set.of("text","select","person","department","reference","date","number").contains(f.get("type")))throw bad("唯一键请选择普通字段或单选关联字段");}}
   else if(type.equals("IMMUTABLE_AFTER")){var f=fs.get(c.get("field"));if(f==null||!"select".equals(f.get("type"))||!(c.get("values") instanceof List<?> states)||states.isEmpty()||!((List<?>)f.get("options")).containsAll(states))throw bad("锁定状态无效");if(!(c.getOrDefault("except",List.of()) instanceof List<?> except)||except.size()>5||except.contains(c.get("field"))||!fs.keySet().containsAll(except))throw bad("锁定后可修改字段无效");}
   else if(type.equals("FIELD_COMPARE")){if(!fs.containsKey(c.get("left"))||!fs.containsKey(c.get("right"))||!Set.of("EQ","NE","LE","GE").contains(c.get("op")))throw bad("字段比较配置无效");if(c.containsKey("when")){var w=cast(c.get("when"));if(!w.keySet().equals(Set.of("field","value"))||!fs.containsKey(w.get("field")))throw bad("比较启用条件无效");}}
   else if(type.equals("FORMAT")){var f=fs.get(c.get("field"));if(f==null||!"text".equals(f.get("type"))||!Set.of("PERIOD","YEAR","MONTH_OR_QUARTER").contains(Objects.toString(c.get("format"),"")))throw bad("格式校验配置无效");}
   else throw bad("不支持的业务校验类型");
  }
 }
 public static List<Map<String,Object>> uniqueRules(Map<String,Object> schema){
  var result=new ArrayList<Map<String,Object>>();
  for(Object raw:(List<?>)schema.getOrDefault("constraints",List.of())){var c=cast(raw);if(!"UNIQUE".equals(c.get("type")))continue;
   var defs=((List<?>)c.get("fields")).stream().map(k->{var f=fields(schema).stream().filter(x->k.equals(x.get("key"))).findFirst().orElseThrow();return Map.of("key",k,"type",f.get("type"),"config",f.getOrDefault("config",Map.of()));}).toList();
   result.add(Map.of("id",c.get("id"),"fields",defs));
  }result.sort(Comparator.comparing(x->x.get("id").toString()));return result;
 }
 public static boolean locked(Map<String,Object> schema,Map<String,Object> data){
  for(Object raw:(List<?>)schema.getOrDefault("constraints",List.of())){var c=cast(raw);if("IMMUTABLE_AFTER".equals(c.get("type"))&&((List<?>)c.get("values")).contains(data.get(c.get("field"))))return true;}return false;
 }
 public static void enforce(Map<String,Object> schema,Map<String,Object> data,boolean draft){
  if(!(schema.get("constraints") instanceof List<?> list))return;
  for(Object raw:list){var c=cast(raw);boolean valid=true;if(c.get("when") instanceof Map<?,?> w&&!equivalent(data.get(w.get("field")),w.get("value")))continue;
   if("TABLE_MATCH".equals(c.get("type")))TableMatchConstraint.enforce(c,data,draft);
   if("FIELD_COMPARE".equals(c.get("type"))){Object a=data.get(c.get("left")),b=data.get(c.get("right"));if(a==null||b==null){if(draft)continue;valid=false;}else if("EQ".equals(c.get("op")))valid=ModelValueService.sameReferenceValue(a,b);else if("NE".equals(c.get("op")))valid=!ModelValueService.sameReferenceValue(a,b);else if(a instanceof Number&&b instanceof Number){int cmp=new BigDecimal(a.toString()).compareTo(new BigDecimal(b.toString()));valid="LE".equals(c.get("op"))?cmp<=0:cmp>=0;}else valid=false;}
   if("RANGE".equals(c.get("type"))&&data.get(c.get("field")) instanceof Number n){var v=new BigDecimal(n.toString());valid=v.compareTo(new BigDecimal(c.get("min").toString()))>=0&&v.compareTo(new BigDecimal(c.get("max").toString()))<=0;}
   if("DATE_ORDER".equals(c.get("type"))&&data.get(c.get("start")) instanceof String start&&data.get(c.get("end")) instanceof String end){try{valid=start.contains("T")?java.time.LocalDateTime.parse(start).compareTo(java.time.LocalDateTime.parse(end))<=0:java.time.LocalDate.parse(start).compareTo(java.time.LocalDate.parse(end))<=0;}catch(java.time.DateTimeException ex){valid=false;}}
   if("FORMAT".equals(c.get("type"))&&data.get(c.get("field")) instanceof String text){try{if("MONTH_OR_QUARTER".equals(c.get("format"))&&text.matches("[0-9]{4}-Q[1-4]")){java.time.Year.parse(text.substring(0,4));}else if(Set.of("PERIOD","MONTH_OR_QUARTER").contains(c.get("format"))){if(!text.matches("[0-9]{4}-[0-9]{2}"))throw new IllegalArgumentException();java.time.YearMonth.parse(text);}else{if(!text.matches("[0-9]{4}"))throw new IllegalArgumentException();java.time.Year.parse(text);}}catch(Exception e){valid=false;}}
   if(!valid)throw bad((String)c.get("message"));
  }
 }
}
