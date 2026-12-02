package com.xinhuachao.platform.documents;

import java.util.*;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import com.xinhuachao.platform.audit.AuditContext;

/** Revoke the remote websocket as well as platform tickets; never wait for network under a policy lock. */
@Component
public class OfficeSessionMonitor {
 final OfficeDocumentService office;final TransactionTemplate tx;
 public OfficeSessionMonitor(OfficeDocumentService office,PlatformTransactionManager manager){this.office=office;tx=new TransactionTemplate(manager);}
 @Scheduled(fixedDelay=5000) public void check(){
  var s=office.s;
  for(var candidate:s.db.sql("SELECT id FROM document_office_session WHERE disconnected_at IS NULL AND checked_at<now()-interval '5 seconds' ORDER BY checked_at LIMIT 100").query().listOfRows()){
   UUID id=(UUID)candidate.get("id");
   try(var context=AuditContext.system("system:office-monitor","system:office-monitor")){
    Map<String,Object> revoked=tx.execute(t->{
     s.policy.lockUse();var rows=s.db.sql("SELECT *,expires_at<=now() AS expired FROM document_office_session WHERE id=:id AND disconnected_at IS NULL FOR UPDATE SKIP LOCKED").param("id",id).query().listOfRows();if(rows.isEmpty())return null;
     var row=rows.getFirst();boolean valid=!Boolean.TRUE.equals(row.get("expired"));
     if(valid)try{for(var member:s.db.sql("SELECT m.*,ss.document_id,ss.base_revision,ss.current_revision,ss.config_version,ss.closed FROM document_office_member m JOIN document_office_session ss ON ss.id=m.session_id WHERE ss.id=:id").param("id",id).query().listOfRows())office.authorize(member);}catch(org.springframework.web.server.ResponseStatusException denied){valid=false;}
     s.db.sql("UPDATE document_office_session SET checked_at=now(),closed=closed OR :invalid WHERE id=:id").param("invalid",!valid).param("id",id).update();return valid?null:row;
    });
    if(revoked==null)continue;
    var result=office.command("drop",revoked.get("editor_key").toString(),revoked.get("service_url").toString(),office.crypto.decrypt((String)revoked.get("service_secret_cipher")));
    // 1 means the key no longer exists in the remote cache: there is no websocket to revoke.
    int code=result.get("error") instanceof Number n?n.intValue():-1;
    tx.executeWithoutResult(t->{if(code==0||code==1)s.db.sql("UPDATE document_office_session SET disconnected_at=now() WHERE id=:id").param("id",id).update();s.event("文档中心","document:office-disconnect",revoked.get("document_id"),Map.of("sessionId",id,"confirmed",code==0||code==1,"result",code));});
   }catch(Exception failure){
    // Bounded retry; no URLs, credentials, editor content or remote response bodies in logs.
    try(var context=AuditContext.system("system:office-monitor","system:office-monitor")){tx.executeWithoutResult(t->{s.db.sql("UPDATE document_office_session SET checked_at=now()+interval '25 seconds' WHERE id=:id").param("id",id).update();s.event("文档中心","document:office-disconnect-retry",id,Map.of("reason","service-or-audit-unavailable"));});}catch(Exception ignored){}
   }
  }
 }
}
