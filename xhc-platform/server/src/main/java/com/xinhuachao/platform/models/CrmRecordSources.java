package com.xinhuachao.platform.models;

import java.util.*;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.crm.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Registered CRM projection for configured sources; all queries use live CRM grants. */
@Service public class CrmRecordSources {
 final ModelService s;final CrmService crm;final CrmCatalog catalog;
 public CrmRecordSources(ModelService s,CrmService crm,CrmCatalog catalog){this.s=s;this.crm=crm;this.catalog=catalog;}
 static Map<String,Object> field(String key,String label,String type){return Map.of("key",key,"label",label,"type",type,"required",false,"width",1,"options",List.of());}
 public Map<String,Object> schema(String kind,String actor){
  crm.allow(kind,actor,"read");var fs=new ArrayList<Map<String,Object>>();
  for(var f:crm.fields(kind))if(Set.of("text","textarea","select","date","number","money","computed","files","reference","person").contains(f.get("type"))){var copy=new LinkedHashMap<>(field((String)f.get("key"),(String)f.get("label"),"computed".equals(f.get("type"))?"number":"files".equals(f.get("type"))?"attachment":(String)f.get("type")));copy.put("options",f.getOrDefault("options",List.of()));if("reference".equals(f.get("type")))copy.put("config",Map.of("source","CRM","target",f.get("ref")));fs.add(copy);}
  fs.addAll(List.of(field("record_id","记录 ID","text"),field("record_name","业务名称","text"),Map.of("key","record_status","label","业务状态","type","select","required",false,"width",1,"options",catalog.states(kind)),field("record_owner","负责人","person"),field("record_department","归属部门","department"),field("record_created","登记日期","date"),field("record_business_owner","业务归属人（回款取应收负责人）","person"),field("record_business_department","业务归属部门（回款取应收部门）","department"),field("record_customer","关联客户","reference")));
  if(kind.equals("opportunities"))fs.add(field("weighted_amount","预计金额 × 成交概率","money"));
  return Map.of("titleField","record_name","fields",fs,"columns",2);
 }
 public List<Map<String,Object>> options(String actor){var result=new ArrayList<Map<String,Object>>();for(String kind:catalog.kinds()){try{crm.allow(kind,actor,"read");result.add(Map.of("id",kind,"name",catalog.get(kind).get("name")));}catch(ResponseStatusException e){if(e.getStatusCode().value()!=403)throw e;}}return result;}
 public List<Map<String,Object>> query(Map<String,Object> q,Map<String,Object> input,String actor){
  String kind=(String)q.get("modelId");if(((Number)q.get("version")).intValue()!=1)throw bad("CRM 来源契约版本无效");var schema=schema(kind,actor);var grants=s.policy.permissions(actor);var scope=crm.scope(actor,false,"r",false);
  if(Boolean.TRUE.equals(q.get("requireAll"))&&(!grants.contains("crm:scope:all:read")||s.db.sql("SELECT security_level FROM app_user WHERE username=:u").param("u",actor).query(Integer.class).single()<100))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"本来源要求完整 CRM 数据范围和安全等级，不能用局部数据核算");
  var fs=new HashMap<String,Map<String,Object>>();fields(schema).forEach(f->fs.put((String)f.get("key"),f));var needed=new HashSet<String>();var params=new HashMap<>(scope.params());params.put("kind",kind);String where="r.kind=:kind AND NOT r.archived AND r.pool_id IS NULL AND "+scope.sql();int index=0;
  for(Object raw:(List<?>)q.get("conditions")){
   var c=cast(raw);String key=(String)c.get("field");needed.add(key);if(!fs.containsKey(key))throw bad("CRM 来源字段无效");String param="crmSource"+index++;String expr=expression(key,param,params);
   Object value=RecordSourceService.transform(c.containsKey("source")?("$record".equals(c.get("source"))?s.trace.context().get("recordId"):input.get(c.get("source"))):c.get("value"),Objects.toString(c.get("transform"),"NONE"));if(value==null)throw bad("CRM 取数条件不能为空");
   String comparison;if("IN".equals(c.get("op"))){if(!(value instanceof List<?> list)||list.isEmpty()||list.size()>20)throw bad("多选筛选需要 1–20 个值");params.put(param+"V",list.stream().map(Object::toString).toList());comparison=expr+" IN (:"+param+"V)";}else{
    params.put(param+"V",value.toString());String op=switch((String)c.get("op")){case "EQ"->"=";case "NE"->"<>";case "LT"->"<";case "LE"->"<=";case "GT"->">";case "GE"->">=";default->throw bad("CRM 比较条件无效");};comparison=Set.of("money","number").contains(fs.get(key).get("type"))?"CAST("+expr+" AS numeric)"+op+"CAST(:"+param+"V AS numeric)":expr+op+":"+param+"V";
   }where+=" AND ("+comparison+(Boolean.TRUE.equals(c.get("allowEmpty"))?" OR "+expr+" IS NULL OR "+expr+"=''":"")+")";
  }
  for(Object raw:(List<?>)q.getOrDefault("mappings",List.of())){var m=cast(raw);if(m.get("field") instanceof String f){if(!fs.containsKey(f))throw bad("CRM 带出字段无效");needed.add(f);}if("REFERENCE".equals(m.get("op")))needed.add("record_name");}
  String order="r.id";if(q.get("orderBy") instanceof String f){if(!fs.containsKey(f))throw bad("CRM 排序字段无效");needed.add(f);order=expression(f,"crmOrder",params)+" DESC NULLS LAST,r.id";}
  if(needed.contains("weighted_amount")){needed.add("amount");needed.add("probability");}
  for(var f:crm.fields(kind))if(needed.contains(f.get("key"))){String p=catalog.fieldPermission(f,"read");if(p!=null&&!grants.contains(p)||Set.of("amount","received","weighted_amount").contains(f.get("key"))&&!grants.contains("crm:financial:read"))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"CRM 取数包含不可见字段");}
  var rows=s.db.sql("SELECT r.id,r.name,r.status,r.owner,r.owner_org,r.customer_id,to_char(r.created_at AT TIME ZONE 'Asia/Shanghai','YYYY-MM-DD') AS created_date,r.data::text AS source_data,"+expression("record_business_owner","unused",params)+" AS business_owner,"+expression("record_business_department","unused",params)+" AS business_department,u.display_name,o.name AS org_name,c.name AS customer_name FROM crm_record r LEFT JOIN app_user u ON u.username=r.owner LEFT JOIN org_unit o ON o.id=r.owner_org LEFT JOIN crm_record c ON c.id=r.customer_id WHERE "+where+" ORDER BY "+order+" LIMIT 1001").params(params).query().listOfRows();if(rows.size()>1000)throw bad("CRM 取数超过 1000 条，请缩小期间或范围");
  var result=new ArrayList<Map<String,Object>>();for(var row:rows){var data=crm.parse(row.get("source_data"));data.put("record_id",row.get("id").toString());data.put("record_name",row.get("name"));data.put("record_status",row.get("status"));data.put("record_created",row.get("created_date"));data.put("record_owner",selection(row.get("owner"),row.get("display_name")));data.put("record_department",selection(row.get("owner_org"),row.get("org_name")));data.put("record_customer",selection(row.get("customer_id"),row.get("customer_name")));data.put("record_business_owner",selection(row.get("business_owner"),row.get("business_owner")));data.put("record_business_department",selection(row.get("business_department"),row.get("business_department")));
   if(needed.contains("weighted_amount")){if(data.get("amount")==null||data.get("probability")==null)throw bad("商机预测缺少金额或成交概率，请先核对来源");data.put("weighted_amount",new BigDecimal(data.get("amount").toString()).multiply(new BigDecimal(data.get("probability").toString())).movePointLeft(2).setScale(2,java.math.RoundingMode.HALF_UP));}
   for(var f:crm.fields(kind))if(needed.contains(f.get("key"))&&"reference".equals(f.get("type"))&&data.get(f.get("key"))!=null){var linked=crm.record((String)f.get("ref"),CrmService.uuid(data.get(f.get("key"))),actor,false,false);data.put((String)f.get("key"),selection(linked.get("id"),linked.get("name")));}
   data.keySet().retainAll(needed);result.add(Map.of("id",row.get("id"),"label",row.get("name"),"data",data));
  }return result;
 }
 static Object selection(Object id,Object label){return id==null?null:Map.of("id",id.toString(),"label",Objects.toString(label,id.toString()));}
 static String expression(String key,String param,Map<String,Object> params){return switch(key){case "record_business_owner"->"CASE WHEN r.kind='payments' THEN (SELECT ar.owner FROM crm_record ar WHERE ar.id::text=r.data->>'receivable') ELSE r.owner END";case "record_business_department"->"CASE WHEN r.kind='payments' THEN (SELECT ar.owner_org FROM crm_record ar WHERE ar.id::text=r.data->>'receivable') ELSE r.owner_org END";case "record_id"->"r.id::text";case "record_name"->"r.name";case "record_status"->"r.status";case "record_owner"->"r.owner";case "record_department"->"r.owner_org";case "record_customer"->"r.customer_id::text";case "record_created"->"to_char(r.created_at AT TIME ZONE 'Asia/Shanghai','YYYY-MM-DD')";case "weighted_amount"->"(((r.data->>'amount')::numeric*(r.data->>'probability')::numeric/100)::text)";default->{params.put(param,key);yield "r.data->>:"+param;}};}
}
