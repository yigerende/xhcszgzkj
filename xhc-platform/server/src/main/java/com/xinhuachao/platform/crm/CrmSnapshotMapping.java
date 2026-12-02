package com.xinhuachao.platform.crm;

import java.util.*;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** CRM adapter for versioned model forms. Values are frozen, never live lookups. */
public final class CrmSnapshotMapping {
 private CrmSnapshotMapping(){}
 public static final List<String> KINDS=List.of("quotes","samples","contracts","orders","invoices","registrations");
 public static Map<String,Object> field(String key,String label,String type){return new LinkedHashMap<>(Map.of("key",key,"label",label,"type",type,"required",key.equals("title"),"width",Set.of("subtable","attachment","textarea").contains(type)?3:1,"options",List.of()));}
 public static Map<String,Object> projected(Map<String,Object> f){
  String type=(String)f.get("type");var result=field((String)f.get("key"),(String)f.get("label"),switch(type){case "computed"->"number";case "files"->"attachment";case "items"->"subtable";case "select","reference","text","textarea"->"textarea";default->type;});
  result.put("required",false);if(type.equals("items"))result.put("config",Map.of("fields",List.of(field("product","产品 ID","text"),field("label","产品名称","text"),field("quantity","数量","number"),field("price","单价（未税）","money"),field("discount","折扣 %","number"),field("tax","税率 %","number"),field("total","含税行金额","money"))));
  return result;
 }
 public static Map<String,Object> schema(CrmCatalog catalog){
  var fs=new LinkedHashMap<String,Map<String,Object>>();
  for(var spec:List.of(new String[]{"title","业务名称","text"},new String[]{"kind","业务类型","text"},new String[]{"customer","客户名称","text"},new String[]{"amount","申请金额","money"},new String[]{"currency","币种","text"},new String[]{"summary","业务说明","textarea"},new String[]{"source_number","来源单据号","text"},new String[]{"source_version","来源版本","number"},new String[]{"source_owner","单据负责人","text"},new String[]{"source_status","提交前状态","text"}))fs.put(spec[0],field(spec[0],spec[1],spec[2]));
  for(String kind:KINDS)for(var f:catalog.fields(kind)){String key=(String)f.get("key");if(key.equals("title"))key="invoice_title";if(!fs.containsKey(key)){var projected=projected(f);projected.put("key",key);fs.put(key,projected);}}
  return validate(Map.of("titleField","title","columns",3,"fields",new ArrayList<>(fs.values()),"presentation",Map.of("columns",3,"horizontalPadding",32,"mobileHorizontalPadding",16,"density","comfortable","rules",List.of())));
 }
 public static Map<String,Object> mappings(CrmService s,String kind,Map<String,Object> schema){
  var result=new LinkedHashMap<String,Object>();var keys=fields(schema).stream().map(f->f.get("key")).toList();
  for(var f:s.fields(kind)){String from=(String)f.get("key"),to=from.equals("title")?"invoice_title":from;if(keys.contains(to))result.put(to,from);}
  var configured=cast(s.config("trade").getOrDefault("snapshotMappings",Map.of()));if(configured.containsKey(kind))result.putAll(cast(configured.get(kind)));return result;
 }
 public static Map<String,Object> project(CrmService s,String kind,Map<String,Object> source,String actor){
  var visible=cast(s.view(source,actor).get("data"));var raw=s.parse(source.get("data_json"));
  if(!visible.keySet().containsAll(raw.keySet()))throw bad("完整审批需要有权查看全部源单字段，请补齐当前交易的字段权限");
  var values=new LinkedHashMap<>(raw);
  for(var f:s.fields(kind))if("reference".equals(f.get("type"))&&raw.get(f.get("key"))!=null){var linked=s.record((String)f.get("ref"),CrmService.uuid(raw.get(f.get("key"))),actor,false,false);values.put((String)f.get("key"),linked.get("name")+" ["+linked.get("id")+"]");}
  return values;
 }
 public static void validateMappings(CrmService s,String kind,Map<String,Object> mappings,Map<String,Object> schema){
  if(mappings.size()>40)throw bad("审批快照最多映射 40 个字段");var sources=new HashMap<String,Map<String,Object>>();s.fields(kind).forEach(f->sources.put((String)f.get("key"),f));
  var targets=new HashMap<String,Map<String,Object>>();fields(schema).forEach(f->targets.put((String)f.get("key"),f));
  for(var e:mappings.entrySet()){
   var from=sources.get(e.getValue());var to=targets.get(e.getKey());if(from==null||to==null||to.containsKey("calculation")||Set.of("title","kind","customer","summary","source_number","source_version","source_owner","source_status").contains(e.getKey()))throw bad("快照映射的来源或目标字段无效");
   String type=(String)projected(from).get("type"),target=(String)to.get("type");if(!type.equals(target)&&!(type.equals("textarea")&&target.equals("text"))&&!(type.equals("number")&&target.equals("money")))throw bad("审批映射字段类型不兼容");
   if(type.equals("subtable")&&!config(projected(from)).equals(config(to)))throw bad("产品明细须保留产品、数量、单价、折扣、税率与行金额字段");
   String permission=s.catalog.fieldPermission(from,"read");if(permission!=null&&!s.db.sql("SELECT EXISTS(SELECT 1 FROM model_field_policy WHERE model_id='crm_approval' AND field_key=:f AND read_resource=:p)").param("f",e.getKey()).param("p",permission).query(Boolean.class).single())throw bad("敏感来源字段的快照目标须设置相同读取权限");
  }
  for(var f:s.fields(kind))if(!mappings.containsValue(f.get("key")))throw bad("完整审批缺少字段映射："+f.get("label")+"。请在建模中添加字段并配置快照映射");
 }
}
