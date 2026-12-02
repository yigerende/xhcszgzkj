package com.xinhuachao.platform.workflow;

import java.util.*;
import org.flowable.engine.delegate.*;
import org.springframework.stereotype.Component;
import org.springframework.jdbc.core.simple.JdbcClient;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Runs exactly once when entering a node, before Flowable expands its instances. */
@Component("workflowParticipantPreparation")
public class WorkflowParticipantPreparation implements JavaDelegate {
 private final WorkflowAutomaticNode copies;private final JdbcClient db;private final ModelService models;private final FlowParticipants people;private final ObjectMapper json;private final AuditService audit;private final BusinessActionService actions;
 public WorkflowParticipantPreparation(JdbcClient db,ModelService models,FlowParticipants people,ObjectMapper json,AuditService audit,BusinessActionService actions,WorkflowAutomaticNode copies){this.copies=copies;this.actions=actions;this.db=db;this.models=models;this.people=people;this.json=json;this.audit=audit;}
 @Override public void execute(DelegateExecution execution){
  UUID id=UUID.fromString((String)execution.getVariable("runId"));String nodeId=execution.getCurrentActivityId().substring("prepare_".length());
  var r=db.sql("SELECT r.*,v.definition::text AS definition_json,m.data::text AS data_json FROM workflow_run r JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision JOIN model_record m ON m.id=r.record_id WHERE r.id=:id").param("id",id).query().singleRow();
  var node=nodes(models.parse(r.get("definition_json"))).stream().filter(n->nodeId.equals(n.get("id"))).findFirst().orElseThrow();boolean monitor=nodeId.equals(execution.getVariable("monitor_jump_node"));boolean executeBefore=(!monitor||Boolean.TRUE.equals(execution.getVariable("monitor_jump_hooks")))&&!nodeId.equals(execution.getVariable("reclaim_skip_before"));execution.removeVariable("reclaim_skip_before");var override=monitor?((List<?>)execution.getVariable("monitor_jump_users")).stream().map(Object::toString).toList():List.<String>of();String hookKey=UUID.randomUUID().toString();execution.setVariable("hookKey_"+nodeId,hookKey);if(executeBefore)actions.hooks(node,"before",(UUID)r.get("record_id"),(String)r.get("applicant"),hookKey);else {var schema=people.context(r,models.parse(r.get("data_json"))).schema();try(var trace=models.trace.open((UUID)r.get("record_id"),id,(String)r.get("applicant"),nodeId,(String)node.get("name"),null,"BEFORE",schema,map(node.get("fields")))){models.trace.snapshot((UUID)r.get("record_id"),"NODE_ENTER",Map.of("hooksSkipped",true));}}
  var currentData=models.parse(db.sql("SELECT data::text FROM model_record WHERE id=:id").param("id",r.get("record_id")).query(String.class).single());execution.setVariables(variables(models.parse(r.get("definition_json")),currentData));var ctx=people.context(r,currentData);var resolution=monitor?new FlowParticipants.Resolution(override,List.of(Map.of("type","MONITOR_INTERVENTION","count",override.size())),false):people.resolveNode(node,ctx);if(monitor){execution.removeVariable("monitor_jump_node");execution.removeVariable("monitor_jump_users");execution.removeVariable("monitor_jump_hooks");}
  if(resolution.users().isEmpty())throw FlowService.conflict("节点“"+node.get("name")+"”没有符合权限和审批策略的人员，请配置组织关系或候补人员");
  execution.setVariable("participants_"+nodeId,new ArrayList<>(resolution.users()));
  if(FlowOperatorPlan.configured(node)){
   if(monitor)throw com.xinhuachao.platform.models.ModelSchema.bad("按操作人规则办理的节点不允许通过跳转覆盖其规则，请收回或退回后按配置重新解析");
   var plan=people.operatorPlan(node,ctx);var copyUsers=FlowOperatorPlan.takeCopies(plan);execution.setVariable("operator_plan_"+nodeId,json.writeValueAsString(plan));execution.setVariable("operator_wait_"+nodeId,!FlowOperatorPlan.active(plan).isEmpty());
   if(!copyUsers.isEmpty()){var copyRun=db.sql("SELECT r.*,v.name,v.definition::text AS definition_json,m.model_id,m.schema_version,m.version AS record_version,m.number FROM workflow_run r JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision JOIN model_record m ON m.id=r.record_id WHERE r.id=:id").param("id",id).query().singleRow();copies.sendCopies(copyRun,node,ctx.schema(),currentData,(String)r.get("applicant"),copyUsers);}
   if(FlowOperatorPlan.active(plan).isEmpty())execution.setVariable("decisionActor",r.get("applicant"));
  }
  var evidence=Map.of("monitorIntervention",monitor,"beforeHooksExecuted",executeBefore,"sources",resolution.evidence(),"fallbackUsed",resolution.fallbackUsed(),"mode",node.getOrDefault("approvalMode","ANY"));
  db.sql("INSERT INTO workflow_participant_resolution(run_id,node_id,execution_id,participants,evidence) VALUES (:r,:n,:e,CAST(:p AS jsonb),CAST(:v AS jsonb))").param("r",id).param("n",nodeId).param("e",execution.getId()).param("p",json.writeValueAsString(resolution.users())).param("v",json.writeValueAsString(evidence)).update();
  audit.record(op("business","流程引擎","flow:participants","解析并固定节点审批人员","workflow-run",id.toString()),"节点审批人员",List.of(),Map.of("nodeId",nodeId,"participantCount",resolution.users().size(),"fallbackUsed",resolution.fallbackUsed()));
  if(((List<?>)node.get("before")).contains("VALIDATE_FORM")){ModelSchema.data(ctx.schema(),ctx.data());db.sql("INSERT INTO workflow_action_execution(run_id,node_id,action,phase) VALUES (:id,:n,'VALIDATE_FORM','BEFORE')").param("id",id).param("n",nodeId).update();audit.record(op("business","流程引擎","flow:action","执行节点前置校验","workflow-run",id.toString()),"流程动作",List.of(),Map.of("nodeId",nodeId,"action","VALIDATE_FORM","phase","BEFORE"));}
 }
}
