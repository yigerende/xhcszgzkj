package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import com.xinhuachao.platform.crm.*;
import com.xinhuachao.platform.documents.DocumentService;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;

/** Closed providers for first-class business objects. Every read reuses current domain grants. */
@Service public class SystemBrowserService {
 final ModelService s; final CrmService crm; final CrmCatalog catalog; final DocumentService documents;
 public SystemBrowserService(ModelService s,CrmService crm,CrmCatalog catalog,DocumentService documents){this.s=s;this.crm=crm;this.catalog=catalog;this.documents=documents;}
 static final String ORGS="WITH RECURSIVE active_org AS (SELECT id,parent_id,name,kind FROM org_unit WHERE enabled AND parent_id IS NULL UNION ALL SELECT o.id,o.parent_id,o.name,o.kind FROM org_unit o JOIN active_org p ON p.id=o.parent_id WHERE o.enabled) ";
 static Map<String,Object> f(String key,String label,String type){return Map.of("key",key,"label",label,"type",type);}
 public List<Map<String,Object>> fields(Map<String,Object> d){
  var result=new ArrayList<Map<String,Object>>();result.add(f("id","对象 ID","text"));
  for(Object raw:(List<?>)d.get("fields"))result.add(cast(raw));
  if("CRM".equals(d.get("sourceType"))){for(var field:crm.fields((String)d.get("sourceKey")))if(!Set.of("items","files").contains(field.get("type"))){var copy=new LinkedHashMap<>(field);if("reference".equals(copy.get("type")))copy.put("config",Map.of("source","CRM","target",copy.get("ref")));result.add(copy);}result.add(f("last_follow_date","最后跟进日期","date"));result.add(f("overdue","是否跟进逾期","boolean"));}
  return result;
 }
 public Map<String,Object> query(Map<String,Object> d,String user,String q,int page,int size,String record,String customer){
  Pages.validate(page,size);if(q.length()>100||record!=null&&record.length()>100)throw bad("查询条件无效");
  return switch((String)d.get("sourceType")){
   case "DIRECTORY"->directory((String)d.get("sourceKey"),user,q,page,size,record,false);
   case "CRM"->crm(d,user,q,page,size,record,customer);
   case "DOCUMENT"->documents(user,q,page,size,record);
   default->throw bad("系统浏览框来源未登记");
  };
 }
 public Map<String,Object> detail(Map<String,Object> d,String user,String id,Integer revision){
  if("DIRECTORY".equals(d.get("sourceType"))){var r=directory((String)d.get("sourceKey"),user,"",1,10,id,true);var items=(List<?>)r.get("items");if(items.isEmpty())throw missing();return Map.of("item",items.getFirst(),"fields",r.get("columns"));}
  if("DOCUMENT".equals(d.get("sourceType"))){var r=documents.detail(CrmService.uuid(id),user,revision);if(Boolean.TRUE.equals(r.get("archived")))throw missing();return Map.of("item",Map.of("id",id,"label",r.get("title"),"values",Map.of("name",r.get("title"),"revision",r.get("revision"),"description",r.get("description"))),"fields",List.of(f("name","标题","text"),f("revision","版本","number"),f("description","说明","text")));}
  var r=query(d,user,"",1,10,id,null);var items=(List<?>)r.get("items");if(items.isEmpty())throw missing();var item=cast(items.getFirst());var values=cast(item.get("values"));return Map.of("item",item,"fields",fields(d).stream().filter(f->values.containsKey(f.get("key"))).toList());
 }
 Map<String,Object> directory(String kind,String user,String q,int page,int size,String record,boolean detail){
  s.require(user,kind.equals("role")?"permissions:read":"directory:select");if(detail&&kind.equals("person"))s.require(user,"directory:read");
  String cols,from,order,idExpr;var fields=new ArrayList<Map<String,Object>>();fields.add(f("name",kind.equals("person")?"姓名":"名称","text"));
  switch(kind){
   case "person"->{cols="u.username AS id,u.display_name AS name,u.org_id AS department_id,o.name AS department_name,coalesce(p.names,'') AS position_names,coalesce(u.work_contact->>'employeeNo','') AS employee_no";from="FROM app_user u JOIN active_org o ON o.id=u.org_id LEFT JOIN LATERAL (SELECT string_agg(ap.name,'、' ORDER BY ap.name) AS names FROM user_position up JOIN app_position ap ON ap.id=up.position_id JOIN active_org ao ON ao.id=ap.org_id WHERE up.username=u.username AND ap.enabled) p ON true WHERE u.enabled";order="u.display_name,u.username";idExpr="u.username";fields.addAll(List.of(f("department","所属部门","department"),f("position_names","岗位","text"),f("employee_no","工号","text")));if(detail){cols+=",(SELECT m.display_name FROM app_user m WHERE m.username=u.manager_username AND m.enabled) AS manager_name,(WITH RECURSIVE ancestors AS (SELECT id,parent_id,name,kind,0 AS depth FROM active_org WHERE id=u.org_id UNION ALL SELECT o.id,o.parent_id,o.name,o.kind,a.depth+1 FROM active_org o JOIN ancestors a ON a.parent_id=o.id) SELECT name FROM ancestors WHERE kind IN ('BRANCH','COMPANY') ORDER BY depth LIMIT 1) AS branch_name";fields.add(f("branch_name","所属分部","text"));fields.add(f("manager_name","直属上级","text"));}if(detail)for(String key:List.of("phone","mobile","email","location","jobTitle","jobGrade")){cols+=",coalesce(u.work_contact->>'"+key+"','') AS \""+key+"\"";fields.add(f(key,switch(key){case "phone"->"工作电话";case "mobile"->"工作手机";case "email"->"邮箱";case "location"->"办公地点";case "jobTitle"->"职务";default->"职级";},"text"));}}
   case "department"->{cols="o.id,o.name,o.kind,o.parent_id,p.name AS parent_name";from="FROM active_org o LEFT JOIN active_org p ON p.id=o.parent_id WHERE true";order="o.name,o.id";idExpr="o.id";fields.addAll(List.of(f("kind","组织类型","text"),f("parent","上级组织","department")));}
   case "position"->{cols="p.id,p.name,p.org_id AS department_id,o.name AS department_name";from="FROM app_position p JOIN active_org o ON o.id=p.org_id WHERE p.enabled";order="p.name,p.id";idExpr="p.id";fields.add(f("department","所属部门","department"));}
   case "role"->{cols="r.code AS id,r.name,r.description";from="FROM app_role r WHERE r.enabled";order="r.name,r.code";idExpr="r.code";fields.add(f("description","说明","text"));}
   default->throw bad("组织浏览框类型无效");
  }
  String name=kind.equals("person")?"concat_ws(' ',u.display_name,u.username,o.name,p.names,u.work_contact->>'employeeNo')":kind.equals("position")?"p.name":kind.equals("role")?"r.name":"o.name";
  from+=" AND (:q='' OR strpos(lower("+name+"),lower(:q))>0) AND (:record='' OR "+idExpr+"=:record)";var params=Map.of("q",q.trim(),"record",Objects.toString(record,""));
  long total=s.db.sql(ORGS+"SELECT count(*) "+from).params(params).query(Long.class).single();
  var rows=s.db.sql(ORGS+"SELECT "+cols+" "+from+" ORDER BY "+order+" LIMIT :limit OFFSET :offset").params(params).param("limit",size).param("offset",Pages.offset(page,size)).query().listOfRows();var items=new ArrayList<Map<String,Object>>();
  for(var row:rows){var values=new LinkedHashMap<>(row);if(row.get("department_id")!=null)values.put("department",Map.of("id",row.get("department_id"),"label",row.get("department_name")));if(row.get("parent_id")!=null)values.put("parent",Map.of("id",row.get("parent_id"),"label",row.get("parent_name")));items.add(Map.of("id",row.get("id"),"label",row.get("name"),"values",values));}
  var out=new LinkedHashMap<>(Pages.result(items,total,page,size));out.put("columns",fields);return out;
 }
 Map<String,Object> crm(Map<String,Object> d,String user,String q,int page,int size,String record,String customer){
  String kind=(String)d.get("sourceKey");crm.allow(kind,user,"read");List<Map<String,Object>> rows;long total;
  if(record!=null){var row=crm.record(kind,CrmService.uuid(record),user,false,false);if(Boolean.TRUE.equals(row.get("archived"))||row.get("pool_id")!=null)throw missing();rows=List.of(crm.view(row,user));total=1;}
  else{var r=crm.list(kind,user,q,"","all",customer==null?null:CrmService.uuid(customer),page,size,false,"");rows=((List<?>)r.get("items")).stream().map(ModelSchema::cast).toList();total=((Number)r.get("total")).longValue();}
  return crmRows(d,user,rows,total,page,size);
 }
 Map<String,Object> crmRows(Map<String,Object> d,String user,List<Map<String,Object>> rows,long total,int page,int size){
  var ids=rows.stream().map(r->(String)r.get("owner")).filter(Objects::nonNull).distinct().toList();var owners=new HashMap<String,Map<String,Object>>();
  if(!ids.isEmpty())for(var row:s.db.sql("SELECT u.username,u.display_name,u.org_id,o.name FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username IN (:ids)").param("ids",ids).query().listOfRows())owners.put((String)row.get("username"),row);
  var linkedValues=new HashMap<String,Object>();var items=new ArrayList<Map<String,Object>>();int days=((Number)crm.config("customer").get("followDays")).intValue();
  for(var row:rows){var values=new LinkedHashMap<>(cast(row.get("data")));values.put("id",row.get("id").toString());values.put("name",row.get("name"));values.put("status",row.get("status"));var owner=owners.get(row.get("owner"));if(owner!=null){values.put("owner",Map.of("id",owner.get("username"),"label",owner.get("display_name")));values.put("department",Map.of("id",owner.get("org_id"),"label",owner.get("name")));}
   for(var field:crm.fields((String)d.get("sourceKey")))if("reference".equals(field.get("type"))&&values.get(field.get("key"))!=null){String key=(String)field.get("key"),target=(String)field.get("ref"),rid=values.get(key).toString(),cacheKey=target+":"+rid;if(!linkedValues.containsKey(cacheKey)){try{var linked=crm.record(target,CrmService.uuid(rid),user,false,false);linkedValues.put(cacheKey,Map.of("id",rid,"label",linked.get("name")));}catch(org.springframework.web.server.ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;linkedValues.put(cacheKey,null);}}values.put(key,linkedValues.get(cacheKey));}
   Object last=row.get("last_follow_at");if(last!=null)values.put("last_follow_date",last.toString().substring(0,10));Object time=last==null?row.get("created_at"):last;values.put("overdue",time!=null&&java.time.LocalDate.parse(time.toString().substring(0,10)).isBefore(java.time.LocalDate.now().minusDays(days)));
   items.add(Map.of("id",row.get("id").toString(),"label",row.get("name"),"number",row.get("number"),"values",values));}
  var out=new LinkedHashMap<>(Pages.result(items,total,page,size));out.put("columns",d.get("fields"));return out;
 }
 public List<Map<String,Object>> lookup(Map<String,Object> d,String user,List<Map<String,Object>> filters,Set<String> needed){
  if("DIRECTORY".equals(d.get("sourceType"))){if(filters.size()!=1||!"id".equals(filters.getFirst().get("field"))||!"EQ".equals(filters.getFirst().get("op")))throw bad("组织内置来源请按对象 ID 精确匹配");return ((List<?>)query(d,user,"",1,10,String.valueOf(filters.getFirst().get("value")),null).get("items")).stream().map(ModelSchema::cast).toList();}
  if(!"CRM".equals(d.get("sourceType")))throw bad("此系统来源暂不支持条件联动");
  String kind=(String)d.get("sourceKey");crm.allow(kind,user,"read");var fs=new HashMap<String,Map<String,Object>>();fields(d).forEach(f->fs.put((String)f.get("key"),f));var checked=new HashSet<>(needed);filters.forEach(c->checked.add((String)c.get("field")));checked.remove("$record");checked.remove("$count");
  for(String key:checked){if(!fs.containsKey(key))throw bad("浏览框来源字段无效");var f=fs.get(key);String permission=catalog.fieldPermission(f,"read");if(permission!=null)s.require(user,permission);}
  var scope=crm.scope(user,false,"r",false);var params=new HashMap<>(scope.params());params.put("kind",kind);params.put("followDays",crm.config("customer").get("followDays"));String where="r.kind=:kind AND NOT r.archived AND r.pool_id IS NULL AND "+scope.sql();int i=0;
  for(var c:filters){String key=(String)c.get("field"),p="filter"+i++;String expression=switch(key){case "id"->"r.id::text";case "name"->"r.name";case "status"->"r.status";case "owner"->"r.owner";case "department"->"r.owner_org";case "last_follow_date"->"to_char(r.last_follow_at AT TIME ZONE 'Asia/Shanghai','YYYY-MM-DD')";case "overdue"->"(coalesce(r.last_follow_at,r.created_at)<now()-make_interval(days=>:followDays))::text";default->{params.put(p+"key",key);yield "person".equals(fs.get(key).get("type"))?"r.data->:"+p+"key->>'id'":"r.data->>:"+p+"key";}};
   Object value=DataLinkService.scalar(c.get("value"));if(value==null)return List.of();params.put(p,value.toString());String op=switch((String)c.get("op")){case "EQ"->"=";case "NE"->"<>";case "GT"->">";case "GE"->">=";case "LT"->"<";case "LE"->"<=";default->throw bad("来源查询条件无效");};if(Set.of("number","money","computed").contains(fs.get(key).get("type")))where+=" AND CAST("+expression+" AS numeric)"+op+"CAST(:"+p+" AS numeric)";else where+=" AND "+expression+op+":"+p;
  }
  var rows=s.db.sql("SELECT r.*,r.data::text AS data_json FROM crm_record r WHERE "+where+" ORDER BY r.number DESC LIMIT 1001").params(params).query().listOfRows();if(rows.size()>1000)throw bad("联动结果超过 1000 条，请缩小匹配范围");var visible=rows.stream().map(r->crm.view(r,user)).toList();return ((List<?>)crmRows(d,user,visible,rows.size(),1,1000).get("items")).stream().map(ModelSchema::cast).toList();
 }
 Map<String,Object> documents(String user,String q,int page,int size,String record){
  s.require(user,"documents:read");boolean edit=s.policy.permissions(user).contains("documents:write");String revision="CASE WHEN "+(edit?documents.editorSql():"false")+" THEN d.current_revision ELSE d.published_revision END";
  var result=Pages.query(s.db,"d.id,v.title AS label,v.revision","FROM enterprise_document d JOIN document_revision v ON v.document_id=d.id AND v.revision="+revision+" WHERE NOT d.archived AND "+documents.readSql()+" AND (:q='' OR strpos(lower(v.title),lower(:q))>0) AND (:record='' OR d.id::text=:record)","d.updated_at DESC,d.id",Map.of("u",user,"q",q,"record",Objects.toString(record,"")),page,size);
  for(Object raw:(List<?>)result.get("items")){var row=cast(raw);row.put("values",Map.of("name",row.get("label"),"revision",row.get("revision")));}var out=new LinkedHashMap<>(result);out.put("columns",List.of(f("name","标题","text"),f("revision","版本","number")));return out;
 }
}
