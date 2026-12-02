package com.xinhuachao.platform.collaboration;

import java.util.*;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Display and deadline settings for an existing, independently authorized model view. */
public final class PortalRecordOptions {
 private PortalRecordOptions(){}
 static String crmTab(Map<String,Object> widget){
  String mode=Objects.toString(widget.get("mode"),"");
  return mode.isBlank()?"all":mode;
 }
 public static Map<String,Object> validate(Object raw,Map<String,Object> schema){
  var input=map(raw);if(!Set.of("fields","statusField","dueField","completedField","closedValues","overdueOnly","dueWithinDays","dataScope","personField","monthField","progressField").containsAll(input.keySet()))throw bad("台账展示配置无效");
  Object scope=input.getOrDefault("dataScope","AUTHORIZED");if(!Set.of("AUTHORIZED","SELF").contains(scope))throw bad("台账数据范围无效");
  var fields=ModelSchema.fields(schema);var out=new LinkedHashMap<String,Object>();var selected=new ArrayList<String>();
  for(Object key:list(input.getOrDefault("fields",List.of()),4)){field(fields,key,Set.of("text","textarea","number","money","date","datetime","select","person","department","reference","boolean"));if(selected.contains(key))throw bad("摘要字段不能重复");selected.add(key.toString());}out.put("fields",selected);
  for(String key:List.of("statusField","dueField","completedField")){Object value=input.getOrDefault(key,"");if(!(value instanceof String text)||text.length()>40)throw bad("台账展示字段无效");if(!text.isBlank())field(fields,text,key.equals("statusField")?Set.of("text","select"):Set.of("date"));out.put(key,text);}
  for(String key:List.of("monthField","progressField")){
   String value=Objects.toString(input.getOrDefault(key,""),"");
   if(!value.isBlank()){field(fields,value,key.equals("monthField")?Set.of("text","select"):Set.of("number","computed"));out.put(key,value);}
  }
  out.put("dataScope",scope);Object person=input.getOrDefault("personField","");if(!(person instanceof String))throw bad("请选择业务归属人员字段");if(!person.equals("")&&!person.equals("@owner"))field(fields,person,Set.of("person"));if(scope.equals("SELF")&&person.equals(""))throw bad("仅本人数据须选择归属人员字段");out.put("personField",person);
  var closed=new ArrayList<String>();for(Object value:list(input.getOrDefault("closedValues",List.of()),20)){if(!(value instanceof String text)||text.isBlank()||text.length()>100||closed.contains(text))throw bad("完成状态无效");closed.add(text);}out.put("closedValues",closed);
  Object overdue=input.getOrDefault("overdueOnly",false);if(!(overdue instanceof Boolean))throw bad("延期筛选无效");out.put("overdueOnly",overdue);
  Object days=input.getOrDefault("dueWithinDays",0);if(!(days instanceof Number n)||n.doubleValue()!=n.intValue()||n.intValue()<0||n.intValue()>365)throw bad("到期天数须为 0–365 的整数");out.put("dueWithinDays",((Number)days).intValue());if(Boolean.TRUE.equals(overdue)&&((Number)days).intValue()>0)throw bad("逾期与即将到期请分别配置组件");
  if((Boolean.TRUE.equals(overdue)||((Number)days).intValue()>0)&&(out.get("dueField").equals("")||out.get("completedField").equals("")&&closed.isEmpty()))throw bad("延期提醒须配置截止日期和完成日期或完成状态");
  if(!closed.isEmpty()&&out.get("statusField").equals(""))throw bad("完成状态须绑定状态字段");return out;
 }
 private static void field(List<Map<String,Object>> fields,Object key,Set<String> types){if(!(key instanceof String)||fields.stream().noneMatch(f->key.equals(f.get("key"))&&types.contains(f.get("type"))))throw bad("台账展示字段已失效或类型不适用");}
}
