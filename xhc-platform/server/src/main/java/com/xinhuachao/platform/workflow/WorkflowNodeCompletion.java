package com.xinhuachao.platform.workflow;

import java.util.*;
import org.flowable.engine.delegate.*;
import org.springframework.stereotype.Component;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Executes once after all required participants finish, before entering the next node. */
@Component("workflowNodeCompletion")
public class WorkflowNodeCompletion implements JavaDelegate {
 private final org.springframework.jdbc.core.simple.JdbcClient db;private final com.xinhuachao.platform.audit.AuditService audit;private final ModelService s;private final BusinessActionService actions;
 public WorkflowNodeCompletion(ModelService s,BusinessActionService actions,org.springframework.jdbc.core.simple.JdbcClient db,com.xinhuachao.platform.audit.AuditService audit){this.s=s;this.actions=actions;this.db=db;this.audit=audit;}
 @Override public void execute(DelegateExecution execution){
  UUID id=UUID.fromString((String)execution.getVariable("runId"));String nodeId=execution.getCurrentActivityId().substring("complete_".length());
  var r=db.sql("SELECT r.*,v.definition::text AS definition_json FROM workflow_run r JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision WHERE r.id=:id").param("id",id).query().singleRow();
  var definition=s.parse(r.get("definition_json"));var node=nodes(definition).stream().filter(n->nodeId.equals(n.get("id"))).findFirst().orElseThrow();
  String actor=(String)execution.getVariable("decisionActor"),key=(String)execution.getVariable("hookKey_"+nodeId);
  if(actor==null)throw ModelSchema.bad("缺少节点办理身份");
  actions.hooks(node,"after",(UUID)r.get("record_id"),actor,key==null?execution.getId():key);
  var data=s.parse(db.sql("SELECT data::text FROM model_record WHERE id=:id").param("id",r.get("record_id")).query(String.class).single());execution.setVariables(variables(definition,data));
  if(((List<?>)node.get("after")).contains("RECORD_CHECKPOINT")){
   db.sql("INSERT INTO workflow_action_execution(run_id,node_id,action,phase) VALUES (:id,:n,'RECORD_CHECKPOINT','AFTER')").param("id",id).param("n",nodeId).update();
   audit.record(op("business","流程引擎","flow:action","记录节点完成","workflow-run",id.toString()),"流程动作",List.of(),Map.of("nodeId",nodeId,"phase","AFTER","action","RECORD_CHECKPOINT"));
  }
 }
}
