package com.xinhuachao.platform.crm;

import java.util.*;
import java.math.*;
import java.time.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.*;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@Service
public class CrmService {
 final JdbcClient db;final ObjectMapper json;final AccessPolicy policy;final AuditService audit;final CrmCatalog catalog;
 public CrmService(JdbcClient db,ObjectMapper json,AccessPolicy policy,AuditService audit,CrmCatalog catalog){this.db=db;this.json=json;this.policy=policy;this.audit=audit;this.catalog=catalog;}
 @SuppressWarnings("unchecked") public Map<String,Object> parse(Object raw){return raw==null?new LinkedHashMap<>():json.readValue(raw.toString(),Map.class);}
 public Map<String,Object> config(String key){return parse(db.sql("SELECT data::text FROM crm_config WHERE key=:k").param("k",key).query(String.class).single());}
 public void require(String actor,String...permissions){var grants=policy.permissions(actor);for(var p:permissions)if(!grants.contains(p))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有此 CRM 操作权限");}
 public void allow(String kind,String actor,String action){catalog.get(kind);require(actor,"crm:"+kind+":read");if(!action.equals("read"))require(actor,"crm:"+kind+":"+action);}
 public record Scope(String sql,Map<String,Object> params){}
 public Scope scope(String actor,boolean edit,String alias,boolean pool){
  var grants=policy.permissions(actor);String op=edit?"edit":"read";
  var person=db.sql("SELECT org_id,security_level FROM app_user WHERE username=:u AND enabled").param("u",actor).query().singleRow();
  var params=new HashMap<String,Object>();params.put("actor",actor);params.put("org",person.get("org_id"));params.put("level",person.get("security_level"));
  String ownership=alias+".owner=:actor OR EXISTS(SELECT 1 FROM crm_member cm WHERE cm.username=:actor AND cm.customer_id=CASE WHEN "+alias+".kind='customers' THEN "+alias+".id ELSE "+alias+".customer_id END"+(edit?" AND cm.can_edit":"")+")";
  if(grants.contains("crm:scope:all:"+op))ownership="true";
  else if(grants.contains("crm:scope:department:"+op))ownership+=" OR "+alias+".owner_org=:org";
  ownership+=" OR EXISTS(SELECT 1 FROM crm_record pc WHERE pc.id="+alias+".customer_id AND pc.owner=:actor AND NOT pc.archived AND pc.pool_id IS NULL)";
  if(!edit)ownership+=" OR "+alias+".kind='products'";
  if(pool&&!edit&&grants.contains("crm:pool:read"))ownership+=" OR EXISTS(SELECT 1 FROM crm_pool cp WHERE cp.id="+alias+".pool_id AND cp.enabled AND (cp.department_id IS NULL OR cp.department_id=:org))";
  String customer="("+alias+".customer_id IS NULL OR EXISTS(SELECT 1 FROM crm_record c WHERE c.id="+alias+".customer_id AND c.security_level<=:level AND c.pool_id IS NULL AND NOT c.archived AND (c.owner=:actor OR EXISTS(SELECT 1 FROM crm_member cm WHERE cm.customer_id=c.id AND cm.username=:actor)"+(grants.contains("crm:scope:all:read")?" OR true":grants.contains("crm:scope:department:read")?" OR c.owner_org=:org":"")+")))";
  return new Scope(alias+".security_level<=:level AND ("+ownership+") AND "+customer,params);
 }
 public Map<String,Object> raw(UUID id){return db.sql("SELECT *,data::text AS data_json FROM crm_record WHERE id=:id").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->missing());}
 public Map<String,Object> record(String kind,UUID id,String actor,boolean edit,boolean lock){
  allow(kind,actor,edit?"edit":"read");var scope=scope(actor,edit,"r",!edit);
  if(lock){var before=record(kind,id,actor,edit,false);Object parent=kind.equals("customers")?id:before.get("customer_id");if(parent!=null)policy.lockCommand("crm-customer:"+parent);}
  return db.sql("SELECT r.*,r.data::text AS data_json FROM crm_record r WHERE r.id=:id AND r.kind=:kind AND "+scope.sql()+(lock?" FOR UPDATE OF r":"")).params(scope.params()).param("id",id).param("kind",kind).query().listOfRows().stream().findFirst().orElseThrow(()->missing());
 }
 @SuppressWarnings("unchecked") public List<Map<String,Object>> fields(String kind){
  var result=new ArrayList<>(catalog.fields(kind));var custom=ModelSchema.cast(config("objects").get("fields"));if(custom.get(kind) instanceof List<?> extra)extra.forEach(f->result.add(ModelSchema.cast(f)));return result;
 }
 public List<Map<String,Object>> metadata(String actor){var grants=policy.permissions(actor);var custom=ModelSchema.cast(config("objects").get("fields"));var result=new ArrayList<Map<String,Object>>();for(String k:catalog.kinds())if(grants.contains("crm:"+k+":read")){
  var item=new LinkedHashMap<>(catalog.get(k));var allFields=new ArrayList<>(catalog.fields(k));if(custom.get(k) instanceof List<?> extra)extra.forEach(f->allFields.add(ModelSchema.cast(f)));item.put("fields",allFields.stream().filter(f->readable(f,grants)).map(f->{var out=new LinkedHashMap<>(f);String p=catalog.fieldPermission(f,"write");out.put("readOnly","computed".equals(f.get("type"))||(p!=null&&!grants.contains(p)));return out;}).toList());
  item.put("actions",List.of("create","edit","archive","export").stream().filter(a->grants.contains("crm:"+k+":"+a)).toList());result.add(item);
 }return result;}
 boolean readable(Map<String,Object> f,Set<String> grants){String p=catalog.fieldPermission(f,"read");return p==null||grants.contains(p);}
 public Map<String,Object> view(Map<String,Object> row,String actor){return view(row,actor,fields((String)row.get("kind")));}
 public Map<String,Object> view(Map<String,Object> row,String actor,List<Map<String,Object>> visibleFields){
  var result=new LinkedHashMap<>(row);result.remove("data_json");var grants=policy.permissions(actor);String kind=(String)row.get("kind");var data=parse(row.get("data_json"));
  for(var f:visibleFields)if(!readable(f,grants))data.remove(f.get("key"));
  boolean poolRestricted=row.get("pool_id")!=null&&!grants.contains("crm:scope:all:read")&&!Objects.equals(row.get("owner"),actor);
  if(poolRestricted)data.keySet().retainAll(Set.of("industry","level","region","source","tags"));
  result.put("poolRestricted",poolRestricted);result.put("data",data);result.put("code","CRM-"+String.format("%06d",((Number)row.get("number")).longValue()));return result;
 }
 public String followupSql(Map<String,Object> params){var configuration=config("customer");params.put("followDays",((Number)configuration.get("followDays")).intValue());params.put("followPolicy",json.writeValueAsString(configuration.getOrDefault("followDaysByLevel",Map.of())));String days="coalesce((CAST(:followPolicy AS jsonb)->>(r.data->>'level'))::int,:followDays)";return "CASE WHEN nullif(r.data->>'next_follow','') IS NOT NULL THEN CASE WHEN r.data->>'next_follow'<to_char(current_date,'YYYY-MM-DD') THEN 'overdue' WHEN r.data->>'next_follow'=to_char(current_date,'YYYY-MM-DD') THEN 'due' ELSE 'scheduled' END WHEN r.last_follow_at IS NULL THEN 'unfollowed' WHEN r.last_follow_at<now()-make_interval(days=>"+days+") THEN 'overdue' ELSE 'normal' END";}
 public String incompleteSql(String actor){var grants=policy.permissions(actor);var keys=fields("customers").stream().filter(f->Set.of("industry","region","phone","contact").contains(f.get("key"))&&readable(f,grants)).map(f->"nullif(r.data->>'"+f.get("key")+"','') IS NULL").toList();return keys.isEmpty()?"false":"("+String.join(" OR ",keys)+")";}
 public Map<String,Object> list(String kind,String actor,String q,String status,String tab,UUID customer,int page,int size,boolean archived,String level){
  return list(kind,actor,q,status,tab,customer,page,size,archived,level,"true",Map.of());
 }
 /** Internal trusted clause only, intersected with ordinary CRM authorization. */
 public Map<String,Object> list(String kind,String actor,String q,String status,String tab,UUID customer,int page,int size,boolean archived,String level,String additional,Map<String,Object> additionalParams){
  allow(kind,actor,"read");Pages.validate(page,size);if(level.length()>80||q.length()>100||status.length()>40||!Set.of("all","mine","shared","overdue","due","unfollowed","incomplete","pool","myFollowDue","myCollectionDue").contains(tab))throw bad("筛选条件无效");if(customer!=null)record("customers",customer,actor,false,false);
  var scope=scope(actor,false,"r",true);var params=new HashMap<>(scope.params());params.putAll(additionalParams);params.put("kind",kind);params.put("q",q.trim());params.put("status",status);params.put("archived",archived);params.put("customerLevel",level);
  String filter="r.kind=:kind AND r.archived=:archived AND "+scope.sql()+" AND "+(q.isBlank()?"true":searchPredicate(kind,actor,params))+" AND (:status='' OR r.status=:status) AND (:customerLevel='' OR r.data->>'level'=:customerLevel)";
  filter+=" AND ("+additional+")";
  if(customer!=null){filter+=" AND r.customer_id=:customer";params.put("customer",customer);}
  if(Set.of("mine","myFollowDue","myCollectionDue").contains(tab))filter+=" AND r.owner=:actor";
  if(tab.equals("myFollowDue")){
   if(!kind.equals("customers"))throw bad("待跟进只适用于客户");
   filter+=" AND ("+followupSql(params)+") IN ('overdue','due','unfollowed')";
  }
  if(tab.equals("myCollectionDue")){
   if(!kind.equals("receivables"))throw bad("回款提醒只适用于应收");
   var grants=policy.permissions(actor);
   if(fields(kind).stream().noneMatch(f->"due_date".equals(f.get("key"))&&readable(f,grants)))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN,"无权查看到期日期");
   var today=LocalDate.now(java.time.ZoneId.of("Asia/Shanghai"));
   params.put("dueThrough",today.plusDays(((Number)config("trade").get("remindDays")).intValue()).toString());
   filter+=" AND r.status NOT IN ('已结清','已取消') AND nullif(r.data->>'due_date','')<=:dueThrough";
  }
  if(tab.equals("shared"))filter+=" AND r.owner<>:actor AND EXISTS(SELECT 1 FROM crm_member m WHERE m.customer_id=CASE WHEN r.kind='customers' THEN r.id ELSE r.customer_id END AND m.username=:actor)";
  if(tab.equals("pool"))filter+=" AND r.pool_id IS NOT NULL";else if(kind.equals("customers"))filter+=" AND r.pool_id IS NULL";
  String followup=followupSql(params);if(Set.of("overdue","due","unfollowed").contains(tab)){params.put("followup",tab);filter+=" AND ("+followup+")=:followup";}if(tab.equals("incomplete"))filter+=" AND "+(kind.equals("customers")?incompleteSql(actor):"false");
  params.put("followDays",((Number)config("customer").get("followDays")).intValue());
  String from=" FROM crm_record r LEFT JOIN app_user u ON u.username=r.owner LEFT JOIN crm_record c ON c.id=r.customer_id LEFT JOIN crm_pool p ON p.id=r.pool_id WHERE "+filter;
  long total=db.sql("SELECT count(*)"+from).params(params).query(Long.class).single();
  var rows=db.sql("SELECT r.*,("+followup+") AS followup_state,r.data::text AS data_json,u.display_name AS owner_name,c.name AS customer_name,p.name AS pool_name"+from+" ORDER BY r.number DESC LIMIT :lim OFFSET :off").params(params).param("lim",size).param("off",Pages.offset(page,size)).query().listOfRows();
  var visibleFields=fields(kind);return Pages.result(rows.stream().map(r->view(r,actor,visibleFields)).toList(),total,page,size);
 }
 /** Search only current readable projections; use the same predicate before count and pagination. */
 String searchPredicate(String kind,String actor,Map<String,Object> params){
  var grants=policy.permissions(actor);var terms=new ArrayList<String>();
  for(String expression:List.of("r.name","r.number::text","'CRM-'||lpad(r.number::text,6,'0')","r.status","u.display_name","c.name"))terms.add(contains(expression));
  String unrestricted=grants.contains("crm:scope:all:read")?"true":"(r.pool_id IS NULL OR r.owner=:actor)";
  int i=0;for(var field:fields(kind)){if(!readable(field,grants))continue;String key=(String)field.get("key"),type=(String)field.get("type"),p="crmSearchField"+i++;
   if(!Set.of("text","textarea","select","date","number","money","computed","person").contains(type))continue;
   params.put(p,key);String expression=type.equals("person")?"r.data->:"+p+"->>'label'":"r.data->>:"+p;
   String match=contains(expression);if(type.equals("person"))match+=" OR EXISTS(SELECT 1 FROM app_user sp WHERE sp.username=r.data->:"+p+"->>'id' AND sp.enabled AND "+contains("sp.display_name")+")";
   if(Set.of("phone","mobile","telephone","fax").contains(key))match+=" OR (length(regexp_replace(:q,'[^0-9]','','g'))>=3 AND strpos(regexp_replace("+expression+",'[^0-9]','','g'),regexp_replace(:q,'[^0-9]','','g'))>0)";
   terms.add("("+(Set.of("industry","level","region","source","tags").contains(key)?"true":unrestricted)+" AND ("+match+"))");
  }
  if(kind.equals("customers")&&grants.contains("crm:contacts:read")){
   var contactScope=scope(actor,false,"sc",false);var contactTerms=new ArrayList<String>();contactTerms.add(contains("sc.name"));int j=0;
   for(var field:fields("contacts")){if(!readable(field,grants)||!Set.of("text","textarea","select","date").contains(field.get("type")))continue;String p="contactSearchField"+j++;params.put(p,field.get("key"));contactTerms.add(contains("sc.data->>:"+p));}
   terms.add("("+unrestricted+" AND EXISTS(SELECT 1 FROM crm_record sc WHERE sc.customer_id=r.id AND sc.kind='contacts' AND NOT sc.archived AND "+contactScope.sql()+" AND ("+String.join(" OR ",contactTerms)+")))");
  }
  if(grants.contains("crm:contact:read")&&grants.contains("crm:financial:read"))terms.add("("+unrestricted+" AND r.owner_pending AND EXISTS(SELECT 1 FROM crm_source_import si WHERE si.record_id=r.id AND "+contains("si.source_owner_name")+"))");
  return "("+String.join(" OR ",terms)+")";
 }
 static String contains(String expression){return "strpos(lower(coalesce("+expression+",'')),lower(:q))>0";}
 public Map<String,Object> stats(String kind,String actor,boolean pool){
  allow(kind,actor,"read");var scope=scope(actor,false,"r",true);int days=((Number)config("customer").get("followDays")).intValue();
  String filter=" FROM crm_record r WHERE NOT r.archived AND r.kind=:kind AND "+scope.sql()+(kind.equals("customers")?(pool?" AND r.pool_id IS NOT NULL":" AND r.pool_id IS NULL"):"");
  var params=new HashMap<>(scope.params());String follow=followupSql(params);var result=db.sql("SELECT count(*) AS total,count(*) FILTER(WHERE r.owner=:actor) AS mine,count(*) FILTER(WHERE r.data->>'level' LIKE 'A%') AS important,count(*) FILTER(WHERE ("+follow+")='overdue') AS overdue,count(*) FILTER(WHERE ("+follow+")='due') AS due,count(*) FILTER(WHERE ("+follow+")='unfollowed') AS unfollowed,count(*) FILTER(WHERE "+(kind.equals("customers")?incompleteSql(actor):"false")+") AS incomplete,count(*) FILTER(WHERE r.created_at>=date_trunc('month',now())) AS month_new"+filter).params(params).param("kind",kind).query().singleRow();
  result.put("followDays",days);return result;
 }
 public Map<String,Object> detail(String kind,UUID id,String actor){var row=record(kind,id,actor,false,false);var out=view(row,actor);if(Boolean.TRUE.equals(out.get("poolRestricted"))){out.put("history",List.of());out.put("approvals",List.of());out.put("members",List.of());out.put("canEdit",false);return out;}try{record(kind,id,actor,true,false);out.put("canEdit",!Boolean.TRUE.equals(row.get("archived")));}catch(ResponseStatusException e){out.put("canEdit",false);}out.put("history",db.sql("SELECT actor_name,action,summary,created_at FROM audit_event WHERE object_type='crm-record' AND resource_id=:id AND stage='BUSINESS' ORDER BY id DESC LIMIT 50").param("id",id.toString()).query().listOfRows());
  out.put("approvals",db.sql("SELECT a.id,a.record_version,a.run_id,r.status,a.created_at FROM crm_approval a LEFT JOIN workflow_run r ON r.id=a.run_id WHERE a.record_id=:id ORDER BY a.created_at DESC LIMIT 20").param("id",id).query().listOfRows());
  if(kind.equals("customers"))out.put("members",db.sql("SELECT m.username,m.can_edit,u.display_name FROM crm_member m JOIN app_user u ON u.username=m.username WHERE customer_id=:id ORDER BY m.username").param("id",id).query().listOfRows());return out;
 }
 public void unlocked(Map<String,Object> row){
  if(Boolean.TRUE.equals(row.get("archived")))throw conflict("已归档记录不可修改");
  if(db.sql("SELECT EXISTS(SELECT 1 FROM crm_approval a JOIN workflow_run w ON w.id=a.run_id WHERE a.record_id=:id AND w.status IN ('PENDING','RETURNED'))").param("id",row.get("id")).query(Boolean.class).single())throw conflict("存在未结束审批，请先处理审批或终结申请");
  if(Set.of("已通过","已确认","履行中","已完成","已交付","已结清","已开票","已登记","已作废","已取消","已转化").contains(row.get("status")))throw conflict("已确认或完成的业务不可直接修改，请使用受控业务操作");
 }
 public static ResponseStatusException conflict(String message){return new ResponseStatusException(HttpStatus.CONFLICT,message);}
 public static UUID uuid(Object raw){try{return UUID.fromString(raw.toString());}catch(Exception e){throw bad("关联标识无效");}}
 public static String text(Object raw,int limit,boolean required){if(raw==null){if(required)throw bad("请填写必填字段");return "";}if(!(raw instanceof String s)||s.length()>limit||s.indexOf('\0')>=0)throw bad("文本类型或长度无效");s=s.trim();if(required&&s.isBlank())throw bad("请填写必填字段");return s;}
 public static BigDecimal decimal(Object raw,int scale){try{var d=new BigDecimal(raw.toString()).setScale(scale,RoundingMode.UNNECESSARY);if(d.signum()<0||d.compareTo(new BigDecimal("999999999999.99"))>0)throw bad("数值超出范围");return d;}catch(Exception e){throw bad("数值精度或范围无效");}}
 public Map<String,Object> normalize(String kind,Map<String,Object> input,Map<String,Object> previous,String actor,UUID customer){
  var fs=fields(kind);var keys=fs.stream().map(f->(String)f.get("key")).toList();if(input==null||!keys.containsAll(input.keySet()))throw bad("包含未知 CRM 字段");
  var grants=policy.permissions(actor);var data=new LinkedHashMap<>(previous);
  for(var f:fs){String key=(String)f.get("key"),type=(String)f.get("type");Object value=input.containsKey(key)?input.get(key):previous.get(key);boolean required=Boolean.TRUE.equals(f.get("required"));
   String permission=catalog.fieldPermission(f,"write");if(permission!=null&&!grants.contains(permission)&&input.containsKey(key)&&!ModelSchema.equivalent(input.get(key),previous.get(key)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"包含没有编辑权限的字段");
   if(type.equals("computed"))continue;
   if(value==null||value instanceof String s&&s.isBlank()){if(required)throw bad(f.get("label")+"不能为空");data.put(key,type.equals("files")?List.of():null);continue;}
   switch(type){
    case "text","textarea"->value=text(value,type.equals("textarea")?4000:200,required);
    case "date"->{try{value=LocalDate.parse(text(value,10,true)).toString();}catch(Exception e){throw bad(f.get("label")+"日期无效");}}
    case "select"->{if(!(f.get("options") instanceof List<?> opts)||!opts.contains(value))throw bad(f.get("label")+"选项无效");}
    case "number","money"->{value=decimal(value,type.equals("money")?2:4);if(Set.of("probability","score","tax_rate").contains(key)&&((BigDecimal)value).compareTo(new BigDecimal("100"))>0)throw bad(f.get("label")+"不能超过100");if(key.equals("quantity")&&((BigDecimal)value).signum()<=0)throw bad("数量必须大于0");}
    case "person"->{require(actor,"directory:select","browser:sys_person:use");if(!(value instanceof Map<?,?> ref)||!(ref.get("id") instanceof String person)||!ref.keySet().equals(Set.of("id","label")))throw bad("请选择企业通讯录人员");var names=db.sql("SELECT u.display_name FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:id AND u.enabled AND o.enabled").param("id",person).query(String.class).list();if(names.isEmpty())throw bad("所选人员已不可用");value=Map.of("id",person,"label",names.getFirst());}
    case "reference"->{UUID id=uuid(value);String target=(String)f.get("ref");var ref=record(target,id,actor,false,false);if(Boolean.TRUE.equals(ref.get("archived")))throw bad("不能关联已归档记录");if(customer!=null&&ref.get("customer_id")!=null&&!customer.equals(ref.get("customer_id")))throw bad("关联单据所属客户不一致");value=id.toString();}
    case "items"->{if(!ModelSchema.equivalent(value,previous.get(key)))value=normalizeItems(value,actor);}
    case "files"->{if(!(value instanceof List<?> list)||list.size()>20)throw bad("附件最多20个");var out=new ArrayList<Map<String,Object>>();for(var raw:list){if(!(raw instanceof Map<?,?> m))throw bad("附件结构无效");UUID id=uuid(m.get("id"));var found=db.sql("SELECT id,name AS label,owner FROM business_file WHERE purpose='BUSINESS' AND id=:id").param("id",id).query().listOfRows();if(found.isEmpty())throw missing();boolean old=previous.get(key) instanceof List<?> oldFiles&&oldFiles.stream().anyMatch(x->x instanceof Map<?,?> mf&&id.toString().equals(Objects.toString(mf.get("id"))));if(!found.getFirst().get("owner").equals(actor)&&!old)throw missing();out.add(Map.of("id",id.toString(),"label",found.getFirst().get("label")));}value=out;}
    default->throw bad("不支持的 CRM 字段类型");
   }data.put(key,value);
  }
  if(kind.equals("customers")){String code=Objects.toString(data.get("credit_code"),"").toUpperCase(Locale.ROOT);if(!code.isEmpty()&&!code.matches("[0-9A-Z]{18}"))throw bad("统一社会信用代码应为18位");data.put("credit_code",code);}
  if(kind.equals("service")&&data.get("due_date")==null){int days=((Number)config("service").get("高".equals(data.get("priority"))?"highPriorityDays":"normalPriorityDays")).intValue();data.put("due_date",LocalDate.now().plusDays(days).toString());}
  if(kind.equals("products"))data.put("sku",text(data.get("sku"),80,true).toUpperCase(Locale.ROOT));
  if(kind.equals("quotes")||kind.equals("orders")){BigDecimal total=BigDecimal.ZERO;for(var raw:(List<?>)data.get("items"))total=total.add(new BigDecimal(ModelSchema.cast(raw).get("total").toString()));data.put("amount",total.setScale(2,RoundingMode.HALF_UP));}
  if(kind.equals("receivables")){data.put("received",previous.getOrDefault("received",BigDecimal.ZERO));if(decimal(data.get("amount"),2).compareTo(decimal(data.get("received"),2))<0)throw conflict("应收计划金额不能低于已登记回款");}
  if(kind.equals("quotes"))data.put("revision",previous.getOrDefault("revision",BigDecimal.ONE));
  if(data.get("start_date")!=null&&data.get("end_date")!=null&&data.get("start_date").toString().compareTo(data.get("end_date").toString())>0)throw bad("结束日期不能早于开始日期");
  return data;
 }
 private List<Map<String,Object>> normalizeItems(Object raw,String actor){
  require(actor,"crm:financial:write","crm:financial:read");if(!(raw instanceof List<?> rows)||rows.isEmpty()||rows.size()>100)throw bad("明细需要1到100行");var result=new ArrayList<Map<String,Object>>();
  for(var item:rows){if(!(item instanceof Map<?,?>))throw bad("明细格式无效");var in=ModelSchema.cast(item);if(!Set.of("product","label","quantity","price","discount","tax","total").containsAll(in.keySet()))throw bad("未知明细字段");UUID product=uuid(in.get("product"));var p=record("products",product,actor,false,false);if(!"在售".equals(p.get("status"))||Boolean.TRUE.equals(p.get("archived")))throw bad("明细产品已停用或归档");BigDecimal quantity=decimal(in.get("quantity"),4),price=decimal(in.get("price"),2),discount=decimal(in.getOrDefault("discount",0),2),tax=decimal(in.getOrDefault("tax",0),2);if(quantity.signum()<=0||discount.compareTo(new BigDecimal("100"))>0||tax.compareTo(new BigDecimal("100"))>0)throw bad("数量、折扣或税率无效");BigDecimal total=quantity.multiply(price).multiply(BigDecimal.ONE.subtract(discount.movePointLeft(2))).multiply(BigDecimal.ONE.add(tax.movePointLeft(2))).setScale(2,RoundingMode.HALF_UP);if(total.compareTo(new BigDecimal("999999999999.99"))>0)throw bad("明细金额超限");result.add(Map.of("product",product.toString(),"label",p.get("name"),"quantity",quantity,"price",price,"discount",discount,"tax",tax,"total",total));}
  return result;
 }
 public void references(UUID id,String kind,Map<String,Object> data){
  db.sql("DELETE FROM crm_reference WHERE record_id=:id").param("id",id).update();db.sql("DELETE FROM crm_file WHERE record_id=:id").param("id",id).update();
  for(var f:fields(kind)){String key=(String)f.get("key");Object value=data.get(key);if(value==null)continue;
   if(f.get("type").equals("reference"))link(id,key,uuid(value));
   if(f.get("type").equals("items"))for(var row:(List<?>)value)link(id,key,uuid(ModelSchema.cast(row).get("product")));
   if(f.get("type").equals("files"))for(var file:(List<?>)value)db.sql("INSERT INTO crm_file(record_id,file_id) VALUES (:id,:file) ON CONFLICT DO NOTHING").param("id",id).param("file",uuid(ModelSchema.cast(file).get("id"))).update();
  }
 }
 private void link(UUID id,String field,UUID target){db.sql("INSERT INTO crm_reference(record_id,field_key,target_id) VALUES (:id,:field,:target) ON CONFLICT DO NOTHING").param("id",id).param("field",field).param("target",target).update();}
 private Object canonical(Object value){if(value instanceof Map<?,?> m){var out=new TreeMap<String,Object>();m.forEach((k,v)->out.put(k.toString(),canonical(v)));return out;}if(value instanceof List<?> l)return l.stream().map(this::canonical).toList();return value;}
 public void parentCycle(UUID id,Map<String,Object> data){if(data.get("parent_customer")==null)return;UUID parent=uuid(data.get("parent_customer"));if(parent.equals(id)||db.sql("WITH RECURSIVE tree AS (SELECT id,data->>'parent_customer' AS parent FROM crm_record WHERE id=:p UNION SELECT c.id,c.data->>'parent_customer' FROM crm_record c JOIN tree t ON c.id::text=t.parent) SELECT EXISTS(SELECT 1 FROM tree WHERE id=:id)").param("p",parent).param("id",id).query(Boolean.class).single())throw bad("集团客户关系不能循环");}
 public String fingerprint(Object data){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(json.writeValueAsString(canonical(data)).getBytes(StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}}
 public UUID replay(String actor,UUID request,String operation,String fingerprint){policy.lockCommand("crm:"+actor+":"+request);var found=db.sql("SELECT * FROM crm_command WHERE actor=:a AND request_key=:r").param("a",actor).param("r",request).query().listOfRows();if(found.isEmpty())return null;var row=found.getFirst();if(!operation.equals(row.get("operation"))||!fingerprint.equals(row.get("fingerprint")))throw conflict("幂等请求已用于不同内容");AuditContext.detail("idempotentReplay",true);return (UUID)row.get("result_id");}
 public void remember(String actor,UUID request,String operation,String fingerprint,UUID id){db.sql("INSERT INTO crm_command(actor,request_key,operation,fingerprint,result_id) VALUES (:a,:r,:o,:f,:id)").param("a",actor).param("r",request).param("o",operation).param("f",fingerprint).param("id",id).update();}
 public void event(String action,UUID id,int before,int after,Map<String,Object> extra){audit.record(op("business","CRM","crm:"+action,"CRM "+action,"crm-record",id.toString()),"CRM 业务记录",List.of(AuditService.change("version","版本",before,after)),extra);}
 public String normalizeName(String name){return name.replaceAll("[\\s\\u3000]","").toLowerCase(Locale.ROOT);}
 public void customerLock(UUID customer,String actor){if(customer!=null){var c=record("customers",customer,actor,false,true);if(Boolean.TRUE.equals(c.get("archived"))||c.get("pool_id")!=null)throw conflict("客户已归档或在公海，请先领取有效客户");}}
 public record Write(UUID requestId,Integer version,String name,UUID customerId,int securityLevel,Map<String,Object> data){}
 public Map<String,Object> create(String kind,Write in,String actor){
  policy.lockUse();allow(kind,actor,"create");if(in.requestId()==null||in.data()==null)throw bad("缺少请求标识或业务字段");String fingerprint=fingerprint(List.of(kind,Objects.toString(in.name(),""),Objects.toString(in.customerId(),""),in.securityLevel(),new TreeMap<>(in.data())));UUID replay=replay(actor,in.requestId(),"create:"+kind,fingerprint);if(replay!=null)return detail(kind,replay,actor);
  String name=text(in.name(),180,true);if(kind.equals("customers"))policy.lockCommand("crm-customer-identity");customerLock(in.customerId(),actor);if(Boolean.TRUE.equals(catalog.get(kind).get("customerRequired"))&&in.customerId()==null)throw bad("请选择关联客户");
  var input=new LinkedHashMap<>(in.data());if(kind.equals("customers"))input.putIfAbsent("level",config("customer").get("defaultLevel"));var data=normalize(kind,input,Map.of(),actor,in.customerId());UUID id=UUID.randomUUID();var person=db.sql("SELECT org_id,security_level FROM app_user WHERE username=:u").param("u",actor).query().singleRow();if(in.securityLevel()<0||in.securityLevel()>((Number)person.get("security_level")).intValue())throw bad("记录安全等级超出当前人员等级");
  if(kind.equals("customers")){policy.lockCommand("crm-customer-identity");parentCycle(id,data);}
  db.sql("INSERT INTO crm_record(id,kind,name,normalized_name,data,status,owner,owner_org,customer_id,security_level,created_by) VALUES (:id,:kind,:name,:normal,CAST(:data AS jsonb),:status,:u,:org,:customer,:level,:u)").param("id",id).param("kind",kind).param("name",name).param("normal",normalizeName(name)).param("data",json.writeValueAsString(data)).param("status",catalog.states(kind).getFirst()).param("u",actor).param("org",person.get("org_id")).param("customer",in.customerId()).param("level",in.securityLevel()).update();
  references(id,kind,data);if(kind.equals("payments"))applyPayment(raw(id),actor,false);
  remember(actor,in.requestId(),"create:"+kind,fingerprint,id);event("create",id,0,1,Map.of("kind",kind));return detail(kind,id,actor);
 }
 public Map<String,Object> update(String kind,UUID id,Write in,String actor){
  policy.lockUse();allow(kind,actor,"edit");if(kind.equals("customers"))policy.lockCommand("crm-customer-identity");var row=record(kind,id,actor,true,true);if(in.version()==null||integer(row,"version")!=in.version())throw stale();unlocked(row);
  if(db.sql("SELECT EXISTS(SELECT 1 FROM crm_approval a JOIN workflow_run w ON w.id=a.run_id WHERE a.record_id=:id AND w.status='APPROVED')").param("id",id).query(Boolean.class).single())throw conflict("此单据已有通过的审批快照，请通过新版本或变更申请处理，不能修改已审批内容");
  if(!Objects.equals(row.get("customer_id"),in.customerId()))throw bad("创建后不能改绑客户，请通过客户合并处理");customerLock(in.customerId(),actor);if(in.securityLevel()!=integer(row,"security_level"))throw bad("安全等级通过客户归属管理受控调整");
  var data=normalize(kind,in.data(),parse(row.get("data_json")),actor,in.customerId());String name=text(in.name(),180,true);if(kind.equals("customers")){policy.lockCommand("crm-customer-identity");parentCycle(id,data);}
  db.sql("UPDATE crm_record SET name=:name,normalized_name=:normal,data=CAST(:data AS jsonb),version=version+1,updated_at=now() WHERE id=:id").param("id",id).param("name",name).param("normal",normalizeName(name)).param("data",json.writeValueAsString(data)).update();references(id,kind,data);event("edit",id,in.version(),in.version()+1,Map.of("kind",kind,"fieldValuesOmitted",true));return detail(kind,id,actor);
 }
 public Map<String,Object> archive(String kind,UUID id,int version,String actor){policy.lockChanges();allow(kind,actor,"archive");var row=record(kind,id,actor,true,true);if(integer(row,"version")!=version)throw stale();unlocked(row);if(db.sql("SELECT EXISTS(SELECT 1 FROM crm_record WHERE customer_id=:id AND NOT archived UNION ALL SELECT 1 FROM crm_reference x JOIN crm_record r ON r.id=x.record_id WHERE x.target_id=:id AND NOT r.archived UNION ALL SELECT 1 FROM model_record_reference x JOIN model_record r ON r.id=x.record_id WHERE x.crm_target=:id AND NOT r.archived)").param("id",id).query(Boolean.class).single())throw conflict("存在关联业务，不能归档");db.sql("UPDATE crm_record SET archived=true,version=version+1,updated_at=now() WHERE id=:id").param("id",id).update();event("archive",id,version,version+1,Map.of("kind",kind));return Map.of("archived",true);}
 private void applyPayment(Map<String,Object> payment,String actor,boolean cancel){
  var data=parse(payment.get("data_json"));UUID receivable=uuid(data.get("receivable"));var r=record("receivables",receivable,actor,true,true);var values=parse(r.get("data_json"));if(Boolean.TRUE.equals(r.get("archived"))||r.get("status").equals("已取消"))throw conflict("应收计划不可收款");if(!Objects.equals(r.get("customer_id"),payment.get("customer_id"))||!Objects.equals(values.get("currency"),data.get("currency")))throw bad("回款客户或币种与应收计划不一致");BigDecimal amount=decimal(data.get("amount"),2);if(amount.signum()<=0)throw bad("回款金额必须大于0");BigDecimal received=decimal(values.getOrDefault("received",0),2).add(cancel?amount.negate():amount),total=decimal(values.get("amount"),2);if(received.signum()<0||received.compareTo(total)>0)throw conflict("回款累计金额超出应收计划");values.put("received",received);String status=received.compareTo(total)==0?"已结清":received.signum()==0?"待回款":"部分回款";db.sql("UPDATE crm_record SET data=CAST(:d AS jsonb),status=:s,version=version+1,updated_at=now() WHERE id=:id").param("id",receivable).param("d",json.writeValueAsString(values)).param("s",status).update();event(cancel?"payment-reversed":"payment-applied",receivable,integer(r,"version"),integer(r,"version")+1,Map.of("paymentId",payment.get("id").toString()));
 }
 public void paymentCancel(Map<String,Object> row,String actor){applyPayment(row,actor,true);}
}
