package com.xinhuachao.platform.models;
import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;
/** Scanner is a bounded input aid, never an action or permission bypass. */
public final class ScanConfiguration {
 private ScanConfiguration(){}
 public static void validate(Map<String,Object> field){
  if(!field.containsKey("scan"))return;
  if(!"text".equals(field.get("type"))||!(field.get("scan") instanceof Map<?,?>))throw bad("扫码仅可配置在单行文本字段上");
  var c=cast(field.get("scan"));
  if(!c.keySet().containsAll(Set.of("formats","mode"))||!Set.of("formats","mode","key","prefix").containsAll(c.keySet()))throw bad("扫码配置包含不支持的选项");
  if(!(c.get("formats") instanceof List<?> formats)||formats.isEmpty()||formats.size()>9||new HashSet<>(formats).size()!=formats.size()||!Set.of("QR_CODE","CODE_128","CODE_39","EAN_13","EAN_8","DATA_MATRIX","ITF","UPC_A","UPC_E").containsAll(formats))throw bad("请选择支持的扫码码制，不可重复");
  if(!Set.of("TEXT","JSON","URL_PARAM").contains(Objects.toString(c.get("mode"),"")))throw bad("扫码解析方式无效");
  if(!"TEXT".equals(c.get("mode"))&&(!(c.get("key") instanceof String key)||!key.matches("[a-zA-Z][a-zA-Z0-9_.-]{0,63}")||Set.of("constructor","prototype","__proto__").contains(key)))throw bad("请填写有效的标签字段或参数名");
  if("TEXT".equals(c.get("mode"))&&c.containsKey("key"))throw bad("原文扫码不支持字段参数");
  if(c.containsKey("prefix")&&(!(c.get("prefix") instanceof String prefix)||prefix.length()>40||prefix.chars().anyMatch(ch->ch<32||ch==127)))throw bad("扫码前缀最多 40 字，不能含控制字符");
 }
}
