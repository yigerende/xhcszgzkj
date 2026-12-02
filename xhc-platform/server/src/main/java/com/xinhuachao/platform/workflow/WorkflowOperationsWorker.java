package com.xinhuachao.platform.workflow;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import com.xinhuachao.platform.audit.*;

@Service public class WorkflowOperationsWorker {
 final FlowService f;final WorkflowOperationsAdmin ops;final TransactionTemplate tx;
 public WorkflowOperationsWorker(FlowService f,WorkflowOperationsAdmin ops,PlatformTransactionManager manager){this.f=f;this.ops=ops;this.tx=new TransactionTemplate(manager);}
 void item(String actor,String key,Runnable work){try(var ctx=AuditContext.system("system:workflow-operations",actor)){var state=AuditContext.current();state.operation=AuditCatalog.op("business","流程运营","flow:timer","处理节点时限提醒","workflow-timer",key);state.attemptId=f.audit.independent(state,"ATTEMPT","STARTED",0);try{tx.executeWithoutResult(st->{f.policy.lockUse();f.policy.lockCommand("flow-clock:"+key);work.run();});f.audit.independent(state,"RESULT","SUCCESS",200);}catch(Exception e){state.reason="TIMER_"+e.getClass().getSimpleName();f.audit.independent(state,"RESULT","FAILURE",500);throw e;}}catch(Exception e){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Workflow timer failed: {}",e.getClass().getSimpleName());}}
 @Scheduled(fixedDelay=30000,initialDelay=45000) public void tick(){run();}
 public void run(){
  // Clocks are captured atomically by WorkflowNodeListener at task entry.
  for(var clock:f.db.sql("SELECT c.* FROM workflow_task_clock c JOIN act_ru_task t ON t.id_=c.task_id JOIN workflow_run r ON r.id=c.run_id WHERE r.paused_at IS NULL AND t.suspension_state_=1 AND ((NOT c.reminded AND c.remind_at<=now()) OR (NOT c.escalated AND c.due_at<=now())) ORDER BY c.due_at,c.task_id LIMIT 50").query().listOfRows())item(clock.get("actor").toString(),clock.get("task_id").toString(),()->{var r=f.run((UUID)clock.get("run_id"),true);if(r.get("paused_at")!=null)return;var c=f.db.sql("SELECT *,due_at<=now() AS overdue,remind_at<=now() AS remind_due FROM workflow_task_clock WHERE task_id=:task FOR UPDATE").param("task",clock.get("task_id")).query().singleRow();var t=f.active(r).stream().filter(x->x.getId().equals(c.get("task_id"))).findFirst().orElse(null);if(t==null||!"PENDING".equals(r.get("status"))||!Boolean.TRUE.equals(c.get("overdue"))&&!Boolean.TRUE.equals(c.get("remind_due")))return;boolean allowed=f.policy.permissions(c.get("actor").toString()).contains("flows:operate"),overdue=Boolean.TRUE.equals(c.get("overdue"));var users=allowed?ops.recipients(r,t):Set.<String>of();if(!Boolean.TRUE.equals(c.get("reminded")))for(String u:users)f.messages.sendTarget("FLOW_DUE",u,"审批节点办理提醒","当前审批节点即将到期，请及时处理。",(UUID)r.get("id"),"FLOW","flow-due:"+t.getId()+":"+u,false);
   if(overdue&&!Boolean.TRUE.equals(c.get("escalated"))){for(String u:users)f.messages.sendTarget("FLOW_OVERDUE",u,"审批节点已超时","当前节点已超过设置的办理时限，请及时处理。",(UUID)r.get("id"),"FLOW","flow-overdue:"+t.getId()+":"+u,false);String supervisor=(String)c.get("supervisor");if(allowed&&supervisor!=null&&f.policy.permissions(supervisor).contains("flows:operate"))f.messages.sendTarget("FLOW_OVERDUE",supervisor,"流程超时督办","请到管理后台的流程运营查看超时任务，督办不自动改变审批结果。",null,"ANNOUNCEMENT","flow-supervise:"+t.getId()+":"+supervisor,false);f.operation((UUID)r.get("id"),c.get("actor").toString(),"OVERDUE","节点超时，已进行授权提醒检查");}
   f.db.sql("UPDATE workflow_task_clock SET reminded=true,escalated=escalated OR :overdue WHERE task_id=:task").param("task",t.getId()).param("overdue",overdue).update();f.event("timer-remind",r.get("id").toString(),"处理节点到期或超时提醒",Map.of("taskId",t.getId(),"overdue",overdue,"authorized",allowed,"recipientCount",users.size()));});
 }
}
