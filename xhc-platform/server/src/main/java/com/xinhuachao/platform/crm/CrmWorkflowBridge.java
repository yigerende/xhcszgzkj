package com.xinhuachao.platform.crm;

import java.util.*;
import org.springframework.stereotype.Component;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Called inside the existing Flowable transaction. A failure rolls back both domains. */
@Component public class CrmWorkflowBridge {
 private final JdbcClient db;private final AuditService audit;
 public CrmWorkflowBridge(JdbcClient db,AuditService audit){this.db=db;this.audit=audit;}
 public void completed(UUID run,String status){
  if(!Set.of("APPROVED","REJECTED","WITHDRAWN","TERMINATED").contains(status))return;
  String next=status.equals("APPROVED")?"已通过":status.equals("TERMINATED")?"已终止":"已拒绝";
  var rows=db.sql("UPDATE crm_record r SET status=:s,version=r.version+1,updated_at=now() FROM crm_approval a WHERE a.run_id=:run AND a.record_id=r.id AND r.status='待审批' AND NOT EXISTS(SELECT 1 FROM crm_approval n WHERE n.record_id=r.id AND n.created_at>a.created_at) RETURNING r.id,r.version").param("s",next).param("run",run).query().listOfRows();
  for(var r:rows)audit.record(op("business","CRM","crm:approval-result","流程结果同步 CRM 单据","crm-record",r.get("id").toString()),"CRM 审批结果",List.of(AuditService.change("version","版本",((Number)r.get("version")).intValue()-1,r.get("version"))),Map.of("runId",run.toString(),"result",status));
 }
}
