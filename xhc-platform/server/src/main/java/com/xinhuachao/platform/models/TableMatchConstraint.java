package com.xinhuachao.platform.models;

import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Match editable detail rows to an authoritative detail table by a stable key, never row position. */
final class TableMatchConstraint {
 private TableMatchConstraint() {}
 static Map<String,Map<String,Object>> columns(Map<String,Object> schema,Object key) {
  var table=fields(schema).stream().filter(f->Objects.equals(f.get("key"),key)&&"subtable".equals(f.get("type"))).findFirst().orElseThrow(()->bad("明细核对请选择两张明细表"));
  var result=new LinkedHashMap<String,Map<String,Object>>();
  for(Object f:(List<?>)config(table).get("fields")){var column=cast(f);result.put((String)column.get("key"),column);}return result;
 }
 static void validate(Map<String,Object> schema,Map<String,Object> rule) {
  var rows=columns(schema,rule.get("rows"));var basis=columns(schema,rule.get("targetRows"));
  Object key=rule.get("field");
  if(!rows.containsKey(key)||!basis.containsKey(key)||!"text".equals(rows.get(key).get("type"))||!"text".equals(basis.get(key).get("type")))throw bad("明细核对行标识须选择两表同名文本字段");
  if(!(rule.get("mappings") instanceof Map<?,?> mappings)||mappings.isEmpty()||mappings.size()>12)throw bad("请选择 1–12 项受保护的明细列");
  for(var entry:mappings.entrySet()){var a=rows.get(entry.getKey());var b=basis.get(entry.getValue());if(a==null||b==null||!Objects.equals(a.get("type"),b.get("type")))throw bad("明细核对列类型必须一致");}
  if(rule.containsKey("when")){var when=cast(rule.get("when"));if(!when.keySet().equals(Set.of("field","value"))||fields(schema).stream().noneMatch(f->Objects.equals(f.get("key"),when.get("field"))))throw bad("明细核对启用条件无效");}
 }
 static Map<String,Map<String,Object>> index(Object value,String key,String message) {
  var result=new LinkedHashMap<String,Map<String,Object>>();if(value==null)return result;
  if(!(value instanceof List<?> rows)||rows.size()>200)throw bad(message);
  for(Object raw:rows){if(!(raw instanceof Map<?,?>))throw bad(message);var row=cast(raw);Object id=row.get(key);if(!(id instanceof String text)||text.isBlank()||result.putIfAbsent(text.trim(),row)!=null)throw bad(message);}return result;
 }
 static void enforce(Map<String,Object> rule,Map<String,Object> data,boolean draft) {
  String message=(String)rule.get("message"),key=(String)rule.get("field");
  var rows=index(data.get(rule.get("rows")),key,message);var basis=index(data.get(rule.get("targetRows")),key,message);
  if(!draft&&(basis.isEmpty()||!rows.keySet().equals(basis.keySet())))throw bad(message);
  for(var row:rows.entrySet()){var expected=basis.get(row.getKey());if(expected==null)throw bad(message);for(var mapping:cast(rule.get("mappings")).entrySet())if(!ModelValueService.sameReferenceValue(row.getValue().get(mapping.getKey()),expected.get(mapping.getValue())))throw bad(message);}
 }
}
