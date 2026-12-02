package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;

/** Generic configured business views. Queries always include the caller's current scopes and field grants. */
@Service public class ModelWorkspaceService {
 final ModelService s; final ModelAccessService access;final ModelViewNavigation navigation;final ModelViewPages pages;
 public ModelWorkspaceService(ModelService s,ModelAccessService access,ModelViewNavigation navigation,ModelViewPages pages){this.s=s;this.access=access;this.navigation=navigation;this.pages=pages;}
 public Map<String,Object> currentSchema(String model){return com.xinhuachao.platform.common.ReadRequestMemo.get("workspace-schema:"+model,()->{var m=s.model(model,false);return navigation.apply(model,s.parse(s.release(model,integer(m,"published_version")).get("schema_json")));});}
 public Map<String,Object> view(String model,String view,String actor){
  s.require(actor,"records:read",s.permission(model,"read"));String key="model-view:"+model+":"+view;var grants=s.policy.permissions(actor);
  var w=ModelWorkspaceSchema.config(currentSchema(model));var views=((List<?>)w.getOrDefault("views",List.of())).stream().map(ModelSchema::cast).toList();boolean primary=!views.isEmpty()&&view.equals(views.getFirst().get("id"));
  var selected=views.stream().filter(v->view.equals(v.get("id"))).findFirst().orElseThrow(ModelService::missing);
  if(Boolean.FALSE.equals(selected.get("enabled")))throw ModelService.missing();
  if("MODEL".equals(w.get("navigationMode"))){
   if(s.policy.menuResources().stream().noneMatch(r->grants.contains(r.id())&&r.pageKey()!=null&&(("model:"+model).equals(r.pageKey())||r.pageKey().startsWith("model-view:"+model+":"))))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有此台账的入口权限");
   if("RESTRICTED".equals(selected.get("accessMode")))s.require(actor,ModelViewNavigation.permission(model,view));
  }else if(s.policy.menuResources().stream().noneMatch(r->(key.equals(r.pageKey())||primary&&("model:"+model).equals(r.pageKey()))&&grants.contains(r.id())))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有此应用视图的菜单权限");
  if("PAGE".equals(selected.get("type")))pages.target(model,cast(selected.get("content")),actor);
  return selected;
 }
 public Map<String,Object> page(String model,String view,String actor){var v=view(model,view,actor);if(!"PAGE".equals(v.get("type")))throw bad("当前页签没有配置页面");return pages.target(model,cast(v.get("content")),actor);}
 public Map<String,Object> definition(String model,String view,String actor){
  var v=view(model,view,actor);var m=s.model(model,false);var release=s.release(model,integer(m,"published_version"));var schema=access.schema(model,actor,currentSchema(model));var grants=s.policy.permissions(actor);
  var allowed=new ArrayList<Map<String,Object>>();for(Object raw:(List<?>)ModelWorkspaceSchema.config(currentSchema(model)).getOrDefault("views",List.of())){var item=cast(raw);try{view(model,(String)item.get("id"),actor);allowed.add(item);}catch(ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404&&!("PAGE".equals(item.get("type"))&&e.getStatusCode().value()==400))throw e;}}
  var workspace=new LinkedHashMap<>(ModelWorkspaceSchema.config(schema));workspace.put("views",allowed);schema=new LinkedHashMap<>(schema);schema.put("workspace",workspace);
  return Map.of("model",model,"name",release.get("name"),"description",release.get("description"),"version",release.get("version"),"schema",schema,"view",v,"canCreate",grants.containsAll(Set.of("records:write",s.permission(model,"create")))&&((List<?>)schema.getOrDefault("constraints",List.of())).stream().noneMatch(c->"CREATION_ACTION".equals(cast(c).get("type"))));
 }
 record Selection(String from,Map<String,Object> params,Map<String,Object> schema,Map<String,String> rights){}
 private Selection select(String model,String actor,Map<String,Object> fixed,String userField,String q,Map<String,Object> requested,Set<String> allowed,String parentField,UUID parent){
  s.require(actor,"records:read",s.permission(model,"read"));var schema=currentSchema(model);var rights=access.fields(model,actor);var scope=access.scope(model,actor,"read");var params=new HashMap<>(scope.params());params.put("model",model);params.put("q",q.trim());
  if(q.length()>100||requested.size()>8)throw bad("查询条件超出范围");
  String from=" FROM model_record r JOIN model_release release ON release.model_id=r.model_id AND release.version=r.schema_version WHERE r.model_id=:model AND NOT r.archived AND "+scope.sql();
  var hidden=rights.entrySet().stream().filter(e->"HIDDEN".equals(e.getValue())).map(Map.Entry::getKey).toList();params.put("hidden",hidden.isEmpty()?List.of(""):hidden);
  from+=" AND (:q='' OR (release.schema->>'titleField' NOT IN (:hidden) AND strpos(lower(coalesce(r.data->>(release.schema->>'titleField'),'')),lower(:q))>0) OR r.number::text=:q)";
  var byKey=new HashMap<String,Map<String,Object>>();fields(schema).forEach(f->byKey.put((String)f.get("key"),f));
  // Fixed view filters and user filters are ANDed; callers cannot overwrite a configured restriction.
  int index=0;for(var filter:List.of(fixed,requested))for(var e:filter.entrySet()){
   if(!byKey.containsKey(e.getKey())||"HIDDEN".equals(rights.get(e.getKey()))||filter==requested&&!allowed.contains(e.getKey()))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"筛选字段未开放或无权访问");
   from+=" AND "+ModelFilters.clause(byKey.get(e.getKey()),e.getValue(),"f"+(index++),params);
  }
  if(userField!=null&&!userField.isBlank()){
   if(!byKey.containsKey(userField)||!"person".equals(byKey.get(userField).get("type"))||"HIDDEN".equals(rights.get(userField)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"人员筛选字段不可用");
   params.put("userField",userField);params.put("currentUser",actor);from+=" AND r.data->:userField->>'id'=:currentUser";
  }
  if(parent!=null){if(!byKey.containsKey(parentField)||"HIDDEN".equals(rights.get(parentField)))throw missing();params.put("relationField",parentField);params.put("parent",parent.toString());from+=" AND r.data->:relationField->>'id'=:parent";}
  return new Selection(from,params,schema,rights);
 }
 private Set<String> filterable(Map<String,Object> schema,Map<String,Object> view){
  var keys=new HashSet<String>();if(schema.get("view") instanceof Map<?,?> v)for(Object k:(List<?>)v.get("filters"))keys.add(k.toString());
  for(Object f:(List<?>)view.getOrDefault("columns",List.of()))keys.add(f.toString());if(view.get("groupField") instanceof String k)keys.add(k);return keys;
 }
 public Map<String,Object> tabs(String model,String viewId,String actor){
  view(model,viewId,actor);var schema=currentSchema(model);var items=new ArrayList<Map<String,Object>>();
  for(Object raw:(List<?>)ModelWorkspaceSchema.config(schema).getOrDefault("views",List.of())){
   var v=cast(raw);if("PAGE".equals(v.get("type")))continue;String id=(String)v.get("id");
   try{view(model,id,actor);var sel=select(model,actor,cast(v.getOrDefault("filters",Map.of())),Objects.toString(v.get("userField"),""),"",Map.of(),Set.of(),null,null);
    long count=s.db.sql("SELECT count(*)"+sel.from()).params(sel.params()).query(Long.class).single();items.add(Map.of("id",id,"name",v.get("name"),"total",count));
   }catch(ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;}
  }return Map.of("items",items);
 }
 public Map<String,Object> records(String model,String viewId,String actor,String q,String filterJson,int page,int size){
  return records(model,viewId,actor,q,filterJson,page,size,"true",Map.of());
 }
 /** Additional clause is constructed by trusted services, never supplied through HTTP. */
 public Map<String,Object> records(String model,String viewId,String actor,String q,String filterJson,int page,int size,String additional,Map<String,Object> additionalParams){
  return scopedRecords(model,viewId,actor,q,filterJson,page,size,additional,additionalParams,false);
 }
 public Map<String,Object> recentRecords(String model,String viewId,String actor,String additional,Map<String,Object> params){return scopedRecords(model,viewId,actor,"","{}",1,10,additional,params,true);}
 private Map<String,Object> scopedRecords(String model,String viewId,String actor,String q,String filterJson,int page,int size,String additional,Map<String,Object> additionalParams,boolean recent){
  if(filterJson.length()>4000)throw bad("筛选条件过长");
  var v=view(model,viewId,actor);if("PAGE".equals(v.get("type")))throw bad("页面页签请使用目标页面的数据接口");Map<String,Object> filters;try{filters=s.parse(filterJson);}catch(Exception e){throw bad("筛选格式无效");}
  var sel=select(model,actor,cast(v.getOrDefault("filters",Map.of())),Objects.toString(v.get("userField"),""),q,filters,filterable(currentSchema(model),v),null,null);
  var parameters=new HashMap<>(sel.params());parameters.putAll(additionalParams);sel=new Selection(sel.from()+" AND ("+additional+")",parameters,sel.schema(),sel.rights());
  return rows(model,actor,sel,(List<?>)v.getOrDefault("columns",List.of()),page,size,recent);
 }
 public Map<String,Object> timelineRecords(String model,String viewId,String actor,String additional,Map<String,Object> additionalParams,String dateField){
  var v=view(model,viewId,actor);if("PAGE".equals(v.get("type")))throw bad("时间线需要数据列表视图");
  var sel=select(model,actor,cast(v.getOrDefault("filters",Map.of())),Objects.toString(v.get("userField"),""),"",Map.of(),filterable(currentSchema(model),v),null,null);
  if(fields(sel.schema()).stream().noneMatch(f->dateField.equals(f.get("key"))&&Set.of("date","datetime").contains(f.get("type")))||"HIDDEN".equals(sel.rights().get(dateField)))throw missing();
  var params=new HashMap<>(sel.params());params.putAll(additionalParams);params.put("timelineDateField",dateField);
  return rows(model,actor,new Selection(sel.from()+" AND ("+additional+") AND nullif(r.data->>:timelineDateField,'') IS NOT NULL",params,sel.schema(),sel.rights()),(List<?>)v.getOrDefault("columns",List.of()),1,10,true);
 }
 private Selection viewSelection(String model,String viewId,String actor,String q,String filterJson){if(filterJson.length()>4000)throw bad("筛选条件过长");var v=view(model,viewId,actor);Map<String,Object> filters;try{filters=s.parse(filterJson);}catch(Exception e){throw bad("筛选格式无效");}return select(model,actor,cast(v.getOrDefault("filters",Map.of())),Objects.toString(v.get("userField"),""),q,filters,filterable(currentSchema(model),v),null,null);}
 public Map<String,Object> groups(String model,String viewId,String actor,String q,String filterJson){
  var v=view(model,viewId,actor);if(!"BOARD".equals(v.get("type")))throw bad("当前不是看板视图");var sel=viewSelection(model,viewId,actor,q,filterJson);String field=(String)v.get("groupField");if("HIDDEN".equals(sel.rights().get(field)))throw missing();var params=new HashMap<>(sel.params());params.put("groupField",field);var counts=s.db.sql("SELECT coalesce(r.data->>:groupField,'') AS value,count(*) AS total"+sel.from()+" GROUP BY 1 ORDER BY value").params(params).query().listOfRows();var values=new LinkedHashSet<String>();fields(sel.schema()).stream().filter(f->field.equals(f.get("key"))).findFirst().ifPresent(f->((List<?>)f.getOrDefault("options",List.of())).forEach(o->values.add(o.toString())));counts.forEach(c->values.add(c.get("value").toString()));return Map.of("groups",values.stream().map(value->Map.of("value",value,"label",value.isBlank()?"未设置":value,"total",counts.stream().filter(c->value.equals(c.get("value"))).map(c->c.get("total")).findFirst().orElse(0L))).toList(),"scope","全部筛选结果");
 }
 public Map<String,Object> groupedRecords(String model,String viewId,String actor,String q,String filterJson,String group,int page,int size){
  var v=view(model,viewId,actor);if(!"BOARD".equals(v.get("type"))||group.length()>200)throw bad("看板分组无效");var sel=viewSelection(model,viewId,actor,q,filterJson);String field=(String)v.get("groupField");if("HIDDEN".equals(sel.rights().get(field)))throw missing();var params=new HashMap<>(sel.params());params.put("boardField",field);params.put("boardGroup",group);return rows(model,actor,new Selection(sel.from()+" AND coalesce(r.data->>:boardField,'')=:boardGroup",params,sel.schema(),sel.rights()),(List<?>)v.getOrDefault("columns",List.of()),page,size);
 }
 public Map<String,Object> scheduledRecords(String model,String viewId,String actor,String q,String filterJson,String from,String to,int page,int size){
  var v=view(model,viewId,actor);if(!"SCHEDULE".equals(v.get("type")))throw bad("当前不是排期视图");java.time.LocalDate start,end;try{start=java.time.LocalDate.parse(from);end=java.time.LocalDate.parse(to);}catch(Exception e){throw bad("请选择有效日期范围");}if(end.isBefore(start)||java.time.temporal.ChronoUnit.DAYS.between(start,end)>366)throw bad("排期范围不能超过一年");var sel=viewSelection(model,viewId,actor,q,filterJson);var w=ModelWorkspaceSchema.config(sel.schema());String a=Objects.toString(w.get("planStart"),""),b=Objects.toString(w.get("planEnd"),"");if(a.isBlank()||b.isBlank()||"HIDDEN".equals(sel.rights().get(a))||"HIDDEN".equals(sel.rights().get(b)))throw missing();var params=new HashMap<>(sel.params());params.put("scheduleStartField",a);params.put("scheduleEndField",b);params.put("scheduleFrom",from);params.put("scheduleTo",to);var scoped=new Selection(sel.from()+" AND r.data->>:scheduleStartField<=:scheduleTo AND r.data->>:scheduleEndField>=:scheduleFrom",params,sel.schema(),sel.rights());var result=rows(model,actor,scoped,(List<?>)v.getOrDefault("columns",List.of()),page,size);String owner=Objects.toString(w.get("ownerField"),"");if(!owner.isBlank()&&!"HIDDEN".equals(sel.rights().get(owner))){params.put("scheduleOwner",owner);result.put("workload",s.db.sql("SELECT coalesce(r.data->:scheduleOwner->>'id','') AS id,coalesce(max(r.data->:scheduleOwner->>'label'),'未分配') AS name,count(*) AS total"+scoped.from()+" GROUP BY 1 ORDER BY total DESC LIMIT 100").params(params).query().listOfRows());}result.put("from",from);result.put("to",to);return result;
 }
 private Map<String,Object> rows(String model,String actor,Selection sel,List<?> configured,int page,int size){return rows(model,actor,sel,configured,page,size,false);}
 private Map<String,Object> rows(String model,String actor,Selection sel,List<?> configured,int page,int size,boolean recent){
  Pages.validate(page,size);var grants=s.policy.permissions(actor);var edit=access.scope(model,actor,"edit");var params=new HashMap<>(sel.params());params.putAll(edit.params());
  params.put("canEdit",grants.containsAll(Set.of("records:write",s.permission(model,"edit"))));params.put("canArchive",grants.containsAll(Set.of("records:write",s.permission(model,"delete"))));
  var result=Pages.query(s.db,"r.id,r.number,r.version,r.schema_version,r.owner,r.archived,r.approval_status,r.updated_at,r.created_at,r.data::text AS data_json,release.schema->>'titleField' AS title_key,(:canEdit AND "+edit.sql()+" AND NOT xhc_record_locked(release.schema,r.data) AND r.approval_status IN ('DRAFT','RETURNED','WITHDRAWN')) AS can_edit,(:canArchive AND "+edit.sql()+" AND NOT xhc_record_locked(release.schema,r.data) AND r.approval_status NOT IN ('PENDING','RETURNED')) AS can_archive",sel.from(),sel.params().containsKey("timelineDateField")?"r.data->>:timelineDateField DESC NULLS LAST,r.updated_at DESC,r.id":recent?"r.updated_at DESC,r.id":"r.number DESC,r.id",params,page,size);
  var allowed=fields(sel.schema()).stream().filter(f->!"HIDDEN".equals(sel.rights().get(f.get("key")))).toList();var allowedKeys=allowed.stream().map(f->f.get("key")).toList();
  for(Object raw:(List<?>)result.get("items")){var row=cast(raw);var data=s.parse(row.remove("data_json"));data.keySet().removeIf(k->!allowedKeys.contains(k));String title=Objects.toString(row.remove("title_key"));row.put("title",allowedKeys.contains(title)?Objects.toString(data.get(title),"未命名记录"):"受限字段");row.put("data",data);}
  result.put("columns",configured.stream().filter(allowedKeys::contains).map(k->allowed.stream().filter(f->k.equals(f.get("key"))).findFirst().orElseThrow()).toList());
  com.xinhuachao.platform.audit.AuditContext.current().details.putAll(Map.of("page",page,"pageSize",size,"returnedCount",((List<?>)result.get("items")).size(),"valuesOmitted",true));return result;
 }
 private Map<String,Object> relation(String model,UUID record,String relation,String actor){
  var parent=access.record(model,record,actor,false,false);var schema=s.parse(s.release(model,integer(parent,"schema_version")).get("schema_json"));var w=ModelWorkspaceSchema.config(schema);
  return ((List<?>)w.getOrDefault("relations",List.of())).stream().map(ModelSchema::cast).filter(r->relation.equals(r.get("id"))).findFirst().orElseThrow(ModelService::missing);
 }
 public Map<String,Object> children(String model,UUID record,String relation,String actor,int page,int size,String q){
  var r=relation(model,record,relation,actor);String child=(String)r.get("model"),field=(String)r.get("field");validateRelation(model,child,field);var sel=select(child,actor,Map.of(),"",q,Map.of(),Set.of(),field,record);
  var result=rows(child,actor,sel,(List<?>)r.getOrDefault("columns",List.of()),page,size);result.put("model",child);result.put("definition",Map.of("name",s.model(child,false).get("name"),"schema",access.schema(child,actor,sel.schema())));result.put("relation",r);return result;
 }
 public void validateRelation(String parent,String child,String field){var f=fields(currentSchema(child)).stream().filter(x->field.equals(x.get("key"))).findFirst().orElseThrow(ModelService::missing);if(!"reference".equals(f.get("type"))||!"MODEL".equals(config(f).get("source"))||!parent.equals(config(f).get("target")))throw bad("关联子表字段必须指向主模型");}
 public Map<String,Object> metrics(String model,String viewId,UUID record,String actor){
  Map<String,Object> v=viewId==null?Map.of():view(model,viewId,actor);if("PAGE".equals(v.get("type")))throw bad("页面页签不显示来源台账统计");var schema=currentSchema(model);if(record!=null){var parent=access.record(model,record,actor,false,false);schema=s.parse(s.release(model,integer(parent,"schema_version")).get("schema_json"));}
  var w=ModelWorkspaceSchema.config(schema);var result=new ArrayList<Map<String,Object>>();
  for(Object raw:(List<?>)w.getOrDefault("metrics",List.of())){
   var m=cast(raw);var out=new LinkedHashMap<String,Object>();for(String k:List.of("id","label","unit","icon","description","tone"))if(m.containsKey(k))out.put(k,m.get(k));
   if(m.containsKey("pendingSource")){out.put("status","WAITING_SOURCE");out.put("note",m.get("pendingSource")+"待接入 / 待核对");result.add(out);continue;}
   try{
    String target=model;String relationField=null;
    if(!"SELF".equals(m.get("source"))){String id=(String)m.get("source");var relation=((List<?>)w.getOrDefault("relations",List.of())).stream().map(ModelSchema::cast).filter(r->id.equals(r.get("id"))).findFirst().orElseThrow(ModelService::missing);target=(String)relation.get("model");relationField=(String)relation.get("field");validateRelation(model,target,relationField);}
    if(relationField!=null&&"HIDDEN".equals(access.fields(target,actor).get(relationField)))throw missing();
    var viewFilters=target.equals(model)?cast(v.getOrDefault("filters",Map.of())):Map.<String,Object>of();
    var sel=select(target,actor,cast(m.getOrDefault("filters",Map.of())),target.equals(model)?Objects.toString(v.get("userField"),""):"","",viewFilters,viewFilters.keySet(),relationField,relationField==null?null:record);String from=sel.from();var params=new HashMap<>(sel.params());
    if(record!=null&&relationField==null){from+=" AND r.id=:record";params.put("record",record);}
    if(relationField!=null&&record==null){
     var parent=select(model,actor,cast(v.getOrDefault("filters",Map.of())),Objects.toString(v.get("userField"),""),"",Map.of(),Set.of(),null,null);String inner="SELECT r.id::text"+parent.from();
     for(var e:parent.params().entrySet()){String renamed="parent_"+e.getKey();inner=inner.replaceAll(":"+java.util.regex.Pattern.quote(e.getKey())+"(?![a-zA-Z0-9_])",":"+renamed);params.put(renamed,e.getValue());}
     params.put("aggregateRelation",relationField);from+=" AND r.data->:aggregateRelation->>'id' IN ("+inner+")";
    }
    String expression="count(*)";if(!"COUNT".equals(m.get("op"))){String f=(String)m.get("field");var field=fields(sel.schema()).stream().filter(x->f.equals(x.get("key"))).findFirst().orElseThrow(ModelService::missing);if("HIDDEN".equals(sel.rights().get(f))||!Set.of("number","money").contains(field.get("type")))throw missing();params.put("measure",f);expression=("SUM".equals(m.get("op"))?"sum":"avg")+"(CASE WHEN jsonb_typeof(r.data->:measure)='number' THEN (r.data->>:measure)::numeric END)";}
    Object value=s.db.sql("SELECT "+expression+" AS value"+from).params(params).query().singleRow().get("value");out.put("status",value==null?"EMPTY":"READY");out.put("value",value);out.put("note","当前授权范围");
   }catch(ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;out.put("status","RESTRICTED");out.put("note","无关联数据权限");}
   result.add(out);
  }
  return Map.of("items",result,"scope","CURRENT_POLICY");
 }
}
