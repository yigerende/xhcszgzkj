package com.xinhuachao.platform.workflow;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.models.ModelService.*;

/** Document operations reuse the current run's authorization; snapshots never gain live-run access. */
@RestController @RequestMapping("/api/flows/runs/{id}")
@PreAuthorize("hasAnyAuthority('workflow:read','workflow:tasks')")
public class WorkflowDocumentController {
 private final FlowService s;
 public WorkflowDocumentController(FlowService s){this.s=s;}
 @PostMapping("/viewed") @Transactional
 public Map<String,Object> viewed(@PathVariable UUID id,@RequestParam(required=false) String taskId,Authentication auth){
  s.policy.lockUse();s.run(id,true);var detail=s.detail(id,auth.getName(),taskId);
  String key=Boolean.TRUE.equals(detail.get("copied"))?"copy":auth.getName().equals(detail.get("applicant"))&&!Boolean.TRUE.equals(detail.get("canApprove"))?"application":detail.get("taskId") instanceof String task?task:"application";
  int inserted=s.db.sql("INSERT INTO workflow_document_view(run_id,task_id,viewer) VALUES (:id,:task,:u) ON CONFLICT DO NOTHING").param("id",id).param("task",key).param("u",auth.getName()).update();
  if(inserted>0)s.event("document-viewed",id.toString(),"已打开流程单据",Map.of("taskId",key));
  return Map.of("recorded",true);
 }
 @GetMapping("/status") @Transactional(readOnly=true)
 public Map<String,Object> status(@PathVariable UUID id,@RequestParam(required=false) String taskId,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String node,@RequestParam(defaultValue="") String q,Authentication auth){
  Pages.validate(page,pageSize);if(q.length()>100||node.length()>255)throw ModelSchema.bad("筛选条件过长");
  s.policy.lockUse();var detail=s.detail(id,auth.getName(),taskId);if(Boolean.TRUE.equals(detail.get("copied")))throw missing();
  // Every row is an actual submission, active task candidate or delivered copy. Future nodes are not counted.
  String cte="""
   WITH entries AS (
    SELECT 'application'::text AS key,'napplication'::text AS node_id,'提交申请'::text AS node_name,r.applicant AS actor,'SUBMIT'::text AS state,r.created_at AS received_at,r.created_at AS operated_at,'application'::text AS task_id
    FROM workflow_run r WHERE r.id=:id
    UNION ALL
    SELECT 'decision:'||d.id,d.node_id,d.node_name,d.actor,d.decision,ht.start_time_,d.created_at,coalesce(d.engine_task_id,d.task_id)
    FROM workflow_decision d LEFT JOIN act_hi_taskinst ht ON ht.id_=coalesce(d.engine_task_id,d.task_id) WHERE d.run_id=:id AND d.decision<>'SUBMIT'
    UNION ALL
    SELECT 'task:'||t.id_||':'||p.actor,t.task_def_key_,t.name_,p.actor,CASE WHEN t.assignee_ IS NULL THEN 'CANDIDATE' ELSE 'PENDING' END,t.create_time_,NULL::timestamptz,t.id_
    FROM workflow_run r JOIN act_ru_task t ON t.proc_inst_id_=r.process_id
    JOIN LATERAL (SELECT t.assignee_ AS actor WHERE t.assignee_ IS NOT NULL UNION SELECT l.user_id_ FROM act_ru_identitylink l WHERE l.task_id_=t.id_ AND l.type_='candidate' AND l.user_id_ IS NOT NULL AND t.assignee_ IS NULL) p ON true
    WHERE r.id=:id
    UNION ALL
    SELECT 'copy:'||c.username,'copy','抄送',c.username,'COPY',c.created_at,NULL::timestamptz,'copy' FROM workflow_copy c WHERE c.run_id=:id
   ), rows AS (
    SELECT e.*,coalesce(u.display_name,e.actor) AS actor_name,coalesce(o.name,'') AS department,v.first_viewed_at,
     CASE WHEN e.operated_at IS NOT NULL AND e.received_at IS NOT NULL THEN greatest(0,extract(epoch FROM e.operated_at-e.received_at)) ELSE NULL END AS duration_seconds
    FROM entries e LEFT JOIN app_user u ON u.username=e.actor LEFT JOIN org_unit o ON o.id=u.org_id
    LEFT JOIN workflow_document_view v ON v.run_id=:id AND v.task_id=e.task_id AND v.viewer=e.actor
   )
   """;
  var params=new HashMap<String,Object>();params.put("id",id);params.put("node",node);params.put("q",q.trim());
  String where=" FROM rows WHERE (:node='' OR node_id=:node) AND (:q='' OR strpos(lower(concat_ws(' ',actor,actor_name,department)),lower(:q))>0)";
  long count=s.db.sql(cte+"SELECT count(*)"+where).params(params).query(Long.class).single();
  var rows=s.db.sql(cte+"SELECT *"+where+" ORDER BY received_at NULLS LAST,key LIMIT :limit OFFSET :offset").params(params).param("limit",pageSize).param("offset",Pages.offset(page,pageSize)).query().listOfRows();
  var out=Pages.result(rows,count,page,pageSize);
  out.put("summary",s.db.sql(cte+"SELECT count(*) AS total,count(*) FILTER(WHERE operated_at IS NOT NULL) AS submitted,count(*) FILTER(WHERE state IN ('PENDING','CANDIDATE')) AS pending,count(*) FILTER(WHERE first_viewed_at IS NOT NULL) AS viewed,count(*) FILTER(WHERE first_viewed_at IS NULL AND state IN ('PENDING','CANDIDATE','COPY')) AS unrecorded FROM rows").param("id",id).query().singleRow());
  out.put("nodes",s.db.sql(cte+"SELECT node_id,max(node_name) AS node_name FROM rows GROUP BY node_id ORDER BY min(received_at),node_id").param("id",id).query().listOfRows());
  out.put("status",detail.get("status"));out.put("paused",detail.get("paused_at")!=null);return out;
 }
}
