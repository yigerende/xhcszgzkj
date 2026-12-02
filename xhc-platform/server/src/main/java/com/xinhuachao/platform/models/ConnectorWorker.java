package com.xinhuachao.platform.models;

import java.util.*;
import java.net.http.*;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.*;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import com.xinhuachao.platform.audit.AuditContext;
import static com.xinhuachao.platform.models.ModelService.integer;
import static com.xinhuachao.platform.models.ModelSchema.cast;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@Component @EnableScheduling public class ConnectorWorker {
 private final ModelService s;private final ConnectorService connectors;private final ModelAccessService access;private final TransactionTemplate tx;
 private final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).followRedirects(HttpClient.Redirect.NEVER).build();
 public ConnectorWorker(ModelService s,ConnectorService connectors,ModelAccessService access,PlatformTransactionManager manager){this.s=s;this.connectors=connectors;this.access=access;tx=new TransactionTemplate(manager);tx.setTimeout(10);}
 private void audit(UUID id,String action,String status){s.db.sql("INSERT INTO integration_job_attempt(job_id,phase,status,code,http_status) SELECT id,:phase,:status,last_code,http_status FROM integration_job WHERE id=:id").param("id",id).param("phase",action).param("status",status).update();s.audit.record(op("business","接口连接器","connector:"+action,"处理可靠接口执行任务","integration-job",id.toString()),"接口执行",List.of(),Map.of("status",status,"requestResponseContentOmitted",true));}
 @Scheduled(fixedDelay=1000,initialDelay=5000) public void tick(){
  try(var ignored=AuditContext.system("system:connector","scheduler")){
   tx.executeWithoutResult(t->{for(var r:s.db.sql("SELECT id,execution_id FROM integration_job WHERE status='RUNNING' AND started_at<now()-interval '1 minute' FOR UPDATE SKIP LOCKED").query().listOfRows()){UUID id=(UUID)r.get("id");s.db.sql("UPDATE integration_job SET status='UNKNOWN',last_code='INTERRUPTED_DISPATCH',version=version+1,finished_at=now() WHERE id=:id").param("id",id).update();s.db.sql("UPDATE business_action_execution SET outcome='UNKNOWN' WHERE id=:id").param("id",r.get("execution_id")).update();audit(id,"interrupted","UNKNOWN");}});
   var job=tx.execute(t->claim());if(job==null)return;dispatch(job);
  }catch(Exception failure){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Connector worker deferred: {}",failure.getClass().getSimpleName());}
 }
 private Map<String,Object> claim(){s.policy.lockUse();var rows=s.db.sql("SELECT j.*,j.payload::text AS payload_json,e.action_version,e.request_key,e.result::text AS result_json FROM integration_job j JOIN business_action_execution e ON e.id=j.execution_id WHERE j.status IN ('PENDING','RETRY') AND j.available_at<=now() ORDER BY j.available_at,j.dispatch_sequence LIMIT 1 FOR UPDATE OF j SKIP LOCKED").query().listOfRows();if(rows.isEmpty())return null;var job=rows.getFirst();UUID id=(UUID)job.get("id");String actor=(String)job.get("actor");AuditContext.detail("delegatedActor",actor);
  try{
   if(s.db.sql("SELECT EXISTS(SELECT 1 FROM integration_sync_item WHERE job_id=:id)").param("id",id).query(Boolean.class).single())s.require(actor,"sync:operate");
   s.require(actor,"action:"+job.get("action_id")+":execute","connector:"+job.get("connector_id")+":use");var connector=connectors.release((String)job.get("connector_id"),integer(job,"connector_version"));var contract=s.parse(connector.get("definition_json"));connectors.validate(contract);
   var action=s.db.sql("SELECT a.enabled,a.model_id,r.definition::text AS definition_json FROM business_action a JOIN business_action_release r ON r.action_id=a.id WHERE a.id=:id AND r.version=:v").param("id",job.get("action_id")).param("v",job.get("action_version")).query().singleRow();if(!Boolean.TRUE.equals(action.get("enabled")))throw ModelSchema.bad("Action disabled");
   if(!String.valueOf(job.get("request_key")).startsWith("hook:"))access.record((String)action.get("model_id"),(UUID)job.get("record_id"),actor,false,false);
   var rights=access.fields((String)action.get("model_id"),actor);var d=s.parse(action.get("definition_json"));for(Object raw:cast(d.get("fields")).values()){var m=cast(raw);if(m.get("source") instanceof String source&&"HIDDEN".equals(rights.get(source)))throw ModelSchema.bad("Field authorization revoked");}
   job.put("contract",contract);job.put("secret",connectors.decrypt((String)connector.get("secret_cipher")));
  }catch(org.springframework.web.server.ResponseStatusException|IllegalStateException denied){s.db.sql("UPDATE integration_job SET status='BLOCKED',version=version+1,last_code='AUTHORIZATION_OR_CONFIGURATION',finished_at=now() WHERE id=:id").param("id",id).update();s.db.sql("UPDATE business_action_execution SET outcome='BLOCKED' WHERE id=:id").param("id",job.get("execution_id")).update();audit(id,"blocked","BLOCKED");return null;}
  s.db.sql("UPDATE integration_job SET status='RUNNING',attempts=attempts+1,version=version+1,started_at=now(),last_code=NULL WHERE id=:id").param("id",id).update();audit(id,"dispatch","RUNNING");return job;
 }
 private void dispatch(Map<String,Object> job){UUID id=(UUID)job.get("id");var contract=cast(job.get("contract"));String status="UNKNOWN",code="TRANSPORT_UNCERTAIN";Integer httpStatus=null;
  try{
   var request=HttpRequest.newBuilder(connectors.uri((String)contract.get("url"))).timeout(Duration.ofMillis(((Number)contract.get("timeoutMs")).intValue())).header("Idempotency-Key",id.toString()).header("Content-Type","application/json");
   cast(contract.get("headers")).forEach((k,v)->{if(!k.equalsIgnoreCase("Content-Type"))request.header(k,(String)v);});if(job.get("secret") instanceof String secret)request.header("Authorization","Bearer "+secret);
   String method=(String)contract.get("method");if(method.equals("GET")){var payload=s.parse(job.get("payload_json"));var query=new ArrayList<String>();for(var item:payload.entrySet()){if(item.getValue() instanceof Map<?,?>||item.getValue() instanceof Collection<?>)throw ModelSchema.bad("GET 参数仅支持基础类型");query.add(java.net.URLEncoder.encode(item.getKey(),StandardCharsets.UTF_8)+"="+java.net.URLEncoder.encode(Objects.toString(item.getValue(),""),StandardCharsets.UTF_8));}String suffix=String.join("&",query);if(suffix.length()>6000)throw ModelSchema.bad("GET 参数过长");request.uri(java.net.URI.create(contract.get("url")+(suffix.isEmpty()?"":"?"+suffix)));}request.method(method,method.equals("GET")?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString((String)job.get("payload_json"),StandardCharsets.UTF_8));
   // Discard response bodies to avoid unbounded memory and confidential response logs.
   var response=http.send(request.build(),HttpResponse.BodyHandlers.discarding());httpStatus=response.statusCode();
   if(httpStatus>=200&&httpStatus<300){status="SUCCESS";code="HTTP_SUCCESS";}
   else if(httpStatus>=300&&httpStatus<400){status="FAILED";code="REDIRECT_NOT_ALLOWED";}
   else if(httpStatus==429||httpStatus>=500){status=Boolean.TRUE.equals(contract.get("idempotent"))?"RETRY":"UNKNOWN";code="REMOTE_RETRYABLE_OR_UNCERTAIN";}
   else{status="FAILED";code="REMOTE_REJECTED";}
  }catch(org.springframework.web.server.ResponseStatusException invalid){status="FAILED";code="INVALID_PARAMETERS";}catch(HttpConnectTimeoutException|java.net.ConnectException unavailable){status="RETRY";code="CONNECTION_NOT_ESTABLISHED";}
  catch(Exception uncertain){status="UNKNOWN";code=uncertain instanceof HttpTimeoutException?"RESPONSE_TIMEOUT":"TRANSPORT_UNCERTAIN";}
  if(status.equals("RETRY")&&integer(job,"attempts")+1>=3){status="FAILED";code="RETRY_LIMIT";}
  final String outcome=status,reason=code;final Integer responseStatus=httpStatus;
  tx.executeWithoutResult(t->{AuditContext.detail("delegatedActor",job.get("actor"));s.db.sql("UPDATE integration_job SET status=:s,last_code=:c,http_status=:h,version=version+1,available_at=now()+interval '5 seconds',finished_at=CASE WHEN :s='RETRY' THEN NULL ELSE now() END WHERE id=:id AND status='RUNNING'").param("id",id).param("s",outcome).param("c",reason).param("h",responseStatus).update();s.db.sql("UPDATE business_action_execution SET outcome=:s WHERE id=:id").param("s",outcome).param("id",job.get("execution_id")).update();audit(id,"result",outcome);});
 }
}
