package com.xinhuachao.platform.models;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import com.xinhuachao.platform.audit.AuditContext;
@Component public class ModelAlertWorker {
 final ModelService s;final ModelAlertService alerts;final TransactionTemplate tx;
 public ModelAlertWorker(ModelService s,ModelAlertService alerts,PlatformTransactionManager manager){this.s=s;this.alerts=alerts;tx=new TransactionTemplate(manager);tx.setTimeout(15);}
 @Scheduled(fixedDelay=10000,initialDelay=20000) public void tick() throws Exception {try(var context=AuditContext.system("system:model-alert","scheduler")){
  var rules=s.db.sql("SELECT m.id,a->>'id' AS rule FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version CROSS JOIN LATERAL jsonb_array_elements(coalesce(r.schema->'alerts','[]')) a LEFT JOIN model_alert_state st ON st.model_id=m.id AND st.rule_key=a->>'id' WHERE m.deleted_at IS NULL AND (st.next_run IS NULL OR st.next_run<=now() OR st.release_version<>r.version) ORDER BY coalesce(st.next_run,'epoch'),m.id,a->>'id' LIMIT 8").query().listOfRows();
  for(var r:rules)try{tx.executeWithoutResult(t->alerts.scan(r.get("id").toString(),r.get("rule").toString(),false));}catch(Exception e){tx.executeWithoutResult(t->{s.policy.lockUse();s.db.sql("INSERT INTO model_alert_state(model_id,rule_key,release_version,status,next_run) SELECT id,:k,published_version,'FAILED',now()+interval '5 minutes' FROM business_model WHERE id=:m AND deleted_at IS NULL ON CONFLICT(model_id,rule_key) DO UPDATE SET status='FAILED',next_run=now()+interval '5 minutes'").param("m",r.get("id")).param("k",r.get("rule")).update();s.audit.record(com.xinhuachao.platform.audit.AuditCatalog.op("business","建模预警","model:alert-failed","预警检查失败","model",r.get("id").toString()),"业务预警暂不可用",java.util.List.of(),java.util.Map.of("rule",r.get("rule"),"errorType",e.getClass().getSimpleName()));});}
 }}
}
