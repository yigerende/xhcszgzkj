package com.xinhuachao.platform.workflow;
import java.util.*;
import org.springframework.stereotype.Component;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.flowable.task.service.delegate.*;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@Component("workflowNodeListener")
public class WorkflowNodeListener implements TaskListener {
 private final com.xinhuachao.platform.identity.AccessPolicy policy;private final JdbcClient db;private final ModelService models;private final FlowParticipants people;private final AuditService audit;private final com.xinhuachao.platform.messages.MessageService messages;
 public WorkflowNodeListener(JdbcClient db,ModelService models,FlowParticipants people,AuditService audit,com.xinhuachao.platform.messages.MessageService messages,com.xinhuachao.platform.identity.AccessPolicy policy){this.policy=policy;this.messages=messages;this.db=db;this.models=models;this.people=people;this.audit=audit;}
 @Override public void notify(DelegateTask task){
  var id=UUID.fromString((String)task.getVariable("runId"));
  var r=db.sql("SELECT r.*,v.definition::text AS definition_json,m.data::text AS data_json,m.model_id,m.schema_version FROM workflow_run r JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision JOIN model_record m ON m.id=r.record_id WHERE r.id=:id").param("id",id).query().singleRow();
  var d=models.parse(r.get("definition_json"));var node=nodes(d).stream().filter(n->n.get("id").equals(task.getTaskDefinitionKey())).findFirst().orElseThrow();
  boolean prepared=task.getVariable("participants_"+node.get("id")) instanceof List<?>;var candidates=task.getAssignee()!=null?List.of(task.getAssignee()):prepared?((List<?>)task.getVariable("participants_"+node.get("id"))).stream().map(Object::toString).toList():people.resolveNode(node,people.context(r,models.parse(r.get("data_json")))).users();if(candidates.isEmpty())throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.CONFLICT,"节点“"+node.get("name")+"”没有具有当前审批权限的人员，请联系管理员");
  if(FlowOperatorPlan.configured(node)){String raw=(String)task.getVariable("operator_plan_"+node.get("id"));if(raw==null)throw ModelSchema.bad("缺少已固定的操作人规则");task.setVariableLocal("operatorPlan",raw);candidates=FlowOperatorPlan.active(FlowOperatorPlan.parse(raw,new tools.jackson.databind.ObjectMapper()));}
  if(task.getAssignee()==null)candidates.forEach(task::addCandidateUser);
  var clocks=db.sql("SELECT * FROM workflow_sla_rule WHERE workflow_id=:flow AND node_id=:node AND enabled").param("flow",r.get("workflow_id")).param("node",node.get("id")).query().listOfRows();
  if(!clocks.isEmpty()){var c=clocks.getFirst();if(policy.permissions(c.get("actor").toString()).contains("flows:operate")){db.sql("INSERT INTO workflow_task_clock(task_id,run_id,node_id,rule_version,due_at,remind_at,supervisor,actor) VALUES (:task,:run,:node,:version,now()+make_interval(mins=>:due),now()+make_interval(mins=>:due-:remind),:supervisor,:actor) ON CONFLICT DO NOTHING").param("task",task.getId()).param("run",id).param("node",node.get("id")).param("version",c.get("version")).param("due",c.get("due_minutes")).param("remind",c.get("remind_minutes")).param("supervisor",c.get("supervisor")).param("actor",c.get("actor")).update();audit.record(op("business","流程运营","flow:timer-start","记录节点办理时限","workflow-run",id.toString()),"节点时限",List.of(),Map.of("taskId",task.getId(),"ruleVersion",c.get("version")));}}
  for(String user:candidates)messages.send("TASK",user,"你有新的审批待办","请进入流程中心查看和办理。",id,"task:"+task.getId()+":"+user);
  if(!prepared&&((List<?>)node.get("before")).contains("VALIDATE_FORM")){
   ModelSchema.data(models.parse(models.release((String)r.get("model_id"),integer(r,"schema_version")).get("schema_json")),models.parse(r.get("data_json")));
   db.sql("INSERT INTO workflow_action_execution(run_id,node_id,action,phase) VALUES (:id,:node,'VALIDATE_FORM','BEFORE')").param("id",id).param("node",node.get("id")).update();
   audit.record(op("business","流程引擎","flow:action","执行节点前置校验","workflow-run",id.toString()),"流程动作",List.of(),Map.of("nodeId",node.get("id"),"action","VALIDATE_FORM","phase","BEFORE"));
  }
 }
}
