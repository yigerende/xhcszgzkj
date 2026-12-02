package com.xinhuachao.platform.workflow;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/flows")
public class FlowInboxController {
 private final FlowService s;private final FlowHandledService handled;public FlowInboxController(FlowService s,FlowHandledService handled){this.s=s;this.handled=handled;}
 private static final String JOIN=" FROM workflow_run r JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision JOIN model_record m ON m.id=r.record_id AND r.deleted_at IS NULL ";
 private static final String COLUMNS="r.id,v.name,r.workflow_id,r.workflow_version,r.workflow_revision,r.record_id,m.number AS record_number,r.applicant,r.status,r.paused_at,r.created_at";
 private record InboxQuery(String columns,String from,String order,Map<String,Object> params){}
 @GetMapping("/inbox") public Map<String,Object> list(@RequestParam(defaultValue="mine") String mode,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="") String categoryId,Authentication auth){
  Pages.validate(page,pageSize);var query=query(mode,q,auth.getName());
  String from=query.from();
  if(!categoryId.isBlank()){
   query.params().put("category",category(categoryId));
   from+=" AND EXISTS(SELECT 1 FROM workflow_design category_design WHERE category_design.id=r.workflow_id AND category_design.category_id IN (WITH RECURSIVE tree AS (SELECT id FROM engine_category WHERE id=:category AND kind='flows' UNION SELECT c.id FROM engine_category c JOIN tree p ON c.parent_id=p.id AND c.kind='flows') SELECT id FROM tree))";
  }
  return Pages.query(s.db,query.columns(),from,query.order(),query.params(),page,pageSize);
 }
 /** Share the complete inbox predicate so category counts cannot broaden task/history access. */
 @GetMapping("/inbox-categories") public Map<String,Object> categories(@RequestParam(defaultValue="tasks") String mode,@RequestParam(defaultValue="") String parentId,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="50") int pageSize,Authentication auth){
  Pages.validate(page,pageSize);var query=query(mode,q,auth.getName());var params=query.params();
  String cte="WITH RECURSIVE eligible AS (SELECT r.workflow_id "+query.from()+"), ancestry AS (SELECT c.id,c.parent_id,count(*) AS item_count FROM eligible e JOIN workflow_design f ON f.id=e.workflow_id JOIN engine_category c ON c.id=f.category_id AND c.kind='flows' GROUP BY c.id,c.parent_id UNION ALL SELECT p.id,p.parent_id,a.item_count FROM ancestry a JOIN engine_category p ON p.id=a.parent_id AND p.kind='flows'), visible AS (SELECT id,sum(item_count) AS flow_count FROM ancestry GROUP BY id) ";
  String where="c.parent_id IS NULL";
  if(!parentId.isBlank()){params.put("parent",category(parentId));where="c.parent_id=:parent";}
  String from=" FROM engine_category c JOIN visible v ON v.id=c.id WHERE "+where;
  long total=s.db.sql(cte+"SELECT count(*)"+from).params(params).query(Long.class).single();
  var rows=s.db.sql(cte+"SELECT c.id,c.parent_id,c.name,v.flow_count,(SELECT count(*) FROM engine_category child JOIN visible cv ON cv.id=child.id WHERE child.parent_id=c.id) AS child_count"+from+" ORDER BY c.sort_order,c.name,c.id LIMIT :limit OFFSET :offset").params(params).param("limit",pageSize).param("offset",Pages.offset(page,pageSize)).query().listOfRows();
  return Pages.result(rows,total,page,pageSize);
 }
 private UUID category(String id){try{return UUID.fromString(id);}catch(IllegalArgumentException e){throw ModelSchema.bad("分类参数无效");}}
 private InboxQuery query(String mode,String q,String user){
  if(q.length()>100)throw ModelSchema.bad("搜索内容过长");var params=new HashMap<String,Object>();params.put("u",user);params.put("q",q.trim());
  String search=" AND (:q='' OR strpos(lower(concat_ws(' ',v.name,r.applicant)),lower(:q))>0)";
  switch(mode){
   case "mine":{s.models.require(user,"workflow:read");var models=s.policy.permissions(user).stream().filter(p->p.startsWith("model:")&&p.endsWith(":read")).map(p->p.substring(6,p.length()-5)).toList();params.put("models",models.isEmpty()?List.of(""):models);params.put("read",s.policy.permissions(user).contains("records:read"));return new InboxQuery(COLUMNS,JOIN+" WHERE r.applicant=:u AND :read AND m.model_id IN (:models)"+search,"r.created_at DESC,r.id DESC",params);}
   case "handled":{s.models.require(user,"workflow:handled");return new InboxQuery(COLUMNS+",d.id AS \"decisionId\",d.task_id AS \"taskId\",d.node_name AS \"nodeName\",d.decision,d.created_at AS handled_at",JOIN+" JOIN workflow_decision d ON d.run_id=r.id WHERE d.actor=:u AND d.decision IN ('APPROVE','RETURN','REJECT')"+search,"d.created_at DESC,d.id DESC",params);}
   case "copies":{s.models.require(user,"workflow:read");return new InboxQuery("c.run_id AS id,c.created_at,c.snapshot->>'name' AS name,c.snapshot->>'applicant' AS applicant,c.snapshot->>'status' AS status", "FROM workflow_copy c JOIN workflow_run r ON r.id=c.run_id AND r.deleted_at IS NULL WHERE c.username=:u AND (:q='' OR strpos(lower(concat_ws(' ',c.snapshot->>'name',c.snapshot->>'applicant')),lower(:q))>0)","c.created_at DESC,c.run_id",params);}
   case "tasks":{s.models.require(user,"workflow:tasks");if(!s.policy.permissions(user).contains("workflow:approve"))return new InboxQuery(COLUMNS,JOIN+" WHERE false","r.id",params);
    // Filter current task ownership AND current static membership before counting/paging.
    var principals=s.delegations.principals(user);params.put("delegators",principals.isEmpty()?List.of(""):principals);
    String delegation="pu.username IN (:delegators) AND EXISTS(SELECT 1 FROM workflow_delegation wd WHERE wd.principal=pu.username AND wd.delegate=:u AND wd.enabled AND wd.starts_at<=now() AND wd.ends_at>now() AND (wd.workflow_ids='[]'::jsonb OR jsonb_exists(wd.workflow_ids,r.workflow_id))) AND (coalesce(n.node->'approverPolicy'->>'self','ALLOW')='ALLOW' OR r.applicant<>:u) AND (coalesce(n.node->'approverPolicy'->>'repeat','ALLOW')<>'EXCLUDE' OR NOT EXISTS(SELECT 1 FROM workflow_decision old WHERE old.run_id=r.id AND old.actor=:u AND old.decision='APPROVE')) AND EXISTS(SELECT 1 FROM app_user actual WHERE actual.username=:u AND actual.security_level BETWEEN coalesce((n.node->'approverPolicy'->>'minLevel')::int,0) AND coalesce((n.node->'approverPolicy'->>'maxLevel')::int,100))";
    delegation+=" AND NOT EXISTS(SELECT 1 FROM workflow_decision old WHERE old.run_id=r.id AND old.node_id=t.task_def_key_ AND old.actor=:u AND old.decision='APPROVE' AND old.created_at>=coalesce((SELECT max(pr.created_at) FROM workflow_participant_resolution pr WHERE pr.run_id=r.id AND pr.node_id=t.task_def_key_),'-infinity'::timestamptz)) AND (coalesce(n.node->'approverPolicy'->>'department','')='' OR EXISTS(SELECT 1 FROM app_user actual WHERE actual.username=:u AND (actual.org_id=n.node->'approverPolicy'->>'department' OR (coalesce((n.node->'approverPolicy'->>'includeDescendants')::boolean,false) AND actual.org_id IN (WITH RECURSIVE tree AS (SELECT id FROM org_unit WHERE id=n.node->'approverPolicy'->>'department' AND enabled UNION ALL SELECT o.id FROM org_unit o JOIN tree ON o.parent_id=tree.id WHERE o.enabled) SELECT id FROM tree)))))";
    String from=JOIN+" JOIN act_ru_task t ON t.proc_inst_id_=r.process_id JOIN LATERAL (SELECT value AS node FROM jsonb_array_elements(v.definition->'nodes') WHERE value->>'id'=t.task_def_key_) n ON true WHERE r.status='PENDING' AND r.paused_at IS NULL AND t.suspension_state_=1 AND EXISTS(SELECT 1 FROM app_user pu WHERE pu.enabled AND (pu.username=:u OR ("+delegation+")) AND (t.assignee_=pu.username OR (t.assignee_ IS NULL AND EXISTS(SELECT 1 FROM act_ru_identitylink l WHERE l.task_id_=t.id_ AND l.user_id_=pu.username AND l.type_='candidate') AND (EXISTS(SELECT 1 FROM workflow_participant_resolution pr WHERE pr.id=(SELECT max(pr2.id) FROM workflow_participant_resolution pr2 WHERE pr2.run_id=r.id AND pr2.node_id=t.task_def_key_) AND coalesce((pr.evidence->>'monitorIntervention')::boolean,false) AND jsonb_exists(pr.participants,pu.username)) OR jsonb_exists(n.node,'approverPolicy') OR n.node->'approver'->>'type' NOT IN ('USER','ROLE','POSITION','DEPARTMENT') OR "+staticMember().replace(":u","pu.username")+"))))"+search;
    return new InboxQuery(COLUMNS+",t.id_ AS \"taskId\",t.name_ AS \"nodeName\"",from,"t.create_time_ DESC,t.id_ DESC",params);}
   default:throw ModelSchema.bad("流程列表类型无效");
  }
 }
 private String staticMember(){return "EXISTS(SELECT 1 FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled AND CASE n.node->'approver'->>'type' WHEN 'USER' THEN u.username=n.node->'approver'->>'id' WHEN 'ROLE' THEN EXISTS(SELECT 1 FROM user_role ur JOIN app_role ar ON ar.code=ur.role_code WHERE ur.username=u.username AND ar.enabled AND ur.role_code=n.node->'approver'->>'id') WHEN 'POSITION' THEN EXISTS(SELECT 1 FROM user_position up JOIN app_position p ON p.id=up.position_id JOIN org_unit po ON po.id=p.org_id WHERE up.username=u.username AND p.enabled AND po.enabled AND p.id=n.node->'approver'->>'id') WHEN 'DEPARTMENT' THEN u.org_id=n.node->'approver'->>'id' OR (coalesce((n.node->'approver'->>'includeDescendants')::boolean,false) AND u.org_id IN (WITH RECURSIVE tree AS (SELECT id FROM org_unit WHERE id=n.node->'approver'->>'id' AND enabled UNION ALL SELECT o.id FROM org_unit o JOIN tree ON o.parent_id=tree.id WHERE o.enabled) SELECT id FROM tree)) ELSE false END)";}
 @GetMapping("/handled/{decision}") @PreAuthorize("hasAuthority('workflow:handled')")
 public Map<String,Object> handled(@PathVariable long decision,Authentication auth){
  return handled.detail(decision,auth.getName());
 }
}
