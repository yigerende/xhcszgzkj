package com.xinhuachao.platform.audit;

import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.*;
import org.springframework.transaction.annotation.*;
import org.springframework.transaction.support.*;
import tools.jackson.databind.ObjectMapper;

@Service
public class AuditService {
    public record Change(String field,String label,Object before,Object after) {}
    public static Change change(String field,String label,Object before,Object after) {return new Change(field,label,before,after);}
    public static final class Unavailable extends RuntimeException { public Unavailable(Throwable cause) {super("Audit persistence unavailable",cause);} }
    private final JdbcClient db;
    private final ObjectMapper json;
    private final TransactionTemplate independent;
    public AuditService(JdbcClient db,ObjectMapper json,PlatformTransactionManager transactions) {
        this.db=db;this.json=json;independent=new TransactionTemplate(transactions);
        independent.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        independent.setTimeout(10);
    }
    public void identify(AuditContext.State s,Authentication auth) {
        if(auth==null || !auth.isAuthenticated() || auth instanceof AnonymousAuthenticationToken)return;
        s.actor=auth.getName();s.actorType="HUMAN";
        var rows=db.sql("SELECT u.display_name,u.org_id,o.name AS org_name FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u")
            .param("u",auth.getName()).query().listOfRows();
        if(!rows.isEmpty()) {var r=rows.getFirst();s.actorName=(String)r.get("display_name");s.orgId=(String)r.get("org_id");s.orgName=(String)r.get("org_name");}
        s.roles=db.sql("SELECT role_code FROM user_role WHERE username=:u ORDER BY role_code").param("u",auth.getName()).query(String.class).list();
    }
    public long independent(AuditContext.State s,String stage,String outcome,int status) {
        try {return independent.execute(tx->insert(s,s.operation,null,stage,outcome,status,List.of(),s.details));}
        catch(RuntimeException e) {throw new Unavailable(e);}
    }
    /** Invoked inside the business transaction. A rollback removes the success evidence too. */
    @Transactional(propagation=Propagation.MANDATORY)
    public void record(AuditCatalog.Operation operation,String name,List<Change> changes,Map<String,Object> metadata) {
        var s=Objects.requireNonNull(AuditContext.current(),"Audited writes require request context");
        var safeChanges=changes.stream().filter(c->!Objects.equals(c.before(),c.after())).toList();
        var details=new LinkedHashMap<>(s.details);details.putAll(metadata);
        try {insert(s,operation,name,"BUSINESS","SUCCESS",200,safeChanges,details);}
        catch(RuntimeException e) {throw new Unavailable(e);}
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() {s.businessCommitted=true;}
        });
    }
    private long insert(AuditContext.State s,AuditCatalog.Operation op,String name,String stage,String outcome,int status,List<Change> changes,Map<String,Object> details) {
        return db.sql("""
          INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,object_name,stage,outcome,trust,
            actor_type,actor_name,org_id,org_name,roles,source,ip,device,request_id,parent_id,reason_code,http_status,duration_ms,details,changes)
          VALUES (:actor,:action,:resource,:category,:module,:summary,:type,:name,:stage,:outcome,:trust,
            :actorType,:actorName,:orgId,:orgName,CAST(:roles AS jsonb),:source,:ip,:device,:request,:parent,:reason,:status,:duration,CAST(:details AS jsonb),CAST(:changes AS jsonb)) RETURNING id
          """).param("actor",s.actor).param("action",op.action()).param("resource",op.resourceId())
          .param("category",op.category()).param("module",op.module()).param("summary",op.summary()).param("type",op.objectType())
          .param("name",name).param("stage",stage).param("outcome",outcome)
          .param("trust",s.clientReported?"client_reported":"server_confirmed")
          .param("actorType",s.actorType).param("actorName",s.actorName).param("orgId",s.orgId).param("orgName",s.orgName)
          .param("roles",json.writeValueAsString(s.roles)).param("source",s.source).param("ip",s.ip).param("device",s.device)
          .param("request",s.requestId).param("parent",s.attemptId==0?null:s.attemptId).param("reason",s.reason)
          .param("status",status==0?null:status).param("duration",stage.equals("ATTEMPT")?null:(System.nanoTime()-s.started)/1_000_000)
          .param("details",json.writeValueAsString(details)).param("changes",json.writeValueAsString(changes)).query(Long.class).single();
    }
}
