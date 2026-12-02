package com.xinhuachao.platform.models;
import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;
/** Opt-in input conveniences; never changes write rights or posting semantics. */
public final class DetailEditing {
 private DetailEditing(){}
 public static void validate(Map<String,Object> config){
  if(!config.containsKey("editing"))return;
  if(!(config.get("editing") instanceof Map<?,?>))throw bad("明细录入设置无效");
  var e=cast(config.get("editing"));if(!Set.of("copyRows","pasteRows","bulkDelete","freezeFirstColumn","totals","continuousScan").containsAll(e.keySet()))throw bad("明细录入设置包含未知选项");
  for(String k:List.of("copyRows","pasteRows","bulkDelete","freezeFirstColumn","totals"))if(e.containsKey(k)&&!(e.get(k) instanceof Boolean))throw bad("明细录入开关无效");
  if(config.containsKey("selectionField")&&(Boolean.TRUE.equals(e.get("copyRows"))||Boolean.TRUE.equals(e.get("pasteRows"))||e.containsKey("continuousScan")))throw bad("选项生成明细不能同时启用复制、粘贴或连续扫码");
  if(!e.containsKey("continuousScan"))return;
  if(!(e.get("continuousScan") instanceof Map<?,?>))throw bad("连续扫码设置无效");var scan=cast(e.get("continuousScan"));
  if(!scan.keySet().containsAll(Set.of("codeField","duplicate","feedback"))||!Set.of("codeField","quantityField","duplicate","feedback").containsAll(scan.keySet())||!Set.of("ADD","ACCUMULATE","REJECT").contains(scan.get("duplicate"))||!(scan.get("feedback") instanceof Boolean))throw bad("连续扫码设置无效");
  var fields=((List<?>)config.get("fields")).stream().map(ModelSchema::cast).toList();
  if(fields.stream().noneMatch(f->Objects.equals(f.get("key"),scan.get("codeField"))&&"text".equals(f.get("type"))&&f.containsKey("scan")&&!f.containsKey("calculation")&&!Boolean.TRUE.equals(f.get("readOnly"))))throw bad("连续扫码需选择允许扫码的可编辑文本列");
  if(scan.containsKey("quantityField")&&fields.stream().noneMatch(f->Objects.equals(f.get("key"),scan.get("quantityField"))&&"number".equals(f.get("type"))&&!f.containsKey("calculation")&&!Boolean.TRUE.equals(f.get("readOnly"))))throw bad("累计数量需选择可编辑数字列");
  if("ACCUMULATE".equals(scan.get("duplicate"))&&!scan.containsKey("quantityField"))throw bad("重复码累计必须设置数量列");
 }
}
