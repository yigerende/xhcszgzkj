package com.xinhuachao.platform.collaboration;

import java.util.*;
import java.time.*;
import java.time.temporal.ChronoUnit;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import com.xinhuachao.platform.crm.*;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Aggregates in PostgreSQL over the same current record and field authorization as ledgers. */
@Service
public class PortalAnalytics {
 final CollaborationSupport s;final PortalAnalyticsSchema schema;final ModelAccessService access;final CrmService crm;final CrmCatalog catalog;final PortalSubjectScope subjects;
 public PortalAnalytics(CollaborationSupport s,PortalAnalyticsSchema schema,ModelAccessService access,CrmService crm,CrmCatalog catalog,PortalSubjectScope subjects){this.s=s;this.schema=schema;this.access=access;this.crm=crm;this.catalog=catalog;this.subjects=subjects;}
 void denied(){throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有指标依赖字段的查看权限");}
 Set<String> dependencies(Map<String,Object> m,String dimension){var keys=new HashSet<String>();if(!m.get("aggregation").equals("count"))keys.add((String)m.get("valueField"));if(Set.of("ratio","difference","margin","durationDays","onTimeRate").contains(m.get("aggregation")))keys.add((String)m.get("secondField"));if(!m.get("timeMode").equals("snapshot")||Set.of("latest","batch").contains(m.getOrDefault("snapshotMode","all")))keys.add((String)m.get("dateField"));if("latest".equals(m.get("snapshotMode")))keys.add((String)m.get("snapshotGroupField"));for(Object filter:list(m.getOrDefault("filters",List.of()),8))keys.add((String)map(filter).get("field"));if(dimension!=null)keys.add(dimension.startsWith("@age.")?dimension.substring(5):dimension);String dateField=(String)m.get("dateField");if(dateField.startsWith("@month."))keys.add(dateField.substring(7));keys.removeIf(k->k.startsWith("@")||k.isBlank());return keys;}
 List<Integer> compatibleVersions(String model,int pinned,String actor,Set<String> keys){
  if(pinned>50)throw bad("合并版本最多支持 50 个发布版本");
  var expected=schema.fields("model",model,pinned);var versions=new ArrayList<Integer>();
  for(int v=1;v<=pinned;v++){
   var actual=schema.fields("model",model,v);boolean compatible=true;
   for(String key:keys){var f=expected.stream().filter(x->key.equals(x.get("key"))).findFirst().orElseThrow(()->bad("统计依赖字段已变化"));var old=actual.stream().filter(x->key.equals(x.get("key"))).findFirst();
    if(old.isEmpty()||!Objects.equals(f.get("type"),old.get().get("type"))||"reference".equals(f.get("type"))&&!Objects.equals(f.get("config"),old.get().get("config"))){compatible=false;break;}}
   if(compatible){modelFields(model,v,actor,keys);versions.add(v);}
  }return versions;
 }
 void modelFields(String id,int version,String actor,Set<String> keys){
  var rules=access.fields(id,actor);for(String key:keys)if("HIDDEN".equals(rules.get(key)))denied();
  // Aggregation cannot bypass a conditional/static hidden field in the frozen model presentation.
  var def=s.models.parse(s.models.release(id,version).get("schema_json"));
  if(def.get("presentation") instanceof Map<?,?> p){var presentation=map(p);if(presentation.get("fields") instanceof Map<?,?> overrides)for(String key:keys)if(overrides.get(key) instanceof Map<?,?> f&&"HIDDEN".equals(f.get("mode")))denied();
   for(Object raw:list(presentation.getOrDefault("rules",List.of()),60))for(Object effect:list(map(raw).get("effects"),12)){var e=map(effect);if("HIDDEN".equals(e.get("type"))&&keys.contains(e.get("field")))denied();}
  }
 }
 public Map<String,Object> metadata(String type,String id,int version,String actor){
  if(type.equals("model")){s.require(actor,"records:read","model:"+id+":read");if(version==0)version=ModelService.integer(s.models.model(id,false),"published_version");}
  else if(type.equals("crm"))crm.allow(id,actor,"read");else throw bad("数据源类型无效");
  var fields=schema.fields(type,id,version);var visible=new ArrayList<Map<String,Object>>();
  for(var field:fields){try{checkFields(type,id,version,actor,Set.of((String)field.get("key")));visible.add(Map.of("key",field.get("key"),"label",field.get("label"),"type",field.get("type"),"options",field.getOrDefault("options",List.of())));}catch(ResponseStatusException e){if(e.getStatusCode()!=HttpStatus.FORBIDDEN)throw e;}}
  return Map.of("fields",visible,"schemaVersion",version,"statuses",type.equals("crm")?catalog.states(id):List.of("DRAFT","PENDING","APPROVED","RETURNED","REJECTED","WITHDRAWN","TERMINATED"));
 }
 void checkFields(String type,String id,int version,String actor,Set<String> keys){
  if(type.equals("model")){modelFields(id,version,actor,keys);return;}
  var fields=crm.fields(id);var grants=s.policy.permissions(actor);
  for(String key:keys){var f=fields.stream().filter(x->key.equals(x.get("key"))).findFirst().orElseThrow(()->bad("指标字段已失效"));String permission=catalog.fieldPermission(f,"read");if(permission!=null&&!grants.contains(permission)||("computed".equals(f.get("type"))||Set.of("amount","received").contains(key))&&!grants.contains("crm:financial:read"))denied();}
 }
 String numeric(String param){return "CASE WHEN jsonb_typeof(r.data->:"+param+")='number' THEN (r.data->>:"+param+")::numeric END";}
 String aggregate(String ag,String where){String a="sum(a)"+where,b="sum(b)"+where;return switch(ag){case "count"->"count(*)"+where;case "avg","durationDays"->"avg(a)"+where;case "onTimeRate"->"100.0 * avg(a)"+where;case "difference"->"("+a+" - "+b+")";case "ratio"->"100.0 * "+a+" / nullif("+b+",0)";case "margin"->"100.0 * ("+a+" - "+b+") / nullif("+a+",0)";default->a;};}
 private String completeAggregate(String aggregation,String condition){
  String filter=" FILTER (WHERE "+condition+")";
  return "CASE WHEN count(*)"+filter+">0 AND count(a)"+filter+"=count(*)"+filter+" THEN "+aggregate(aggregation,filter)+" END";
 }
 public Map<String,Object> widget(Map<String,Object> widget,LocalDate from,LocalDate to,int page,int pageSize,String actor){
  return widget(widget,from,to,page,pageSize,actor,PortalSubjectScope.ALL);
 }
 public Map<String,Object> widget(Map<String,Object> widget,LocalDate from,LocalDate to,int page,int pageSize,String actor,PortalSubjectScope.Selection subject){return widget(widget,from,to,page,pageSize,actor,subject,false);}
 public Map<String,Object> widget(Map<String,Object> widget,LocalDate from,LocalDate to,int page,int pageSize,String actor,PortalSubjectScope.Selection subject,boolean previousMonth){
  return widget(widget,from,to,page,pageSize,actor,subject,previousMonth,"");
 }
 public Map<String,Object> widget(Map<String,Object> widget,LocalDate from,LocalDate to,int page,int pageSize,String actor,PortalSubjectScope.Selection subject,boolean previousMonth,String comparisonPeriod){
  Pages.validate(page,pageSize);if(from.isAfter(to)||ChronoUnit.DAYS.between(from,to)>366||from.getYear()<2000||to.getYear()>2100)throw bad("请选择不超过 367 天的有效期间");
  String type=(String)widget.get("type");if(!PortalAnalyticsSchema.TYPES.contains(type))throw bad("此组件不是分析组件");var config=map(widget.get("analysis"));var metrics=new ArrayList<Map<String,Object>>();
  if(!comparisonPeriod.isEmpty()&&!"kpi".equals(type))throw bad("比较周期仅用于指标卡");
  var periods=PortalComparisonPeriod.recent(comparisonPeriod,from,to);
  for(Object raw:list(config.get("metrics"),8)){var m=map(raw);var out=new LinkedHashMap<String,Object>();out.put("id",m.get("id"));if(m.containsKey("icon"))out.put("icon",m.get("icon"));out.put("label",m.get("label"));out.put("unit",m.get("unit"));out.put("precision",m.get("precision"));out.put("description",m.get("description"));out.put("formulaNote",m.getOrDefault("formulaNote",""));out.put("scopeNote",m.getOrDefault("scopeNote",""));out.put("scopeMode",m.getOrDefault("scopeMode","authorized"));out.put("timeMode",m.get("timeMode"));out.put("snapshotMode",m.getOrDefault("snapshotMode","all"));out.put("direction",m.get("direction"));out.put("target",m.get("target"));out.put("warning",m.get("warning"));out.put("status","PENDING");out.put("value",null);out.put("previous",null);out.put("points",Pages.result(List.of(),0,page,pageSize));
   if(subject.selected()&&subjects.field(m,subject).isBlank()){out.put("status","UNATTRIBUTED");out.put("message","此指标未配置当前层级的业务归属，不能用公司总数代替");}
   else if(Set.of("model","crm").contains(m.get("sourceType")))try{out.putAll(metric(m,type,(String)config.get("dimension"),from,to,page,pageSize,actor,subject,"stages".equals(config.get("chart"))?list(config.get("stageOrder"),8):List.of(),false,previousMonth,periods));}catch(ResponseStatusException e){if(e.getStatusCode()!=HttpStatus.FORBIDDEN&&e.getStatusCode()!=HttpStatus.NOT_FOUND&&e.getStatusCode()!=HttpStatus.BAD_REQUEST)throw e;out.put("status",e.getStatusCode()==HttpStatus.BAD_REQUEST?"INVALID":"DENIED");out.put("message",e.getStatusCode()==HttpStatus.BAD_REQUEST?"数据源配置已变化，请在后台重新绑定":"当前账号无此数据源或依赖字段权限");}
   metrics.add(out);
  }
  var byId=new HashMap<String,Map<String,Object>>();for(var result:metrics)byId.put((String)result.get("id"),result);
  for(Object raw:list(config.get("metrics"),8)){var m=map(raw);if("calculated".equals(m.get("sourceType"))){var out=byId.get(m.get("id"));out.putAll(PortalMetricCalculation.evaluate(m,byId));}}
  com.xinhuachao.platform.audit.AuditContext.current().details.putAll(Map.of("configuredMetricCount",metrics.size(),"restrictedMetricCount",metrics.stream().filter(m->"DENIED".equals(m.get("status"))).count(),"page",page,"pageSize",pageSize,"scope","CURRENT_POLICY","fieldValuesOmitted",true));
  return Map.of("metrics",metrics,"comparisonWindows",periods,"from",from,"to",to,"readAt",Instant.now(),"scope","当前登录人的授权记录与字段；不因驾驶舱扩大范围");
 }
 Map<String,Object> metric(Map<String,Object> m,String type,String dimension,LocalDate start,LocalDate end,int page,int size,String actor,PortalSubjectScope.Selection subject,List<?> stages){return metric(m,type,dimension,start,end,page,size,actor,subject,stages,false);}
 Map<String,Object> metric(Map<String,Object> m,String type,String dimension,LocalDate start,LocalDate end,int page,int size,String actor,PortalSubjectScope.Selection subject,List<?> stages,boolean drilldown){return metric(m,type,dimension,start,end,page,size,actor,subject,stages,drilldown,false,List.of());}
 Map<String,Object> metric(Map<String,Object> m,String type,String dimension,LocalDate start,LocalDate end,int page,int size,String actor,PortalSubjectScope.Selection subject,List<?> stages,boolean drilldown,boolean previousMonth,List<PortalComparisonPeriod> periods){
  String source=(String)m.get("sourceType"),id=(String)m.get("sourceId"),ag=(String)m.get("aggregation");int version=((Number)m.get("schemaVersion")).intValue();boolean snapshot=m.get("timeMode").equals("snapshot"),grouped=Set.of("ranking","composition").contains(type),trend=type.equals("trend"),pair=Set.of("ratio","difference","margin").contains(ag);
  if(trend&&snapshot)throw bad("快照没有历史趋势");
  boolean latest="latest".equals(m.get("snapshotMode")),batch="batch".equals(m.get("snapshotMode"));
  if((latest||batch)&&(!snapshot||!source.equals("model")))throw bad("最新快照配置无效");
  boolean datePair=Set.of("durationDays","onTimeRate").contains(ag);
  var params=new HashMap<String,Object>();String base,sourceLabel;var deps=dependencies(m,grouped?dimension:null);deps.addAll(subjects.dependencies(m,subject));boolean self="currentUser".equals(m.get("scopeMode"));String selfField=Objects.toString(m.get("scopePersonField"),"");if(self){if(selfField.isBlank())throw bad("本人指标缺少归属字段");if(!selfField.startsWith("@"))deps.add(selfField);}List<Integer> includedVersions=List.of(version);
  if(source.equals("crm")){
   crm.allow(id,actor,"read");var scope=crm.scope(actor,false,"r",false);params.putAll(scope.params());base=" FROM crm_record r WHERE NOT r.archived AND r.pool_id IS NULL AND r.kind=:source AND "+scope.sql();sourceLabel="CRM · "+catalog.get(id).get("name");
   if(!ag.equals("count")&&crm.fields(id).stream().anyMatch(f->f.get("key").equals("currency"))){base+=" AND coalesce(r.data->>'currency','CNY')=:currency";params.put("currency",m.get("currency"));}
  }else{
   s.require(actor,"records:read","model:"+id+":read");var scope=access.scope(id,actor,"read");params.putAll(scope.params());
   boolean compatible="compatible".equals(m.get("versionScope"));if(compatible)includedVersions=compatibleVersions(id,version,actor,deps);
   base=" FROM model_record r WHERE NOT r.archived AND r.model_id=:source AND r.schema_version IN (:includedVersions) AND "+scope.sql();params.put("includedVersions",includedVersions);sourceLabel="建模 · "+s.models.release(id,version).get("name")+(compatible?" · 合并版本 "+includedVersions:" v"+version);
  }
  checkFields(source,id,version,actor,deps);String subjectCondition=subjects.condition(m,subject,params);if(subjectCondition!=null)base+=" AND "+subjectCondition;
  var fields=schema.fields(source,id,version);
  if(self){if(!selfField.equals("@owner"))schema.field(fields,selfField,Set.of("person"));params.put("selfActor",actor);if(selfField.equals("@owner"))base+=" AND r.owner=:selfActor";else{params.put("selfField",selfField);base+=" AND r.data->:selfField->>'id'=:selfActor";}}
  if(!ag.equals("count"))schema.field(fields,(String)m.get("valueField"),datePair?Set.of("date"):PortalAnalyticsSchema.NUMBERS);if(pair||datePair)schema.field(fields,(String)m.get("secondField"),datePair?Set.of("date"):PortalAnalyticsSchema.NUMBERS);String dateKey=(String)m.get("dateField");if(dateKey.startsWith("@month."))schema.field(fields,dateKey.substring(7),Set.of("text","select"));else if(!dateKey.equals("@created"))schema.field(fields,dateKey,Set.of("date"));if(grouped&&!dimension.startsWith("@"))schema.field(fields,dimension,PortalAnalyticsSchema.DIMENSIONS);
  if(latest){schema.field(fields,(String)m.get("snapshotGroupField"),PortalAnalyticsSchema.DIMENSIONS);params.put("snapshotGroupKey",m.get("snapshotGroupField"));}
  params.put("source",id);params.put("valueKey",m.get("valueField"));params.put("secondKey",m.get("secondField"));params.put("dateKey",m.get("dateField"));params.put("dimensionKey",dimension);
  var statuses=list(m.get("statuses"),20);if(!statuses.isEmpty()){base+=" AND r."+(source.equals("crm")?"status":"approval_status")+" IN (:statuses)";params.put("statuses",statuses);}
  String businessFilters="";int filterIndex=0;for(Object raw:list(m.getOrDefault("filters",List.of()),8)){if(!source.equals("model"))throw bad("业务筛选仅支持建模台账");var f=map(raw);schema.field(fields,(String)f.get("field"),PortalAnalyticsSchema.DIMENSIONS);String key="businessFilter"+filterIndex++;params.put(key,f.get("field"));params.put(key+"Value",f.get("value"));businessFilters+=" AND (CASE WHEN jsonb_typeof(r.data->:"+key+")='object' THEN r.data->:"+key+"->>'id' ELSE r.data->>:"+key+" END)=:"+key+"Value";}
  if(!batch)base+=businessFilters;
  String dt=m.get("dateField").equals("@created")?"to_char(r.created_at AT TIME ZONE 'Asia/Shanghai','YYYY-MM-DD')":"r.data->>:dateKey";
  LocalDate monthStart=end.withDayOfMonth(1);
  LocalDate priorEnd=end.getDayOfMonth()==end.lengthOfMonth()?monthStart.minusDays(1):end.minusMonths(1);
  params.put("start",start.toString());params.put("end",end.toString());
  params.put("monthStart",monthStart.toString());
  params.put("previousStart",(previousMonth?monthStart.minusMonths(1):start.minusYears(1)).toString());
  params.put("previousEnd",(previousMonth?priorEnd:end.minusYears(1)).toString());
  String current="d BETWEEN :start AND :end",previous="d BETWEEN :previousStart AND :previousEnd";
  String dimensionSql=!grouped?"''":dimension.equals("@status")?"r."+(source.equals("crm")?"status":"approval_status"):dimension.equals("@owner")?"coalesce((SELECT u.display_name FROM app_user u WHERE u.username=r.owner),r.owner)":"CASE WHEN jsonb_typeof(r.data->:dimensionKey)='object' THEN r.data->:dimensionKey->>'label' ELSE r.data->>:dimensionKey END";
  if(((String)m.get("dateField")).startsWith("@month.")){
   params.put("dateKey",((String)m.get("dateField")).substring(7));
   dt="CASE WHEN (r.data->>:dateKey) ~ '^[0-9]{4}-(0[1-9]|1[0-2])$' THEN (r.data->>:dateKey)||'-01' END";
  }
  if(grouped&&dimension.startsWith("@age.")){
   String ageKey=dimension.substring(5);
   schema.field(fields,ageKey,Set.of("date"));
   params.put("ageKey",ageKey);
   params.put("age30",end.minusDays(30).toString());
   params.put("age60",end.minusDays(60).toString());
   dimensionSql="CASE WHEN coalesce(r.data->>:ageKey,'')='' THEN '未填日期' WHEN r.data->>:ageKey >= :end THEN '未到期' WHEN r.data->>:ageKey >= :age30 THEN '逾期1–30天' WHEN r.data->>:ageKey >= :age60 THEN '逾期31–60天' ELSE '逾期60天以上' END";
  }
  String dimensionIdentity=!grouped?"''":dimension.equals("@owner")?"r.owner":dimension.startsWith("@")?dimensionSql:"CASE WHEN jsonb_typeof(r.data->:dimensionKey)='object' THEN r.data->:dimensionKey->>'id' ELSE r.data->>:dimensionKey END";
  if(!stages.isEmpty()){params.put("configuredStages",stages);dimensionSql="CASE WHEN ("+dimensionIdentity+") IN (:configuredStages) THEN ("+dimensionIdentity+") ELSE '其他' END";dimensionIdentity="CASE WHEN ("+dimensionIdentity+") IN (:configuredStages) THEN ("+dimensionIdentity+") ELSE '__other' END";}
  String av=ag.equals("count")?"1::numeric":numeric("valueKey"),bv=pair?numeric("secondKey"):"0::numeric";
  if(datePair){String first="nullif(r.data->>:valueKey,'')::date",second="nullif(r.data->>:secondKey,'')::date";av=ag.equals("durationDays")?"CASE WHEN "+second+">="+first+" THEN ("+second+"-"+first+"+1)::numeric END":"CASE WHEN "+first+" IS NOT NULL AND "+second+" IS NOT NULL THEN CASE WHEN "+first+"<="+second+" THEN 1::numeric ELSE 0::numeric END END";}
  // Partition by stable IDs for reference fields; labels may change or be duplicated.
  String snapshotKey="CASE WHEN jsonb_typeof(r.data->:snapshotGroupKey)='object' THEN r.data->:snapshotGroupKey->>'id' ELSE r.data->>:snapshotGroupKey END";
  String latestColumns=latest?", "+snapshotKey+" AS snapshot_group,r.created_at AS snapshot_created,r.number AS snapshot_number":"";
  String rawSql="SELECT r.id AS record_id,"+(source.equals("crm")?"'CRM-'||lpad(r.number::text,6,'0')":"r.number::text")+" AS record_number,"+av+" AS raw_a,"+bv+" AS raw_b,"+dt+" AS d,coalesce(nullif("+dimensionSql+",''),'未分类') AS g,coalesce("+dimensionIdentity+",'') AS group_id"+latestColumns+(batch?", (true"+businessFilters+") AS batch_match":"")+base+((latest||batch)?" AND "+dt+" <= :end":"")+(!snapshot?" AND (("+dt+" BETWEEN "+(previousMonth?"least(:start,:monthStart)":":start")+" AND :end) OR ("+dt+" BETWEEN :previousStart AND :previousEnd))":"");
  // Select latest rows before inspecting amounts: an incomplete latest report must never fall back to an old value.
  String selection=latest?", ranked_data AS (SELECT *,row_number() OVER (PARTITION BY snapshot_group ORDER BY d DESC,snapshot_created DESC,snapshot_number DESC) AS snapshot_rank FROM raw_data), selected_data AS (SELECT * FROM ranked_data WHERE snapshot_rank=1)":"";
  if(batch)selection=", selected_data AS (SELECT * FROM raw_data WHERE d=(SELECT max(d) FROM raw_data) AND batch_match)";
  String cte="WITH raw_data AS ("+rawSql+")"+selection+", dataset AS (SELECT *,CASE WHEN raw_a IS NOT NULL AND raw_b IS NOT NULL THEN raw_a END AS a,CASE WHEN raw_a IS NOT NULL AND raw_b IS NOT NULL THEN raw_b END AS b FROM "+((latest||batch)?"selected_data":"raw_data")+") ";
  if(drilldown){
   String where=snapshot?"":" WHERE "+current;long records=s.db.sql(cte+"SELECT count(*) FROM dataset"+where).params(params).query(Long.class).single();
   var items=s.db.sql(cte+"SELECT record_id AS id,record_number,d AS date,raw_a AS value,raw_b AS second_value FROM dataset"+where+" ORDER BY d DESC NULLS LAST,record_id LIMIT :limit OFFSET :offset").params(params).param("limit",size).param("offset",Pages.offset(page,size)).query().listOfRows();
   var out=new LinkedHashMap<String,Object>(Pages.result(items,records,page,size));out.put("sourceType",source);out.put("sourceId",id);out.put("source",sourceLabel);out.put("label",m.get("label"));out.put("timeMode",m.get("timeMode"));out.put("snapshotMode",m.getOrDefault("snapshotMode","all"));out.put("from",start);out.put("to",end);out.put("aggregation",ag);out.put("formulaNote",m.getOrDefault("formulaNote",""));out.put("scopeNote",m.getOrDefault("scopeNote",""));out.put("readAt",Instant.now());out.put("unit",m.get("unit"));return out;
  }
  String filter=snapshot?"":" FILTER (WHERE "+current+")";
  String prior=snapshot?"NULL::numeric":aggregate(ag," FILTER (WHERE "+previous+")");
  String monthReading="NULL::numeric";
  if(previousMonth && !snapshot){
   String withinMonth="d BETWEEN :monthStart AND :end";
   monthReading=completeAggregate(ag,withinMonth);
   prior=completeAggregate(ag,previous);
  }else if(previousMonth && (latest||batch)){
   // Rank each historical cut-off independently, using the same authorized raw rows.
   String oldRows=latest?"SELECT DISTINCT ON (snapshot_group) * FROM raw_data WHERE d<=:previousEnd ORDER BY snapshot_group,d DESC,snapshot_created DESC,snapshot_number DESC":
     "SELECT * FROM raw_data WHERE d=(SELECT max(d) FROM raw_data WHERE d<=:previousEnd) AND batch_match";
   String priorValue=completeAggregate(ag,"true");
   if(batch&&Set.of("sum","count").contains(ag))priorValue="CASE WHEN count(*)=0 AND EXISTS(SELECT 1 FROM raw_data WHERE d<=:previousEnd) THEN 0 ELSE "+priorValue+" END";
   prior="(SELECT "+priorValue+" FROM (SELECT CASE WHEN raw_b IS NOT NULL THEN raw_a END AS a,CASE WHEN raw_a IS NOT NULL THEN raw_b END AS b FROM ("+oldRows+") old_snapshot) prior_values)";
  }
  var total=s.db.sql(cte+"SELECT "+aggregate(ag,filter)+" AS value,"+monthReading+" AS month_value,"+prior+" AS previous,count(*)"+filter+" AS records,count(*) FILTER (WHERE a IS NULL"+(snapshot?"":" AND "+current)+") AS missing_values"+(batch?", (SELECT max(d) FROM raw_data) AS batch_date":"")+" FROM dataset").params(params).query().singleRow();
  var result=new LinkedHashMap<String,Object>();result.put("value",total.get("value"));result.put("previous",total.get("previous"));result.put("recordCount",total.get("records"));result.put("missingValues",total.get("missing_values"));result.put("status",((Number)total.get("missing_values")).longValue()>0?"PARTIAL":((Number)total.get("records")).longValue()==0?"EMPTY":"CONNECTED");result.put("source",sourceLabel);result.put("sourceType",source);result.put("sourceId",id);result.put("schemaVersion",version);result.put("dateField",m.get("dateField"));result.put("currency",m.get("currency"));
  if(batch){if(total.get("batch_date")!=null&&((Number)total.get("records")).longValue()==0&&Set.of("sum","count").contains(ag)){result.put("value",java.math.BigDecimal.ZERO);result.put("status","CONNECTED");}result.put("snapshotAsOf",end.toString());result.put("snapshotDate",total.get("batch_date"));result.put("snapshotMode","batch");}
  if(latest){result.put("snapshotAsOf",end.toString());result.put("snapshotGroupField",m.get("snapshotGroupField"));}
  if(previousMonth){
   result.put("monthValue",snapshot?((latest||batch)&&!"PARTIAL".equals(result.get("status"))?result.get("value"):null):total.get("month_value"));
  }
  if(source.equals("model")){result.put("includedVersions",includedVersions);result.put("versionScope",m.getOrDefault("versionScope","exact"));if("compatible".equals(m.get("versionScope"))&&includedVersions.size()!=version){result.put("versionWarning","存在缺少依赖字段或字段类型不一致的历史版本，未纳入本指标");}}
  if(!periods.isEmpty()&&(!snapshot||latest||batch)){
   var history=historicalReadings(periods,cte,params,ag,latest,batch);
   result.put("history",history);
   result.put("previous",history.get(history.size()-2));
  }
  if(grouped||trend){
   boolean daily=ChronoUnit.DAYS.between(start,end)<=62;String group=trend?(daily?"d":"left(d,7)"):"group_id";
   String sql=cte+"SELECT "+(trend?group:"max(g)")+" AS label,"+aggregate(ag,"")+" AS value,count(*) AS records"+(trend?"":",group_id AS id")+" FROM dataset"+(snapshot?"":" WHERE "+current)+" GROUP BY "+group;
   long totalGroups=s.db.sql("SELECT count(*) FROM ("+sql+") grouped").params(params).query(Long.class).single();
   String order=trend?"label":"value DESC NULLS LAST,label,id";
   String pageSql=sql+" ORDER BY "+order+" LIMIT :lim OFFSET :off";
   if(type.equals("ranking")&&dimension.equals("@owner")&&s.policy.permissions(actor).contains("directory:select")){
    pageSql=PortalDirectoryController.ACTIVE+"SELECT ranked.*,o.name AS department FROM ("+pageSql+
       ") ranked LEFT JOIN app_user u ON u.username=ranked.id AND u.enabled LEFT JOIN active_org o ON o.id=u.org_id"+
       " ORDER BY ranked.value DESC NULLS LAST,ranked.label,ranked.id";
   }
   var points=s.db.sql(pageSql).params(params).param("lim",size).param("off",Pages.offset(page,size)).query().listOfRows();
   result.put("points",Pages.result(points,totalGroups,page,size));result.put("granularity",trend?(daily?"日":"月"):"分类");
  }
  return result;
 }

 private List<java.math.BigDecimal> historicalReadings(List<PortalComparisonPeriod> periods,String cte,Map<String,Object> params,String aggregation,boolean latest,boolean batch){
  var bindings=new HashMap<>(params);
  bindings.put("start",periods.getFirst().from().toString());
  var windows=new StringJoiner(",");
  for(int i=0;i<periods.size();i++){
   windows.add("(CAST(:from"+i+" AS text),CAST(:to"+i+" AS text))");
   bindings.put("from"+i,periods.get(i).from().toString());
   bindings.put("to"+i,periods.get(i).to().toString());
  }
  String rows;
  if(latest)rows="SELECT DISTINCT ON (snapshot_group) raw_a,raw_b FROM raw_data WHERE d<=w.hi ORDER BY snapshot_group,d DESC,snapshot_created DESC,snapshot_number DESC";
  else if(batch)rows="SELECT raw_a,raw_b FROM raw_data WHERE d=(SELECT max(d) FROM raw_data WHERE d<=w.hi) AND batch_match";
  else rows="SELECT raw_a,raw_b FROM raw_data WHERE d BETWEEN w.lo AND w.hi";
  String value=completeAggregate(aggregation,"true");
  if(batch&&Set.of("sum","count").contains(aggregation))
   value="CASE WHEN count(*)=0 AND EXISTS(SELECT 1 FROM raw_data WHERE d<=w.hi) THEN 0 ELSE "+value+" END";
  if(!latest&&!batch&&"count".equals(aggregation))value="count(*)";
  String sql=cte+" SELECT (SELECT "+value+" FROM (SELECT CASE WHEN raw_b IS NOT NULL THEN raw_a END AS a,CASE WHEN raw_a IS NOT NULL THEN raw_b END AS b FROM ("+rows+") r) values_for_period) AS reading FROM (VALUES "+windows+") w(lo,hi) ORDER BY w.lo";
  return s.db.sql(sql).params(bindings).query((rs,index)->rs.getBigDecimal("reading")).list();
 }
}
