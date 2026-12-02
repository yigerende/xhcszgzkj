package com.xinhuachao.platform.workflow;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.common.Pages;

@RestController @RequestMapping("/api/flows/runs") public class FlowSubflowController {
 final FlowService s;public FlowSubflowController(FlowService s){this.s=s;}
 @GetMapping("/{id}/related") @PreAuthorize("hasAnyAuthority('workflow:read','workflow:tasks')")
 public Map<String,Object> related(@PathVariable UUID id,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){
  Pages.validate(page,pageSize);s.detail(id,auth.getName());
  var candidates=s.db.sql("SELECT child_run_id AS id,'子流程' AS relation FROM workflow_subflow WHERE parent_run_id=:id AND parent_view AND child_run_id IS NOT NULL UNION SELECT parent_run_id AS id,'主流程' AS relation FROM workflow_subflow WHERE child_run_id=:id AND child_view UNION SELECT other.child_run_id AS id,'同级子流程' AS relation FROM workflow_subflow mine JOIN workflow_subflow other ON other.parent_run_id=mine.parent_run_id AND other.id<>mine.id WHERE mine.child_run_id=:id AND mine.sibling_view AND other.sibling_view AND other.child_run_id IS NOT NULL").param("id",id).query().listOfRows();
  // Resolve at most the configured, bounded family; SQL count/paging receives only currently accessible IDs.
  var allowed=new LinkedHashMap<UUID,String>();for(var row:candidates){UUID target=(UUID)row.get("id");try{s.detail(target,auth.getName());allowed.put(target,(String)row.get("relation"));}catch(ResponseStatusException ex){if(ex.getStatusCode().value()!=403&&ex.getStatusCode().value()!=404)throw ex;}}
  if(allowed.isEmpty())return Pages.result(List.of(),0,page,pageSize);
  var result=Pages.query(s.db,"r.id,v.name,r.status,r.applicant,r.created_at","FROM workflow_run r JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision WHERE r.deleted_at IS NULL AND r.id IN (:ids)","r.created_at,r.id",Map.of("ids",allowed.keySet()),page,pageSize);
  for(Object raw:(List<?>)result.get("items")){@SuppressWarnings("unchecked") var row=(Map<String,Object>)raw;row.put("relation",allowed.get(row.get("id")));}return result;
 }
}
