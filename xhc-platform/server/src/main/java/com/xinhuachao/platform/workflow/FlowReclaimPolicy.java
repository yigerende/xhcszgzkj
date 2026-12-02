package com.xinhuachao.platform.workflow;

import java.util.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Withdraw is a whole-process permission; reclaim belongs to the submitting node. */
public final class FlowReclaimPolicy {
 private FlowReclaimPolicy(){}
 public static void validateNode(Map<String,Object> n){if(!n.containsKey("reclaim"))return;if(!(n.get("reclaim") instanceof Map<?,?> c)||!Set.of("beforeRead","afterRead").containsAll(c.keySet())||c.values().stream().anyMatch(x->!(x instanceof Boolean)))throw bad("节点收回配置无效");}
 public static void validate(Map<String,Object> d){if(!d.containsKey("withdrawal"))return;if(!(d.get("withdrawal") instanceof Map<?,?> c)||!Set.of("operatorNodes","targetNodes","allTargets","allowNotify","executeBefore","opinionRequired").containsAll(c.keySet()))throw bad("撤回管理配置无效");var ids=new HashSet<String>(List.of("napplication"));nodes(d).forEach(n->ids.add((String)n.get("id")));for(String k:List.of("operatorNodes","targetNodes")){if(!(c.get(k) instanceof List<?> xs)||xs.size()>61||!ids.containsAll(xs)||new HashSet<>(xs).size()!=xs.size())throw bad("请选择有效的撤回节点范围");}for(String k:List.of("allTargets","allowNotify","executeBefore","opinionRequired"))if(!(c.get(k) instanceof Boolean))throw bad("撤回选项无效");}
 public static Map<String,Object> settings(Map<String,Object> d){return d.get("withdrawal") instanceof Map<?,?>?map(d.get("withdrawal")):Map.of();}
 public static Map<String,Object> state(FlowService s,Map<String,Object> run,String user){
  var result=new LinkedHashMap<String,Object>();result.put("canWithdraw",false);result.put("canReclaim",false);result.put("reclaimNode","");result.put("withdrawOpinionRequired",true);result.put("withdrawAllowNotify",false);
  if(!s.policy.permissions(user).contains("workflow:withdraw")||!"PENDING".equals(run.get("status"))||run.get("paused_at")!=null)return result;
  var d=s.models.parse(run.get("definition_json"));var active=s.active(run);if(active.isEmpty()||active.stream().anyMatch(t->t.getTaskDefinitionKey().equals("revision")))return result;
  var config=settings(d);boolean owner=user.equals(run.get("applicant"));
  if(FlowFeatures.allowed(d,"withdraw")){
   boolean allowed;if(config.isEmpty())allowed=owner&&s.db.sql("SELECT count(*) FROM workflow_decision WHERE run_id=:r AND decision NOT IN ('RESUBMIT','SUBMIT')").param("r",run.get("id")).query(Integer.class).single()==0;
   else {var operators=(List<?>)config.get("operatorNodes");allowed=(owner&&operators.contains("napplication"))||(!operators.isEmpty()&&s.db.sql("SELECT EXISTS(SELECT 1 FROM workflow_decision WHERE run_id=:r AND actor=:u AND decision='APPROVE' AND node_id IN (:nodes))").param("r",run.get("id")).param("u",user).param("nodes",operators).query(Boolean.class).single());allowed&=Boolean.TRUE.equals(config.get("allTargets"))||active.stream().allMatch(t->((List<?>)config.get("targetNodes")).contains(t.getTaskDefinitionKey()));result.put("withdrawOpinionRequired",config.get("opinionRequired"));result.put("withdrawAllowNotify",config.get("allowNotify"));}
   result.put("canWithdraw",allowed);
  }
  // A reclaim must be the most recent submission, with no downstream decision since it.
  var last=s.db.sql("SELECT node_id,actor,decision,created_at FROM workflow_decision WHERE run_id=:r AND decision IN ('APPROVE','RETURN','REJECT','RESUBMIT') ORDER BY id DESC LIMIT 1").param("r",run.get("id")).query().listOfRows();
  boolean resubmitted=s.db.sql("SELECT EXISTS(SELECT 1 FROM workflow_operation o WHERE o.run_id=:r AND o.action='RESUBMIT' AND NOT EXISTS(SELECT 1 FROM workflow_decision d WHERE d.run_id=o.run_id AND d.decision IN ('APPROVE','RETURN','REJECT') AND d.created_at>=o.created_at))").param("r",run.get("id")).query(Boolean.class).single();
  String target=owner&&(last.isEmpty()||resubmitted||"RESUBMIT".equals(last.getFirst().get("decision")))?"napplication":!last.isEmpty()&&user.equals(last.getFirst().get("actor"))?(String)last.getFirst().get("node_id"):"";
  var node=FlowService.configuredNodes(d).stream().filter(n->target.equals(n.get("id"))).findFirst().orElse(null);if(node==null||!(node.get("reclaim") instanceof Map<?,?> c)||active.stream().anyMatch(t->target.equals(t.getTaskDefinitionKey()))||active.stream().map(t->t.getTaskDefinitionKey()).distinct().count()!=1)return result;
  // Do not collapse parallel branches or recall a historical round after administrative operations.
  if(d.get("routing")!=null&&containsParallel(d.get("routing")))return result;
  if(!target.equals("napplication")&&!last.isEmpty()&&s.db.sql("SELECT EXISTS(SELECT 1 FROM workflow_operation WHERE run_id=:r AND created_at>=:at AND action IN ('RECLAIM','WITHDRAW','RESUBMIT')) OR EXISTS(SELECT 1 FROM workflow_intervention WHERE run_id=:r AND created_at>=:at AND action IN ('RETURN','JUMP'))").param("r",run.get("id")).param("at",last.getFirst().get("created_at")).query(Boolean.class).single())return result;
  if(!target.equals("napplication")&&!s.assignmentAllowed(run,node,user,false))return result;
  boolean read=s.db.sql("SELECT EXISTS(SELECT 1 FROM workflow_document_view WHERE run_id=:r AND task_id IN (:tasks))").param("r",run.get("id")).param("tasks",active.stream().map(t->t.getId()).toList()).query(Boolean.class).single();
  result.put("canReclaim",Boolean.TRUE.equals(c.get(read?"afterRead":"beforeRead")));result.put("reclaimNode",target);result.put("reclaimViewed",read);return result;
 }
 private static boolean containsParallel(Object value){if(value instanceof Map<?,?> m)return "PARALLEL".equals(m.get("type"))||m.values().stream().anyMatch(FlowReclaimPolicy::containsParallel);return value instanceof List<?> l&&l.stream().anyMatch(FlowReclaimPolicy::containsParallel);}
}
