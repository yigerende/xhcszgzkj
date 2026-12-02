package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import com.xinhuachao.platform.audit.AuditContext;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@Component public class ConfiguredChangeWorker {
 final ModelService s;final ConfiguredChangeService changes;final TransactionTemplate tx;
 public ConfiguredChangeWorker(ModelService s,ConfiguredChangeService changes,PlatformTransactionManager manager){this.s=s;this.changes=changes;tx=new TransactionTemplate(manager);tx.setTimeout(10);}
 @Scheduled(fixedDelay=3000,initialDelay=8000) public void tick(){try(var audit=AuditContext.system("system:configured-change","scheduler")){
  var ids=s.db.sql("SELECT id FROM configured_change_job WHERE status='PENDING' AND EXISTS(SELECT 1 FROM model_record r WHERE r.id=record_id AND (r.approval_status NOT IN ('PENDING','RETURNED','DRAFT') OR r.archived)) AND available_on <= (now() AT TIME ZONE 'Asia/Shanghai')::date ORDER BY available_on,created_at LIMIT 10").query(UUID.class).list();
  for(UUID id:ids){try{tx.executeWithoutResult(t->{s.policy.lockChanges();var rows=s.db.sql("SELECT *,source_data::text AS source_json FROM configured_change_job WHERE id=:id AND status='PENDING' AND available_on <= (now() AT TIME ZONE 'Asia/Shanghai')::date FOR UPDATE SKIP LOCKED").param("id",id).query().listOfRows();if(rows.isEmpty())return;var job=rows.getFirst();AuditContext.detail("delegatedActor",job.get("actor"));var source=s.db.sql("SELECT approval_status,archived FROM model_record WHERE id=:r").param("r",job.get("record_id")).query().singleRow();if(Boolean.TRUE.equals(source.get("archived"))||!"APPROVED".equals(source.get("approval_status"))){finish(id,"CANCELLED","来源审批未通过或已归档");return;}changes.apply(job);finish(id,"SUCCESS","APPLIED");});}catch(Exception e){String status=e instanceof org.springframework.web.server.ResponseStatusException r&&r.getStatusCode().value()==403?"BLOCKED":"FAILED";String code=e instanceof org.springframework.web.server.ResponseStatusException r?Objects.toString(r.getReason(),"变更校验未通过"):"办理失败，请核对授权、版本与未完成事项";tx.executeWithoutResult(t->{s.policy.lockChanges();finish(id,status,code);});}}
 }catch(Exception e){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Configured change deferred: {}",e.getClass().getSimpleName());}}
 void finish(UUID id,String status,String code){int count=s.db.sql("UPDATE configured_change_job SET status=:s,last_code=:c,attempts=attempts+1,finished_at=now() WHERE id=:id AND status='PENDING'").param("id",id).param("s",status).param("c",code.substring(0,Math.min(code.length(),200))).update();if(count==0)return;s.db.sql("UPDATE business_action_execution SET outcome=:s WHERE id=(SELECT execution_id FROM configured_change_job WHERE id=:id)").param("id",id).param("s",status).update();s.audit.record(op("business","业务动作","change:result","处理审批后变更任务","configured-change",id.toString()),"审批后办理",List.of(),Map.of("status",status,"valuesOmitted",true));}
}
