package com.xinhuachao.platform.collaboration;

import java.util.*;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;
import com.xinhuachao.platform.crm.*;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Bounded declarative analytics. No SQL, executable expressions or external URLs. */
@Component
public class PortalAnalyticsSchema {
 public static final Set<String> TYPES=Set.of("kpi","trend","ranking","composition","targets","risks");
 public static final Set<String> NUMBERS=Set.of("number","money","computed");
 public static final Set<String> DIMENSIONS=Set.of("text","select","boolean","person","department","reference");
 final CollaborationSupport s;final CrmService crm;final CrmCatalog catalog;
 public PortalAnalyticsSchema(CollaborationSupport s,CrmService crm,CrmCatalog catalog){this.s=s;this.crm=crm;this.catalog=catalog;}
 void keys(Map<String,Object> m,String...keys){if(!Set.of(keys).containsAll(m.keySet()))throw bad("分析组件包含未登记的配置");}
 String choice(Object v,Set<String> options){String t=s.text(v,40,false);if(!options.contains(t))throw bad("分析选项无效");return t;}
 Object decimal(Object v){if(v==null||"".equals(v))return null;try{var n=new BigDecimal(v.toString());if(n.abs().compareTo(new BigDecimal("1000000000000000"))>0||n.scale()>6)throw new IllegalArgumentException();return n;}catch(Exception e){throw bad("目标或阈值须为有效数值，最多 6 位小数");}}
 public Map<String,Object> validate(Object raw,String type){
  var a=map(raw);keys(a,"metrics","dimension","chart","accent","stageOrder","kpiLayout");var out=new LinkedHashMap<String,Object>();
  String dim=s.text(a.getOrDefault("dimension","@status"),40,false);out.put("dimension",dim);
  out.put("chart",choice(a.getOrDefault("chart","line"),Set.of("line","area","bar","donut","pie","stages","segmented")));
  out.put("kpiLayout",choice(a.getOrDefault("kpiLayout","cards"),Set.of("cards","rows","overview","briefing")));
  var stages=new ArrayList<String>();for(Object v:list(a.getOrDefault("stageOrder",List.of()),8)){String label=s.text(v,100,false);if(stages.contains(label)||label.equals("__other"))throw bad("阶段名称不可重复或使用保留值");stages.add(label);}
  if(out.get("chart").equals("stages")&&(!type.equals("composition")||stages.isEmpty()))throw bad("阶段图须用于构成分析并配置1–8个阶段");out.put("stageOrder",stages);
  if(Set.of("donut","pie","segmented").contains(out.get("chart"))&&!type.equals("composition"))throw bad("环形或饼图仅适用于构成分析");
  String color=s.text(a.getOrDefault("accent","#3563e9"),7,false);if(!color.matches("#[0-9a-fA-F]{6}"))throw bad("图表颜色无效");out.put("accent",color);
  var metrics=new ArrayList<Map<String,Object>>();var ids=new HashSet<String>();
  for(Object item:list(a.get("metrics"),8)){
   var m=map(item);keys(m,"icon","calculation","id","label","domain","sourceType","sourceId","schemaVersion","versionScope","filters","formulaNote","scopePersonField","scopeDepartmentField","scopeNote","scopeMode","aggregation","valueField","secondField","dateField","timeMode","snapshotMode","snapshotGroupField","statuses","currency","unit","precision","target","warning","direction","description");var v=new LinkedHashMap<String,Object>();
   String id=s.text(m.get("id"),50,false);if(!id.matches("[a-zA-Z0-9_-]+")||!ids.add(id))throw bad("指标标识重复或无效");v.put("id",id);
   if(m.containsKey("icon"))v.put("icon",choice(m.get("icon"),new HashSet<>(com.xinhuachao.platform.identity.PortalPages.ICONS)));
   v.put("label",s.text(m.get("label"),60,false));v.put("description",s.text(m.getOrDefault("description",""),400,true));v.put("domain",choice(m.getOrDefault("domain","sales"),Set.of("sales","customers","procurement","warehouse","finance","cost","profit","salary","assets","performance","hr","research")));
   String source=choice(m.getOrDefault("sourceType","pending"),Set.of("pending","crm","model","calculated"));v.put("sourceType",source);if(source.equals("calculated"))v.put("calculation",PortalMetricCalculation.normalize(m.get("calculation")));String sourceId=s.text(m.getOrDefault("sourceId",""),100,true);v.put("sourceId",sourceId);
   int version=s.number(m.getOrDefault("schemaVersion",0),0,Integer.MAX_VALUE);v.put("schemaVersion",version);
   String versionScope=choice(m.getOrDefault("versionScope","exact"),Set.of("exact","compatible"));v.put("versionScope",versionScope);
   if(versionScope.equals("compatible")&&(!source.equals("model")||version>50))throw bad("合并版本仅支持最多 50 个发布版本的建模台账");
   var filters=new ArrayList<Map<String,Object>>();var filterFields=new HashSet<String>();
   for(Object filter:list(m.getOrDefault("filters",List.of()),8)){var f=map(filter);keys(f,"field","value");String key=s.text(f.get("field"),40,false);if(!key.matches("[a-z][a-z0-9_]{0,39}")||!filterFields.add(key)||!(f.get("value") instanceof String value)||value.isBlank()||value.length()>200)throw bad("统计筛选须选择不重复字段并填写匹配值");filters.add(Map.of("field",key,"value",value));}
   if(!filters.isEmpty()&&!source.equals("model"))throw bad("业务字段筛选仅支持建模台账");v.put("filters",filters);
   v.put("formulaNote",s.text(m.getOrDefault("formulaNote",""),160,true));
   for(String key:List.of("scopePersonField","scopeDepartmentField"))v.put(key,s.text(m.getOrDefault(key,""),40,true));v.put("scopeNote",s.text(m.getOrDefault("scopeNote",""),160,true));
   if(m.containsKey("scopeMode"))v.put("scopeMode",choice(m.get("scopeMode"),Set.of("authorized","currentUser")));
   if("currentUser".equals(v.get("scopeMode"))&&Objects.toString(v.get("scopePersonField"),"").isBlank())throw bad("本人指标必须选择人员归属字段");
   String ag=choice(m.getOrDefault("aggregation","sum"),Set.of("count","sum","avg","ratio","difference","margin","durationDays","onTimeRate"));v.put("aggregation",ag);boolean datePair=Set.of("durationDays","onTimeRate").contains(ag);
   for(String key:List.of("valueField","secondField"))v.put(key,s.text(m.getOrDefault(key,""),40,true));
   String date=s.text(m.getOrDefault("dateField","@created"),40,false);v.put("dateField",date);v.put("timeMode",choice(m.getOrDefault("timeMode","period"),Set.of("period","snapshot")));
   String snapshotMode=choice(m.getOrDefault("snapshotMode","all"),Set.of("all","latest","batch"));v.put("snapshotMode",snapshotMode);
   String snapshotGroup=s.text(m.getOrDefault("snapshotGroupField",""),40,true);v.put("snapshotGroupField",snapshotGroup);
   if(!snapshotMode.equals("all")&&(!source.equals("model")||!v.get("timeMode").equals("snapshot")))throw bad("最新快照仅适用于建模台账的快照口径");
   var statuses=new ArrayList<String>();for(Object status:list(m.getOrDefault("statuses",List.of()),20))statuses.add(s.text(status,40,false));v.put("statuses",statuses);
   v.put("currency",choice(m.getOrDefault("currency","CNY"),Set.of("CNY","USD","EUR","HKD")));v.put("unit",s.text(m.getOrDefault("unit","元"),10,false));v.put("precision",s.number(m.getOrDefault("precision",2),0,4));
   v.put("target",decimal(m.get("target")));v.put("warning",decimal(m.get("warning")));v.put("direction",choice(m.getOrDefault("direction","higher"),Set.of("higher","lower")));
   if(v.get("target") instanceof BigDecimal n&&n.signum()<=0)throw bad("目标值必须大于零");
   if(Set.of("crm","model").contains(source)){
    var fields=fields(source,sourceId,version);
    String sp=(String)v.get("scopePersonField"),sd=(String)v.get("scopeDepartmentField");if(!sp.isBlank()&&!sp.equals("@owner"))field(fields,sp,Set.of("person"));if(!sd.isBlank())field(fields,sd,Set.of("department"));
    for(var filter:filters)field(fields,(String)filter.get("field"),Set.of("text","select","boolean","person","department","reference"));
    if(!ag.equals("count"))field(fields,(String)v.get("valueField"),datePair?Set.of("date"):NUMBERS);
    if(datePair||Set.of("ratio","difference","margin").contains(ag))field(fields,(String)v.get("secondField"),datePair?Set.of("date"):NUMBERS);
    if(date.startsWith("@month.")&&source.equals("model"))field(fields,date.substring(7),Set.of("text","select"));else if(!date.equals("@created"))field(fields,date,Set.of("date"));
    if(snapshotMode.equals("latest"))field(fields,snapshotGroup,DIMENSIONS);if(snapshotMode.equals("batch")&&date.equals("@created"))throw bad("最新整批快照须使用业务日期字段");
    if(Set.of("ranking","composition").contains(type)&&!Set.of("@status","@owner").contains(dim)){
     if(dim.startsWith("@age."))field(fields,dim.substring(5),Set.of("date"));else field(fields,dim,DIMENSIONS);
    }
    if(!statuses.isEmpty()&&!(source.equals("crm")?catalog.states(sourceId):List.of("DRAFT","PENDING","APPROVED","RETURNED","REJECTED","WITHDRAWN","TERMINATED")).containsAll(statuses))throw bad("数据源状态筛选无效");
    if(type.equals("trend")&&v.get("timeMode").equals("snapshot"))throw bad("当前快照不能绘制历史趋势，请使用有日期的期间台账");
   }
   if(out.get("chart").equals("stages")&&!ag.equals("count"))throw bad("业务阶段图使用记录数量统计，请选择计数");
   metrics.add(v);
  }
  if(metrics.isEmpty()||Set.of("ranking","composition").contains(type)&&metrics.size()!=1)throw bad("请选择指标，排行与构成每图使用一个指标");
  if(type.equals("trend")&&metrics.size()>1){
   if(metrics.size()>3||metrics.stream().anyMatch(m->!Set.of("model","crm").contains(m.get("sourceType"))||!m.get("unit").equals(metrics.getFirst().get("unit"))||!m.get("currency").equals(metrics.getFirst().get("currency"))))throw bad("对比趋势支持最多三个同单位、同币种的业务指标");
  }
  PortalMetricCalculation.validate(metrics,type);out.put("metrics",metrics);return out;
 }
 public List<Map<String,Object>> fields(String type,String id,int version){
  if(type.equals("crm"))return crm.fields(id);
  if(id.isBlank()||version<1)throw bad("请选择已发布台账及版本");
  return ModelSchema.fields(s.models.parse(s.models.release(id,version).get("schema_json")));
 }
 public Map<String,Object> field(List<Map<String,Object>> fields,String key,Set<String> types){return fields.stream().filter(f->key.equals(f.get("key"))&&types.contains(f.get("type"))).findFirst().orElseThrow(()->bad("字段已失效或不适用此统计方式，请重新绑定"));}
}
