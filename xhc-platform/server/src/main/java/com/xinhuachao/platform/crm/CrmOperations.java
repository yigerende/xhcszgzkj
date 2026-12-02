package com.xinhuachao.platform.crm;

import java.util.*;
import java.math.BigDecimal;
import java.time.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.ModelSchema;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.messages.MessageService;
import static com.xinhuachao.platform.crm.CrmService.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

@Service
public class CrmOperations {
 final CrmService s;final MessageService messages;
 public CrmOperations(CrmService s,MessageService messages){this.s=s;this.messages=messages;}
 public Map<String,Object> pools(String actor,int page,int size,boolean admin){
  s.require(actor,admin?"crm:manage":"crm:pool:read");String where=admin?"true":"p.enabled AND (p.department_id IS NULL OR p.department_id=(SELECT org_id FROM app_user WHERE username=:actor))";
  return Pages.query(s.db,"p.*,o.name AS department_name,(SELECT count(*) FROM crm_record r WHERE r.pool_id=p.id AND NOT r.archived) AS customer_count","FROM crm_pool p LEFT JOIN org_unit o ON o.id=p.department_id WHERE "+where,"p.name,p.id",Map.of("actor",actor),page,size);
 }
 @Transactional public Map<String,Object> claim(UUID id,int version,UUID request,String actor){
  s.policy.lockUse();s.require(actor,"crm:claim","crm:customers:read");s.policy.lockCommand("crm-owner:"+actor);
  String fp=s.fingerprint(List.of(id,version));UUID replay=s.replay(actor,request,"claim",fp);if(replay!=null)return s.detail("customers",id,actor);
  var row=s.record("customers",id,actor,false,true);if(integer(row,"version")!=version||row.get("pool_id")==null||Boolean.TRUE.equals(row.get("archived")))throw stale();
  var pool=s.db.sql("SELECT * FROM crm_pool WHERE id=:id AND enabled").param("id",row.get("pool_id")).query().singleRow();if(pool.get("department_id")!=null&&!pool.get("department_id").equals(s.db.sql("SELECT org_id FROM app_user WHERE username=:u").param("u",actor).query(String.class).single()))throw conflict("您不在此公海的领取部门");if(!pool.get("claim_mode").equals("SELF"))throw conflict("此公海仅支持主管分配");
  int count=s.db.sql("SELECT count(*) FROM crm_record WHERE kind='customers' AND owner=:u AND NOT archived").param("u",actor).query(Integer.class).single();if(count>=integer(pool,"capacity"))throw conflict("已达到客户保有上限");
  s.db.sql("UPDATE crm_record SET owner=:u,owner_org=(SELECT org_id FROM app_user WHERE username=:u),recycle_pool_id=pool_id,pool_id=NULL,protected_until=now()+make_interval(days=>:days),version=version+1,updated_at=now() WHERE id=:id").param("u",actor).param("days",integer(pool,"protect_days")).param("id",id).update();
  s.db.sql("UPDATE crm_record SET owner=:u,owner_org=(SELECT org_id FROM app_user WHERE username=:u),version=version+1,updated_at=now() WHERE customer_id=:id AND NOT archived").param("u",actor).param("id",id).update();
  s.remember(actor,request,"claim",fp,id);s.event("claim",id,version,version+1,Map.of("poolId",pool.get("id").toString()));return s.detail("customers",id,actor);
 }
 @Transactional public Map<String,Object> ownership(UUID id,int version,String owner,UUID pool,List<Map<String,Object>> members,int level,String actor){
  s.policy.lockChanges();s.require(actor,"crm:transfer");var row=s.record("customers",id,actor,true,true);if(integer(row,"version")!=version||Boolean.TRUE.equals(row.get("archived")))throw stale();
  if((owner==null)==(pool==null))throw bad("请选择负责人或公海其中一项");
  if(level<0||level>100||level>s.db.sql("SELECT security_level FROM app_user WHERE username=:u").param("u",actor).query(Integer.class).single())throw bad("安全等级无效");
  String org=null;if(owner!=null){var people=s.db.sql("SELECT org_id,security_level FROM app_user WHERE username=:u AND enabled").param("u",owner).query().listOfRows();if(people.isEmpty()||integer(people.getFirst(),"security_level")<Math.max(level,s.db.sql("SELECT coalesce(max(security_level),0) FROM crm_record WHERE customer_id=:id AND NOT archived").param("id",id).query(Integer.class).single()))throw bad("接收人员无效或安全等级不足");org=(String)people.getFirst().get("org_id");}
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_approval a JOIN workflow_run w ON w.id=a.run_id JOIN crm_record r ON r.id=a.record_id WHERE (r.id=:id OR r.customer_id=:id) AND w.status IN ('PENDING','RETURNED'))").param("id",id).query(Boolean.class).single())throw conflict("客户存在未完成审批，暂不可交接");
  if(pool!=null){if(!s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_pool WHERE id=:id AND enabled)").param("id",pool).query(Boolean.class).single())throw bad("公海不可用");if(s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_record WHERE customer_id=:id AND NOT archived AND ((kind='contracts' AND status='履行中') OR (kind='orders' AND status IN ('待交付','部分交付')) OR (kind='service' AND status NOT IN ('已关闭','已解决')) OR (kind='receivables' AND status NOT IN ('已结清','已取消'))))").param("id",id).query(Boolean.class).single())throw conflict("客户存在履约、服务或应收事项，不能移入公海");}
  if(members==null||members.size()>50)throw bad("协作人员最多50位");var users=new HashSet<String>();for(var m:members){String u=text(m.get("username"),64,true);if(!users.add(u)||!(m.get("canEdit") instanceof Boolean))throw bad("协作人员配置无效");if(!s.db.sql("SELECT EXISTS(SELECT 1 FROM app_user WHERE username=:u AND enabled AND security_level>=:level)").param("u",u).param("level",level).query(Boolean.class).single())throw bad("协作人员不可用或等级不足");}
  s.db.sql("UPDATE crm_record SET owner=:owner,owner_org=:org,owner_pending=false,pool_id=:pool,recycle_pool_id=coalesce(:pool,recycle_pool_id),security_level=:level,version=version+1,updated_at=now() WHERE id=:id").param("owner",owner).param("org",org).param("pool",pool).param("level",level).param("id",id).update();
  s.db.sql("DELETE FROM crm_member WHERE customer_id=:id").param("id",id).update();if(pool==null)for(var m:members)s.db.sql("INSERT INTO crm_member(customer_id,username,can_edit) VALUES (:id,:u,:edit)").param("id",id).param("u",m.get("username")).param("edit",m.get("canEdit")).update();
  if(owner!=null){var children=s.db.sql("UPDATE crm_record SET owner=:owner,owner_org=:org,owner_pending=false,version=version+1,updated_at=now() WHERE customer_id=:id AND NOT archived RETURNING id,version").param("owner",owner).param("org",org).param("id",id).query().listOfRows();for(var child:children)s.event("handover-child",(UUID)child.get("id"),integer(child,"version")-1,integer(child,"version"),Map.of("customerId",id.toString(),"toOwner",owner));}
  s.event("ownership",id,version,version+1,Map.of("toOwner",Objects.toString(owner,""),"toPool",Objects.toString(pool,""),"collaborators",pool==null?members.size():0,"securityLevel",level));
  if(owner!=null)messages.send("CRM",owner,"客户归属已调整","有客户已分配给您，请在客户管理中查看。",null,"crm:transfer:"+id+":"+(version+1));
  return Map.of("id",id,"version",version+1);
 }
 @Transactional public Map<String,Object> members(UUID id,int version,List<Map<String,Object>> members,String actor){
  s.policy.lockChanges();s.require(actor,"crm:share");var row=s.record("customers",id,actor,true,true);
  if(integer(row,"version")!=version)throw stale();
  if(Boolean.TRUE.equals(row.get("archived"))||row.get("pool_id")!=null)throw conflict("已归档或公海客户不可配置协作");
  if(members==null||members.size()>50)throw bad("协作人员最多50位");
  var people=new HashSet<String>();for(var member:members){
   if(!Set.of("username","canEdit").equals(member.keySet()))throw bad("协作人员配置无效");
   String user=text(member.get("username"),64,true);
   if(!people.add(user)||!(member.get("canEdit") instanceof Boolean)||Objects.equals(user,row.get("owner")))throw bad("协作人员重复或包含负责人");
   if(!s.db.sql("SELECT EXISTS(SELECT 1 FROM app_user WHERE username=:u AND enabled AND deleted_at IS NULL AND security_level>=:level)").param("u",user).param("level",row.get("security_level")).query(Boolean.class).single())throw bad("协作人员不可用或安全等级不足");
  }
  s.db.sql("DELETE FROM crm_member WHERE customer_id=:id").param("id",id).update();
  for(var member:members)s.db.sql("INSERT INTO crm_member(customer_id,username,can_edit) VALUES (:id,:user,:edit)").param("id",id).param("user",member.get("username")).param("edit",member.get("canEdit")).update();
  s.db.sql("UPDATE crm_record SET version=version+1,updated_at=now() WHERE id=:id").param("id",id).update();
  s.event("members",id,version,version+1,Map.of("collaborators",members.size(),"members",members));
  return Map.of("id",id,"version",version+1);
 }
 @Transactional public Map<String,Object> transition(String kind,UUID id,int version,String target,String reason,String actor){
  s.policy.lockUse();s.allow(kind,actor,"edit");var row=s.record(kind,id,actor,true,true);if(integer(row,"version")!=version||Boolean.TRUE.equals(row.get("archived")))throw stale();
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_approval a JOIN workflow_run w ON w.id=a.run_id WHERE a.record_id=:id AND w.status IN ('PENDING','RETURNED'))").param("id",id).query(Boolean.class).single())throw conflict("请先完成或终止当前审批");
  var states=s.catalog.states(kind);if(!states.contains(target)||target.equals(row.get("status")))throw bad("业务状态无效");String current=(String)row.get("status");
  if(Set.of("待审批","已通过","已拒绝","已终止").contains(target)||current.equals("待审批"))throw conflict("审批状态只能由流程引擎改变");
  if(kind.equals("payments")){if(!current.equals("已登记")||!target.equals("已作废"))throw conflict("回款只支持从已登记作废");text(reason,300,true);s.paymentCancel(row,actor);}
  else if(kind.equals("receivables")){if(!target.equals("已取消")||decimal(s.parse(row.get("data_json")).getOrDefault("received",0),2).signum()>0)throw conflict("回款状态由回款登记自动汇总；有回款不能取消");}
  else if(kind.equals("leads")&&target.equals("已转化"))throw conflict("请使用线索转化操作");
  else if(states.contains("待审批")){
   var ordered=states.stream().filter(x->!Set.of("已拒绝","已终止").contains(x)).toList();int approved=ordered.indexOf("已通过"),to=ordered.indexOf(target),from=ordered.indexOf(current);
   if(current.equals("草稿")||current.equals("待申请")||Set.of("已拒绝","已终止").contains(current))throw conflict("请先提交业务审批");
   if(to<=approved||from<approved)throw conflict("不允许回退已确认交易状态");
   if(to>from+1&&!Set.of("已取消","已失效","已终止","验证失败").contains(target))throw conflict("请按业务阶段顺序推进");
   if(target.equals("已确认")&&s.parse(row.get("data_json")).get("valid_until")!=null&&LocalDate.parse(s.parse(row.get("data_json")).get("valid_until").toString()).isBefore(LocalDate.now()))throw conflict("报价已过有效期，请新增版本");
  }
  if(kind.equals("opportunities")){
   if(target.equals("丢单"))text(reason,300,true);
   var required=ModelSchema.cast(s.config("sales").get("required"));var data=s.parse(row.get("data_json"));if(required.get(target) instanceof List<?> keys)for(var k:keys)if(data.get(k)==null||Objects.toString(data.get(k),"").isBlank())throw bad("进入此阶段需要补全："+k);
  }
  if(kind.equals("service")&&Set.of("已解决","已关闭").contains(target)&&Objects.toString(s.parse(row.get("data_json")).get("resolution"),"").isBlank())throw bad("请先填写处理结论");
  if(kind.equals("activities")&&target.equals("已完成")){
   var data=s.parse(row.get("data_json"));if(Objects.toString(data.get("result"),"").isBlank())throw bad("完成跟进需要填写沟通结果");
   if(row.get("customer_id")!=null)s.db.sql("UPDATE crm_record SET last_follow_at=now(),version=version+1,updated_at=now() WHERE id=:id").param("id",row.get("customer_id")).update();
  }
  if(Set.of("丢单","无效","已取消","已终止","已作废","验证失败").contains(target))text(reason,300,true);
  var data=s.parse(row.get("data_json"));if(kind.equals("opportunities")&&target.equals("丢单"))data.put("lost_reason",reason);if(kind.equals("leads")&&target.equals("无效"))data.put("invalid_reason",reason);
  s.db.sql("UPDATE crm_record SET status=:status,data=CAST(:data AS jsonb),version=version+1,updated_at=now() WHERE id=:id").param("status",target).param("data",s.json.writeValueAsString(data)).param("id",id).update();s.event("transition",id,version,version+1,Map.of("from",current,"to",target,"reasonProvided",reason!=null&&!reason.isBlank()));return s.detail(kind,id,actor);
 }
 @Transactional public Map<String,Object> convertLead(UUID id,int version,UUID customer,UUID request,String actor){
  s.policy.lockUse();s.allow("leads",actor,"edit");String fingerprint=s.fingerprint(List.of(id,version,Objects.toString(customer,"")));UUID replay=s.replay(actor,request,"lead-convert",fingerprint);if(replay!=null)return s.detail("customers",replay,actor);
  var lead=s.record("leads",id,actor,true,true);if(integer(lead,"version")!=version)throw stale();s.unlocked(lead);var data=s.parse(lead.get("data_json"));
  if(customer==null){var created=s.create("customers",new Write(UUID.nameUUIDFromBytes((request+":customer").getBytes()),null,Objects.toString(data.get("company")),null,integer(lead,"security_level"),new LinkedHashMap<>(Map.of("level","B 重点客户","source","其他","contact",Objects.toString(data.get("contact"),""),"phone",Objects.toString(data.get("phone"),""),"region",Objects.toString(data.get("region"),"")))),actor);customer=uuid(created.get("id"));}else s.customerLock(customer,actor);
  s.db.sql("UPDATE crm_record SET customer_id=:c,status='已转化',version=version+1,updated_at=now() WHERE id=:id").param("id",id).param("c",customer).update();s.remember(actor,request,"lead-convert",fingerprint,customer);s.event("lead-convert",id,version,version+1,Map.of("customerId",customer.toString()));return s.detail("customers",customer,actor);
 }
 @Transactional public Map<String,Object> quoteVersion(UUID id,int version,UUID request,String actor){
  s.policy.lockUse();s.allow("quotes",actor,"create");String fp=s.fingerprint(List.of(id,version));UUID replay=s.replay(actor,request,"quote-version",fp);if(replay!=null)return s.detail("quotes",replay,actor);var row=s.record("quotes",id,actor,false,true);if(s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_record WHERE source_id=:id AND kind='quotes')").param("id",id).query(Boolean.class).single())throw conflict("本报价已有后续版本，请打开最新版本继续");if(integer(row,"version")!=version)throw stale();if(row.get("status").equals("待审批"))throw conflict("审批中报价暂不可创建版本");var data=s.parse(row.get("data_json"));data.remove("amount");
  var created=s.create("quotes",new Write(UUID.nameUUIDFromBytes((request+":quote").getBytes()),null,row.get("name")+" · 新版本",(UUID)row.get("customer_id"),integer(row,"security_level"),data),actor);UUID next=uuid(created.get("id"));int revision=((Number)data.getOrDefault("revision",1)).intValue()+1;s.db.sql("UPDATE crm_record SET source_id=:source,data=jsonb_set(data,'{revision}',to_jsonb(CAST(:v AS int))) WHERE id=:id").param("source",id).param("v",revision).param("id",next).update();s.remember(actor,request,"quote-version",fp,next);s.event("quote-version",next,0,1,Map.of("sourceId",id.toString(),"revision",revision));return s.detail("quotes",next,actor);
 }
 public Map<String,Object> summary(String actor){
  if(!s.policy.permissions(actor).contains("crm:overview:read"))s.require(actor,"crm:analytics:read");var grants=s.policy.permissions(actor);var scope=s.scope(actor,false,"r",false);var kinds=s.catalog.kinds().stream().filter(k->grants.contains("crm:"+k+":read")).toList();if(kinds.isEmpty())return Map.of("counts",List.of(),"stages",List.of(),"amounts",List.of());
  String from=" FROM crm_record r WHERE NOT r.archived AND r.kind IN (:kinds) AND "+scope.sql();var params=new HashMap<>(scope.params());params.put("kinds",kinds);
  var counts=s.db.sql("SELECT r.kind,count(*) AS total,count(*) FILTER(WHERE r.owner=:actor) AS mine,count(*) FILTER(WHERE ("+s.followupSql(params)+")='overdue') AS overdue"+from+" GROUP BY r.kind").params(params).query().listOfRows();
  var stages=s.db.sql("SELECT r.status,count(*) AS total"+from+" AND r.kind='opportunities' GROUP BY r.status").params(params).query().listOfRows();
  var amounts=grants.contains("crm:financial:read")?s.db.sql("SELECT r.kind,coalesce(r.data->>'currency','CNY') AS currency,sum(coalesce((r.data->>'amount')::numeric,0)) AS amount,sum(coalesce((r.data->>'received')::numeric,0)) AS received"+from+" AND r.kind IN ('opportunities','receivables','quotes','orders','payments') GROUP BY r.kind,r.data->>'currency'").params(params).query().listOfRows():List.of();return Map.of("counts",counts,"stages",stages,"amounts",amounts);
 }
}
