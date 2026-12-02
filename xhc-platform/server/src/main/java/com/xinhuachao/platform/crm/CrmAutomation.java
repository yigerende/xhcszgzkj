package com.xinhuachao.platform.crm;
import java.util.*;
import java.time.*;
import org.springframework.stereotype.Service;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import com.xinhuachao.platform.audit.*;
import com.xinhuachao.platform.messages.MessageService;
import static com.xinhuachao.platform.crm.CrmService.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Durable cursor + notification outbox. Bounded scans never hold locks during remote I/O. */
@Service public class CrmAutomation {
 final CrmService s;final CrmOperations ops;final MessageService messages;final TransactionTemplate tx;
 public CrmAutomation(CrmService s,CrmOperations ops,MessageService messages,PlatformTransactionManager manager){this.s=s;this.ops=ops;this.messages=messages;this.tx=new TransactionTemplate(manager);}
 @Scheduled(fixedDelay=60000,initialDelay=60000) public void tick(){
  var actor=s.db.sql("SELECT updated_by FROM crm_config WHERE key='automation' AND updated_by IS NOT NULL").query(String.class).optional();if(actor.isEmpty())return;
  try(var context=AuditContext.system("system:crm-automation",actor.get())){
   var evidence=AuditContext.current();evidence.operation=op("business","CRM","crm:automation","定时 CRM 自动化检查","crm-automation","scheduled");
   evidence.attemptId=s.audit.independent(evidence,"ATTEMPT","STARTED",0);
   try{run(actor.get());s.audit.independent(evidence,"RESULT","SUCCESS",200);}catch(Exception failure){evidence.reason="AUTOMATION_"+failure.getClass().getSimpleName();s.audit.independent(evidence,"RESULT","FAILURE",500);throw failure;}
  }
  catch(Exception failure){org.slf4j.LoggerFactory.getLogger(getClass()).warn("CRM automation did not commit: {}",failure.getClass().getSimpleName());}
 }
 private Instant instant(Object raw){if(raw instanceof OffsetDateTime t)return t.toInstant();if(raw instanceof java.sql.Timestamp t)return t.toInstant();throw new IllegalStateException("Unsupported timestamp");}
 public Map<String,Object> run(String actor){return tx.execute(status->{
  var initial=s.config("automation");if(Boolean.TRUE.equals(initial.get("recycleEnabled")))s.policy.lockChanges();else s.policy.lockUse();s.require(actor,"crm:manage");if(!s.db.sql("SELECT EXISTS(SELECT 1 FROM app_user u JOIN user_role r ON r.username=u.username JOIN app_role ar ON ar.code=r.role_code WHERE u.username=:u AND u.enabled AND r.role_code='ADMIN' AND ar.enabled)").param("u",actor).query(Boolean.class).single())throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN,"自动化授权管理员不可用");
  s.policy.lockCommand("crm-automation");var config=s.config("automation");boolean recycle=Boolean.TRUE.equals(config.get("recycleEnabled"));if(recycle&&!Boolean.TRUE.equals(initial.get("recycleEnabled")))throw conflict("自动化规则刚刚发生变化，请重试");if(recycle)s.require(actor,"crm:transfer","crm:customers:edit");
  s.db.sql("INSERT INTO crm_automation_state(actor,cursor_number) VALUES (:u,0) ON CONFLICT DO NOTHING").param("u",actor).update();long cursor=s.db.sql("SELECT cursor_number FROM crm_automation_state WHERE actor=:u FOR UPDATE").param("u",actor).query(Long.class).single();
  var scope=s.scope(actor,false,"r",false);var rows=s.db.sql("SELECT r.*,r.data::text AS data_json,p.recycle_days,p.enabled AS pool_enabled FROM crm_record r LEFT JOIN crm_pool p ON p.id=r.recycle_pool_id WHERE r.owner IS NOT NULL AND NOT r.archived AND r.number>:cursor AND r.kind IN ('customers','opportunities','activities','receivables','service') AND "+scope.sql()+" ORDER BY r.number LIMIT 100").params(scope.params()).param("cursor",cursor).query().listOfRows();
  int notices=0,recycled=0;LocalDate today=LocalDate.now();var grants=s.policy.permissions(actor);
  for(var r:rows){String kind=r.get("kind").toString(),owner=r.get("owner").toString();if(!grants.contains("crm:"+kind+":read"))continue;var d=s.parse(r.get("data_json"));var ownerGrants=s.policy.permissions(owner);if(!ownerGrants.contains("crm:"+kind+":read"))continue;
   boolean due=false;String topic="";
   if(Set.of("customers","opportunities","activities").contains(kind)&&Boolean.TRUE.equals(config.get("followReminders"))){int days=((Number)s.config(kind.equals("opportunities")?"sales":"customer").get(kind.equals("opportunities")?"stagnantDays":"followDays")).intValue();Object date=d.get(kind.equals("activities")?"due_date":"next_follow");java.time.Instant last=instant(r.get("last_follow_at")!=null?r.get("last_follow_at"):r.get("created_at"));due=date!=null?LocalDate.parse(date.toString()).compareTo(today)<=0:last.isBefore(Instant.now().minus(Duration.ofDays(days)));if(Set.of("已完成","已取消","赢单","丢单").contains(r.get("status")))due=false;topic="跟进";}
   if(kind.equals("receivables")&&Boolean.TRUE.equals(config.get("receivableReminders"))&&!Set.of("已结清","已取消").contains(r.get("status"))){due=LocalDate.parse(d.get("due_date").toString()).compareTo(today.plusDays(((Number)s.config("trade").get("remindDays")).intValue()))<=0;topic="应收";}
   if(kind.equals("service")&&Boolean.TRUE.equals(config.get("serviceReminders"))&&!Set.of("已解决","已关闭").contains(r.get("status"))){due=d.get("due_date")!=null&&LocalDate.parse(d.get("due_date").toString()).compareTo(today)<=0;topic="服务";}
   if(due){String key="crm-reminder:"+today+":"+r.get("id")+":"+owner;boolean exists=s.db.sql("SELECT EXISTS(SELECT 1 FROM notification_job WHERE dedup_key=:key)").param("key",key).query(Boolean.class).single();messages.send("CRM",owner,"CRM "+topic+"提醒","有待处理的"+topic+"事项，请进入 CRM 查看当前授权业务。",null,key);if(!exists)notices++;}
   if(recycle&&kind.equals("customers")&&r.get("recycle_pool_id")!=null&&Boolean.TRUE.equals(r.get("pool_enabled"))){UUID id=(UUID)r.get("id");boolean eligible=s.db.sql("SELECT (protected_until IS NULL OR protected_until<now()) AND coalesce(last_follow_at,created_at)<now()-make_interval(days=>:days) AND NOT EXISTS(SELECT 1 FROM crm_record c WHERE c.customer_id=:id AND NOT c.archived AND ((c.kind='contracts' AND c.status='履行中') OR (c.kind='orders' AND c.status IN ('待交付','部分交付')) OR (c.kind='service' AND c.status NOT IN ('已关闭','已解决')) OR (c.kind='receivables' AND c.status NOT IN ('已结清','已取消')))) AND NOT EXISTS(SELECT 1 FROM crm_approval a JOIN workflow_run w ON w.id=a.run_id JOIN crm_record c ON c.id=a.record_id WHERE (c.id=:id OR c.customer_id=:id) AND w.status IN ('PENDING','RETURNED')) FROM crm_record WHERE id=:id").param("id",id).param("days",r.get("recycle_days")).query(Boolean.class).single();if(eligible){try{s.record("customers",id,actor,true,false);}catch(org.springframework.web.server.ResponseStatusException denied){continue;}ops.ownership(id,integer(r,"version"),null,(UUID)r.get("recycle_pool_id"),List.of(),integer(r,"security_level"),actor);recycled++;}}
  }
  long next=rows.size()<100?0:((Number)rows.getLast().get("number")).longValue();s.db.sql("UPDATE crm_automation_state SET cursor_number=:n WHERE actor=:u").param("n",next).param("u",actor).update();
  UUID id=UUID.randomUUID();s.db.sql("INSERT INTO crm_automation_run(id,actor,scanned,notifications,recycled) VALUES (:id,:u,:n,:m,:r)").param("id",id).param("u",actor).param("n",rows.size()).param("m",notices).param("r",recycled).update();s.audit.record(op("business","CRM","crm:automation","执行 CRM 有界自动化检查","crm-automation",id.toString()),"CRM 自动化",List.of(),Map.of("scanned",rows.size(),"notifications",notices,"recycled",recycled));return Map.of("scanned",rows.size(),"notifications",notices,"recycled",recycled);
 });}
}
