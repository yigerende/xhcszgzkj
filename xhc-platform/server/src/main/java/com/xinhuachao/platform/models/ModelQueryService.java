package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;

@Service public class ModelQueryService {
 final ModelService s;final ModelAccessService access;final LedgerConfiguration ledger;public ModelQueryService(ModelService s,ModelAccessService access,LedgerConfiguration ledger){this.s=s;this.access=access;this.ledger=ledger;}
 public Map<String,Object> query(String id,String user,String q,String filterJson,int page,int size,boolean archived,boolean export){
  return query(id,user,q,filterJson,page,size,archived,export,"true",Map.of());
 }
 /** Internal trusted clause only; never accept SQL from an HTTP caller. */
 public Map<String,Object> query(String id,String user,String q,String filterJson,int page,int size,boolean archived,boolean export,String additional,Map<String,Object> additionalParams){
  return queryWithView(id,user,q,filterJson,page,size,archived,export,additional,additionalParams,null);
 }
 /** Preview accepts only a validated list view; record and field authorization is unchanged. */
 public Map<String,Object> preview(String id,String user,Map<String,Object> view,String q,String filters,int page,int size){
  return queryWithView(id,user,q,filters,page,size,false,false,"true",Map.of(),view);
 }
 private Map<String,Object> queryWithView(String id,String user,String q,String filterJson,int page,int size,boolean archived,boolean export,String additional,Map<String,Object> additionalParams,Map<String,Object> previewView){
  if(!export)com.xinhuachao.platform.common.Pages.validate(page,size);s.require(user,"records:read",s.permission(id,"read"));if(export)s.require(user,"records:export");if(q.length()>100||filterJson.length()>3000||page<1||page>10000||size<1||size>(export?5000:1000))throw bad("查询范围无效");
  var model=s.model(id,false);var schema=ledger.apply(id,integer(model,"published_version"),s.parse(s.release(id,integer(model,"published_version")).get("schema_json")));if(previewView!=null){schema=new LinkedHashMap<>(schema);schema.put("view",previewView);ModelSchema.validate(schema);}var restricted=access.fields(id,user);var scope=access.scope(id,user,"read");var params=new HashMap<>(scope.params());params.putAll(additionalParams);params.put("id",id);params.put("archived",archived);params.put("q",q.trim());params.put("empty",q.isBlank());
  String from=" FROM model_record r JOIN model_release v ON v.model_id=r.model_id AND v.version=r.schema_version WHERE r.model_id=:id AND r.archived=:archived AND "+scope.sql()+" AND ("+additional+")";
  var hidden=restricted.entrySet().stream().filter(e->e.getValue().equals("HIDDEN")).map(Map.Entry::getKey).toList();params.put("hidden",hidden.isEmpty()?List.of(""):hidden);
  from+=" AND (:empty OR (v.schema->>'titleField' NOT IN (:hidden) AND strpos(lower(coalesce(r.data->>(v.schema->>'titleField'),'')),lower(:q))>0) OR CAST(r.number AS text)=:q)";
  Map<String,Object> view=schema.get("view") instanceof Map<?,?>?cast(schema.get("view")):Map.of("columns",List.of(),"filters",List.of(),"sort","number","direction","DESC");
  Map<String,Object> filters;try{filters=s.parse(filterJson);}catch(Exception e){throw bad("筛选条件无效");}int i=0;
  for(var e:filters.entrySet()){if(!((List<?>)view.get("filters")).contains(e.getKey())||hidden.contains(e.getKey()))throw bad("筛选字段无效或不可见");var field=fields(schema).stream().filter(f->e.getKey().equals(f.get("key"))).findFirst().orElseThrow(()->bad("筛选字段不存在"));from+=" AND "+ModelFilters.clause(field,e.getValue(),"filter"+i++,params);}
  final var fieldSchema=schema;
  String order=Objects.toString(view.get("sort"));if(hidden.contains(order))order="number";if(!Set.of("number","updated_at").contains(order)){params.put("sortField",order);boolean numeric=fields(fieldSchema).stream().anyMatch(f->Objects.equals(f.get("key"),view.get("sort"))&&Set.of("number","money").contains(f.get("type")));order=numeric?"CASE WHEN jsonb_typeof(r.data->:sortField)='number' THEN (r.data->>:sortField)::numeric END":"r.data->>:sortField";}else order="r."+order;
  long total=s.db.sql("SELECT count(*)"+from).params(params).query(Long.class).single();if(export&&total>5000)throw bad("单次导出最多 5000 条，请缩小筛选范围");
  var editScope=access.scope(id,user,"edit");params.putAll(editScope.params());var grants=s.policy.permissions(user);
  params.put("canEdit",grants.contains("records:write")&&grants.contains(s.permission(id,"edit")));params.put("canArchive",grants.contains("records:write")&&grants.contains(s.permission(id,"delete")));
  String capabilities="(:canEdit AND "+editScope.sql()+" AND NOT xhc_record_locked(v.schema,r.data) AND NOT r.archived AND r.approval_status IN ('DRAFT','RETURNED','WITHDRAWN')) AS can_edit,(:canArchive AND "+editScope.sql()+" AND NOT xhc_record_locked(v.schema,r.data) AND NOT r.archived AND r.approval_status NOT IN ('PENDING','RETURNED')) AS can_archive,";
  var rows=s.db.sql("SELECT "+capabilities+"r.id,r.number,r.version,r.schema_version,r.archived,r.approval_status,r.owner,r.updated_at,r.created_at,r.data::text AS data_json,v.schema->>'titleField' AS title_key,v.schema->'workspace'->>'statusField' AS status_key"+from+" ORDER BY "+order+" "+view.get("direction")+" NULLS LAST,r.id LIMIT :limit OFFSET :offset").params(params).param("limit",size).param("offset",(page-1)*size).query().listOfRows();
  var columns=((List<?>)view.get("columns")).stream().map(ModelSchema::cast).filter(c->!hidden.contains(c.get("field"))).map(c->{var x=new LinkedHashMap<>(c);x.put("label",c.getOrDefault("label",fields(fieldSchema).stream().filter(f->f.get("key").equals(c.get("field"))).findFirst().orElseThrow().get("label")));return x;}).toList();
  for(var r:rows){var data=s.parse(r.remove("data_json"));hidden.forEach(data::remove);String title=(String)r.remove("title_key");String status=(String)r.remove("status_key");if(status!=null&&!hidden.contains(status))r.put("display_status",data.get(status));r.put("title",hidden.contains(title)?"受限字段":Objects.toString(data.get(title),"未命名草稿"));var shown=new LinkedHashMap<String,Object>();for(var c:columns)shown.put((String)c.get("field"),data.get(c.get("field")));r.put("data",shown);}
  com.xinhuachao.platform.audit.AuditContext.current().details.putAll(Map.of("page",page,"pageSize",size,"returnedCount",rows.size(),"searchPresent",!q.isBlank(),"filterCount",filters.size(),"fieldValuesOmitted",true));
  var result=new LinkedHashMap<String,Object>();result.putAll(Map.of("items",rows,"total",total,"page",page,"columns",columns));
  if(previewView!=null)result.put("schema",access.schema(id,user,schema));
  return result;
 }
 public static String display(Object value){if(value==null)return "";if(value instanceof Map<?,?> m&&m.containsKey("label"))return Objects.toString(m.get("label"),"");if(value instanceof List<?> list)return String.join("、",list.stream().map(ModelQueryService::display).toList());if(value instanceof Boolean b)return b?"是":"否";return value.toString();}
 public static String cell(Object value){String text=display(value);if(!text.stripLeading().isEmpty()&&"=+@-".indexOf(text.stripLeading().charAt(0))>=0)text="'"+text;return "\""+text.replace("\"","\"\"")+"\"";}
}
