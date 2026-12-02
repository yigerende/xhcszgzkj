package com.xinhuachao.platform.integration;

import java.util.*;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.AuditContext;
import com.xinhuachao.platform.models.ModelAccessService;
import com.xinhuachao.platform.workflow.FlowService;
import static com.xinhuachao.platform.integration.FeishuService.*;

/** Durable queues, bounded attempts and explicit uncertainty; never call Feishu in a source business transaction. */
@Component public class FeishuWorker {
 private final FeishuService s;private final TransactionTemplate tx;private final ModelAccessService access;private final FlowService flows;
 public FeishuWorker(FeishuService s,PlatformTransactionManager manager,ModelAccessService access,FlowService flows){this.s=s;this.tx=new TransactionTemplate(manager);this.tx.setTimeout(10);this.access=access;this.flows=flows;}
 @Scheduled(fixedDelay=3000,initialDelay=15000) public void tick(){
  try(var context=AuditContext.system("system:feishu","scheduler")){
   tx.executeWithoutResult(t->{expire("feishu_sync_job");expire("feishu_delivery");});
   var directory=tx.execute(t->claimDirectory());if(directory!=null)dispatchDirectory(directory);
   var message=tx.execute(t->claimMessage());if(message!=null)dispatchMessage(message);
  }catch(Exception ex){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Feishu worker deferred: {}",ex.getClass().getSimpleName());}
 }
 private void expire(String table){for(UUID id:s.db.sql("UPDATE "+table+" SET status='UNKNOWN',error_code='INTERRUPTED_DISPATCH',finished_at=now() WHERE status='RUNNING' AND lease_until<now() RETURNING id").query(UUID.class).list())s.event("interrupted",id.toString(),Map.of("queue",table,"outcome","UNKNOWN"));}
 private Map<String,Object> next(String table){String dependency=table.equals("feishu_sync_job")?" AND (j.depends_on IS NULL OR EXISTS(SELECT 1 FROM feishu_sync_job parent WHERE parent.id=j.depends_on AND parent.status NOT IN ('PENDING','RUNNING','RETRY')))":"";return s.db.sql("SELECT j.* FROM "+table+" j WHERE j.status IN ('PENDING','RETRY') AND j.next_attempt_at<=now()"+dependency+" ORDER BY j.next_attempt_at,j.created_at,j.id LIMIT 1 FOR UPDATE OF j SKIP LOCKED").query().listOfRows().stream().findFirst().orElse(null);}
 private void started(String table,Map<String,Object> row){s.db.sql("UPDATE "+table+" SET status='RUNNING',attempts=attempts+1,lease_until=now()+interval '2 minutes',error_code=null WHERE id=:id").param("id",row.get("id")).update();s.event("dispatch",row.get("id").toString(),Map.of("queue",table,"attempt",((Number)row.get("attempts")).intValue()+1));}
 private void finish(String table,Map<String,Object> row,String status,String code){s.db.sql("UPDATE "+table+" SET status=:s,error_code=:e,next_attempt_at=now()+interval '30 seconds',finished_at=CASE WHEN :s='RETRY' THEN NULL ELSE now() END WHERE id=:id").param("s",status).param("e",code).param("id",row.get("id")).update();s.event("result",row.get("id").toString(),Map.of("queue",table,"outcome",status,"code",code,"payloadOmitted",true));}
 private Map<String,Object> claimDirectory(){s.policy.lockUse();var job=next("feishu_sync_job");if(job==null)return null;
  try{var settings=s.settings();if(!Boolean.TRUE.equals(settings.get("sync_enabled"))||!Objects.equals(settings.get("directory_app_id"),job.get("app_id")))throw bad("SYNC_DISABLED");var app=s.ready((UUID)job.get("app_id"));var mapping=s.mapping((UUID)job.get("mapping_id"));if(!mapping.get("tenant_key").equals(app.get("tenant_key"))||!Boolean.TRUE.equals(mapping.get("enabled"))||!Boolean.TRUE.equals(mapping.get("managed")))throw bad("MAPPING_DISABLED");if(!Boolean.TRUE.equals(mapping.get("confirmed"))&&!Boolean.TRUE.equals(mapping.get("create_remote")))throw bad("MAPPING_UNCONFIRMED");if(mapping.get("external_id").equals("0"))throw bad("ROOT_DEPARTMENT_PROTECTED");
   if(job.get("depends_on")!=null&&!s.db.sql("SELECT status FROM feishu_sync_job WHERE id=:id").param("id",job.get("depends_on")).query(String.class).single().equals("SUCCESS"))throw bad("PARENT_SYNC_FAILED");
   if(job.get("batch_id")!=null){var batch=s.db.sql("SELECT b.*,p.version AS current_policy FROM feishu_sync_batch b CROSS JOIN feishu_sync_policy p WHERE b.id=:id").param("id",job.get("batch_id")).query().singleRow();
    if(!Objects.equals(batch.get("app_version"),app.get("version"))||!Objects.equals(batch.get("settings_version"),settings.get("version"))||!Objects.equals(batch.get("policy_version"),batch.get("current_policy")))throw bad("BATCH_CONFIGURATION_CHANGED");
    if(!s.policy.permissions(job.get("created_by").toString()).contains("feishu:sync"))throw bad("ACTOR_PERMISSION_REVOKED");
    if(!Objects.equals(job.get("expected_mapping_version"),mapping.get("version"))||!Objects.equals(job.get("expected_source_hash"),FeishuBatchSync.sourceDigest(s.source(mapping))))throw bad("BATCH_SOURCE_CHANGED");
   }
   var payload=s.payload(mapping);String sourceHash=hash(s.json.writeValueAsString(payload));if(sourceHash.equals(mapping.get("last_hash"))&&Boolean.TRUE.equals(mapping.get("confirmed"))){finish("feishu_sync_job",job,"SUCCESS","UNCHANGED");return null;}job.put("app",app);job.put("mapping",mapping);job.put("payload",payload);job.put("sourceHash",sourceHash);started("feishu_sync_job",job);return job;
  }catch(ResponseStatusException ex){String reason=Objects.toString(ex.getReason(),"");finish("feishu_sync_job",job,"BLOCKED",reason.matches("[A-Z_]+")?reason:"SOURCE_OR_CONFIGURATION");return null;}
 }
 @SuppressWarnings("unchecked") private void dispatchDirectory(Map<String,Object> job){var app=(Map<String,Object>)job.get("app");var mapping=(Map<String,Object>)job.get("mapping");var body=new LinkedHashMap<>((Map<String,Object>)job.get("payload"));String result="SUCCESS",code="REMOTE_ACCEPTED";
  try{boolean create=!Boolean.TRUE.equals(mapping.get("confirmed"))&&Boolean.TRUE.equals(mapping.get("create_remote"));boolean user=mapping.get("kind").equals("USER");String path=s.endpoint(mapping),method="PATCH";
   if(create){body.put(user?"user_id":"department_id",mapping.get("external_id"));path="/open-apis/contact/v3/"+(user?"users?user_id_type=user_id&department_id_type=department_id":"departments?department_id_type=department_id");method="POST";}
   s.client.call(app,method,path,body);
  }catch(FeishuClient.Failure failure){result=failure.uncertain?"UNKNOWN":failure.code.startsWith("HTTP_429")&&((Number)job.get("attempts")).intValue()<2?"RETRY":"BLOCKED";code=failure.code;}catch(Exception ex){result="UNKNOWN";code="DISPATCH_UNCERTAIN";}
  String status=result,reason=code;tx.executeWithoutResult(t->{s.policy.lockUse();finish("feishu_sync_job",job,status,reason);var current=s.mapping((UUID)mapping.get("id"));if(!current.get("version").equals(mapping.get("version"))||!s.app((UUID)app.get("id")).get("version").equals(app.get("version"))){s.event("mapping-changed-during-dispatch",job.get("id").toString(),Map.of("reviewRequired",true));return;}
   if(status.equals("SUCCESS")){s.db.sql("UPDATE feishu_identity_mapping SET confirmed=true,create_remote=false,last_synced_at=now(),last_hash=:h,last_error=null WHERE id=:id").param("h",job.get("sourceHash")).param("id",mapping.get("id")).update();
    // A source edit made during the request is picked up after this completed snapshot.
    try{String now=hash(s.json.writeValueAsString(s.payload(current)));if(!now.equals(job.get("sourceHash")))enqueueChanged(job);}catch(ResponseStatusException changed){enqueueChanged(job);}
   }else{s.db.sql("UPDATE feishu_identity_mapping SET last_error=:e WHERE id=:id").param("id",mapping.get("id")).param("e",reason).update();}
  });
 }
 private void enqueueChanged(Map<String,Object> job){if(!s.db.sql("SELECT auto_changes FROM feishu_sync_policy WHERE id").query(Boolean.class).single())return;s.db.sql("INSERT INTO feishu_sync_job(id,mapping_id,app_id,created_by) VALUES(:id,:m,:a,'system:source-changed') ON CONFLICT(mapping_id) WHERE status IN ('PENDING','RUNNING','RETRY') DO NOTHING").param("id",UUID.randomUUID()).param("m",job.get("mapping_id")).param("a",job.get("app_id")).update();}
 private Map<String,Object> claimMessage(){s.policy.lockUse();var job=next("feishu_delivery");if(job==null)return null;
  try{var rule=s.db.sql("SELECT * FROM feishu_message_rule WHERE id=:id AND enabled AND deleted_at IS NULL").param("id",job.get("rule_id")).query().listOfRows().stream().findFirst().orElseThrow(()->bad("RULE_DISABLED"));var app=s.ready((UUID)rule.get("app_id"));if(!Boolean.TRUE.equals(app.get("sso_enabled")))throw bad("SSO_REQUIRED");s.addresses.requireSharedHost();var notice=s.db.sql("SELECT j.* FROM notification_job j JOIN inbox_message i ON i.id=j.id JOIN app_user u ON u.username=j.recipient WHERE j.id=:id AND u.enabled AND u.deleted_at IS NULL AND j.status='SENT'").param("id",job.get("notification_id")).query().listOfRows().stream().findFirst().orElseThrow(()->bad("RECIPIENT_UNAVAILABLE"));String actor=(String)notice.get("recipient");var grants=s.policy.permissions(actor);if(!grants.contains("messages:read"))throw bad("PERMISSION_REVOKED");
   if(notice.get("target_id")!=null&&notice.get("target_type").equals("FLOW"))flows.detail((UUID)notice.get("target_id"),actor);
   else if(notice.get("target_id")!=null&&notice.get("target_type").equals("MODEL")){String model=s.db.sql("SELECT model_id FROM model_record WHERE id=:id").param("id",notice.get("target_id")).query(String.class).optional().orElseThrow(()->bad("SOURCE_MISSING"));access.record(model,(UUID)notice.get("target_id"),actor,false,false);}
   // Only an existing inbox recipient is targeted; card contains no business title, value or private fields.
   String external=s.db.sql("SELECT external_id FROM feishu_identity_mapping WHERE tenant_key=:t AND kind='USER' AND local_id=:u AND enabled AND confirmed").param("t",app.get("tenant_key")).param("u",actor).query(String.class).optional().orElseThrow(()->bad("IDENTITY_UNLINKED"));
   job.put("app",app);job.put("recipient",external);job.put("actor",actor);started("feishu_delivery",job);return job;
  }catch(ResponseStatusException ex){finish("feishu_delivery",job,"SKIPPED","AUTHORIZATION_OR_CONFIGURATION");return null;}
 }
 @SuppressWarnings("unchecked") private void dispatchMessage(Map<String,Object> job){var app=(Map<String,Object>)job.get("app");String status="ACCEPTED",code="REMOTE_ACCEPTED",messageId="";
  try{String base=s.addresses.required("api","/api/auth/feishu/entry/"+app.get("id"));var card=Map.of("config",Map.of("wide_screen_mode",true),"header",Map.of("title",Map.of("tag","plain_text","content","芯华超 · 工作通知"),"template","blue"),"elements",List.of(Map.of("tag","div","text",Map.of("tag","plain_text","content","你有一条新的工作通知，请进入系统查看并处理。")),Map.of("tag","action","actions",List.of(Map.of("tag","button","text",Map.of("tag","plain_text","content","打开工作台"),"type","primary","multi_url",Map.of("url",base+"?surface=mobile","pc_url",base+"?surface=pc","android_url",base+"?surface=mobile","ios_url",base+"?surface=mobile"))))));
   var response=s.client.call(app,"POST","/open-apis/im/v1/messages?receive_id_type=user_id",Map.of("receive_id",job.get("recipient"),"msg_type","interactive","content",s.json.writeValueAsString(card),"uuid",job.get("id").toString()));messageId=Objects.toString(response.get("message_id"),"");
  }catch(FeishuClient.Failure failure){status=failure.uncertain?"UNKNOWN":failure.code.startsWith("HTTP_429")&&((Number)job.get("attempts")).intValue()<2?"RETRY":"FAILED";code=failure.code;}catch(Exception ex){status="UNKNOWN";code="DISPATCH_UNCERTAIN";}
  String result=status,reason=code,remote=messageId;tx.executeWithoutResult(t->{finish("feishu_delivery",job,result,reason);if(!remote.isBlank())s.db.sql("UPDATE feishu_delivery SET remote_message_id=:m WHERE id=:id").param("id",job.get("id")).param("m",remote).update();});
 }
}
