package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import com.xinhuachao.platform.audit.AuditContext;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Bounded discovery only; external I/O is exclusively dispatched by ConnectorWorker. */
@Service public class IntegrationSyncService {
 final ModelService s;final ModelAccessService access;final BusinessActionService actions;final TransactionTemplate tx;
 public IntegrationSyncService(ModelService s,ModelAccessService access,BusinessActionService actions,PlatformTransactionManager tm){this.s=s;this.access=access;this.actions=actions;tx=new TransactionTemplate(tm);tx.setTimeout(15);}
 public Map<String,Object> plan(UUID id,boolean lock){return s.db.sql("SELECT * FROM integration_sync_plan WHERE id=:id"+(lock?" FOR UPDATE":"")).param("id",id).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);}
 public Map<String,Object> contract(String id,int version,String actor){s.require(actor,"sync:operate","records:read","action:"+id+":execute");var action=actions.release(id,version);var definition=s.parse(action.get("definition_json"));if(!"CONNECTOR".equals(definition.get("type"))||"HOOK".equals(definition.get("placement")))throw bad("同步计划只能选择已发布、可从台账执行的连接器动作");s.require(actor,"model:"+action.get("model_id")+":read","connector:"+definition.get("connectorId")+":use");actions.connectors.release((String)definition.get("connectorId"),((Number)definition.get("connectorVersion")).intValue());var rights=access.fields((String)action.get("model_id"),actor);for(Object raw:cast(definition.get("fields")).values())if(cast(raw).get("source") instanceof String field&&"HIDDEN".equals(rights.get(field)))throw bad("映射包含当前不可读字段");return action;}
 void event(String action,UUID id,Map<String,Object> details){s.audit.record(op("config","集成中心","sync:"+action,"维护或执行受控同步计划","sync-plan",id.toString()),"同步计划",List.of(),details);}
 public Map<String,Object> run(UUID id,UUID request,String caller,Integer version,boolean scheduled){
  s.policy.lockUse();var p=plan(id,true);if(!scheduled){s.require(caller,"sync:read","sync:operate");if(version==null||integer(p,"version")!=version)throw stale();}else if(!Boolean.TRUE.equals(p.get("enabled")))return Map.of("status","DISABLED");
  var prior=s.db.sql("SELECT * FROM integration_sync_run WHERE plan_id=:id AND request_id=:r").param("id",id).param("r",request).query().listOfRows();if(!prior.isEmpty())return prior.getFirst();
  String actor=(String)p.get("actor");var action=contract((String)p.get("action_id"),integer(p,"action_version"),actor);String model=(String)action.get("model_id");var scope=access.scope(model,actor,"read");var definition=s.parse(action.get("definition_json"));
  String from="FROM model_record r WHERE r.model_id=:m AND r.schema_version=:sv AND NOT r.archived AND "+scope.sql()+" AND NOT EXISTS(SELECT 1 FROM integration_sync_item i WHERE i.plan_id=:p AND i.action_id=:a AND i.action_version=:av AND i.record_id=r.id AND i.record_version=r.version) AND NOT EXISTS(SELECT 1 FROM integration_job j WHERE j.record_id=r.id AND j.action_id=:a AND j.status IN ('PENDING','RUNNING','RETRY','UNKNOWN','BLOCKED','FAILED'))";
  var rows=s.db.sql("SELECT r.id,r.version,r.model_id,r.data::text AS data_json "+from+" ORDER BY r.updated_at,r.id LIMIT :lim FOR UPDATE OF r SKIP LOCKED").params(scope.params()).param("m",model).param("sv",action.get("model_version")).param("p",id).param("a",p.get("action_id")).param("av",p.get("action_version")).param("lim",p.get("batch_size")).query().listOfRows();
  UUID run=UUID.randomUUID();s.db.sql("INSERT INTO integration_sync_run(id,plan_id,plan_version,actor,status,request_id) VALUES(:r,:p,:v,:u,'QUEUED',:request)").param("r",run).param("p",id).param("v",p.get("version")).param("u",actor).param("request",request).update();int queued=0,skipped=0;
  for(var record:rows){UUID recordId=(UUID)record.get("id");boolean eligible=actions.available(definition,record,actor);UUID job=null;if(eligible){String key="sync:"+id+":"+p.get("action_id")+":"+p.get("action_version")+":"+recordId+":"+record.get("version");var result=actions.execute((String)p.get("action_id"),integer(p,"action_version"),recordId,actor,key,false,Map.of());job=UUID.fromString((String)result.get("jobId"));queued++;}else skipped++;
   s.db.sql("INSERT INTO integration_sync_item(plan_id,action_id,action_version,record_id,record_version,run_id,job_id,outcome) VALUES(:p,:a,:av,:r,:rv,:run,:job,:outcome)").param("p",id).param("a",p.get("action_id")).param("av",p.get("action_version")).param("r",recordId).param("rv",record.get("version")).param("run",run).param("job",job).param("outcome",eligible?"QUEUED":"SKIPPED").update();
  }
  s.db.sql("UPDATE integration_sync_run SET status=:s,queued=:q,skipped=:k,code=:code WHERE id=:id").param("s",queued>0?"QUEUED":"SKIPPED").param("q",queued).param("k",skipped).param("code",rows.isEmpty()?"NO_NEW_AUTHORIZED_RECORDS":"DISCOVERED").param("id",run).update();s.db.sql("UPDATE integration_sync_plan SET next_run_at=now()+interval '1 minute'*interval_minutes,last_code='DISCOVERED' WHERE id=:id").param("id",id).update();event("enqueue",id,Map.of("runId",run,"queued",queued,"skipped",skipped,"delegatedActor",actor,"remoteCompletion",false));return Map.of("id",run,"status",queued>0?"QUEUED":"SKIPPED","queued",queued,"skipped",skipped);
 }
 @Scheduled(fixedDelay=5000,initialDelay=12000) public void tick(){try(var ignored=AuditContext.system("system:sync-plan","scheduler")){
  // One plan per tick and a database claim prevents overlapping workers on multiple servers.
  var due=s.db.sql("SELECT id FROM integration_sync_plan WHERE enabled AND next_run_at<=now() ORDER BY next_run_at,id LIMIT 1").query(UUID.class).list();if(due.isEmpty())return;UUID id=due.getFirst();int[] attemptedVersion={-1};
  try{tx.executeWithoutResult(t->{s.policy.lockUse();var rows=s.db.sql("SELECT id FROM integration_sync_plan WHERE id=:id AND enabled AND next_run_at<=now() FOR UPDATE SKIP LOCKED").param("id",id).query(UUID.class).list();if(!rows.isEmpty()){attemptedVersion[0]=integer(plan(id,false),"version");run(id,UUID.randomUUID(),"system:sync-plan",null,true);}});}
  catch(Exception failure){tx.executeWithoutResult(t->{s.policy.lockUse();var p=plan(id,true);if(attemptedVersion[0]<0||integer(p,"version")!=attemptedVersion[0]||!Boolean.TRUE.equals(p.get("enabled")))return;s.db.sql("UPDATE integration_sync_plan SET enabled=false,version=version+1,last_code='AUTHORIZATION_OR_CONFIGURATION',updated_at=now() WHERE id=:id").param("id",id).update();s.db.sql("INSERT INTO integration_sync_run(id,plan_id,plan_version,actor,status,code,request_id) VALUES(:r,:p,:v,:u,'BLOCKED','AUTHORIZATION_OR_CONFIGURATION',:request)").param("r",UUID.randomUUID()).param("p",id).param("v",p.get("version")).param("u",p.get("actor")).param("request",UUID.randomUUID()).update();event("blocked",id,Map.of("disabled",true,"reason","AUTHORIZATION_OR_CONFIGURATION"));});}
 }catch(Exception failure){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Sync plan deferred: {}",failure.getClass().getSimpleName());}}
}
