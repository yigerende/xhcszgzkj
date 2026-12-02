package com.xinhuachao.platform.workflow;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;

@RestController @RequestMapping("/api/flows/runs/{id}")
public class FlowReclaimController {
 private final FlowService s;public FlowReclaimController(FlowService s){this.s=s;}
 public record Request(@Min(1) int version,@Min(1) int recordVersion,@NotNull @Size(max=300) String reason,Boolean notifyRecipients){}
 @PostMapping("/reclaim") @PreAuthorize("hasAuthority('workflow:withdraw')") @Transactional
 public Map<String,Object> reclaim(@PathVariable UUID id,@Valid @RequestBody Request in,Authentication auth){return move(s,id,in,auth.getName(),true);}
 static Map<String,Object> move(FlowService s,UUID id,Request in,String actor,boolean reclaim){
  s.policy.lockUse();s.models.require(actor,"workflow:withdraw","workflow:read");var r=s.run(id,true);s.requireNotPaused(r);var record=s.record((UUID)r.get("record_id"),true);if(integer(r,"version")!=in.version()||integer(record,"version")!=in.recordVersion())throw stale();
  var eligibility=FlowReclaimPolicy.state(s,r,actor);if(!Boolean.TRUE.equals(eligibility.get(reclaim?"canReclaim":"canWithdraw")))throw FlowService.conflict(reclaim?"当前不允许收回：请检查本节点收回设置、下游查看状态或后续办理记录":"当前操作人或所在节点不在允许撤回的范围");
  if((reclaim||Boolean.TRUE.equals(eligibility.get("withdrawOpinionRequired")))&&in.reason().isBlank())throw com.xinhuachao.platform.models.ModelSchema.bad("请填写收回或撤回意见");
  var d=s.models.parse(r.get("definition_json"));var config=FlowReclaimPolicy.settings(d);boolean before=config.isEmpty()||Boolean.TRUE.equals(config.get("executeBefore"));String target=reclaim?(String)eligibility.get("reclaimNode"):"napplication";
  var tasks=s.active(r);var recipients=new HashSet<String>();for(var t:tasks){if(t.getAssignee()!=null)recipients.add(t.getAssignee());s.tasks.getIdentityLinksForTask(t.getId()).stream().map(l->l.getUserId()).filter(Objects::nonNull).forEach(recipients::add);}
  var activities=s.runtime.createExecutionQuery().processInstanceId((String)r.get("process_id")).onlyChildExecutions().list().stream().map(e->e.getActivityId()).filter(Objects::nonNull).distinct().toList();if(activities.isEmpty())throw stale();
  s.runtime.setVariable((String)r.get("process_id"),"returned",target.equals("napplication"));
  if(!target.equals("napplication"))s.runtime.setVariable((String)r.get("process_id"),"reclaim_skip_before",before?"":target);
  else if(before&&d.get("application") instanceof Map<?,?> app)s.businessActions.hooks(map(app),"before",(UUID)r.get("record_id"),actor,"withdraw:"+id+":"+in.version());
  s.runtime.createChangeActivityStateBuilder().processInstanceId((String)r.get("process_id")).moveActivityIdsToSingleActivityId(activities,target.equals("napplication")?"revision":"prepare_"+target).changeState();
  if(s.active(r).isEmpty()||s.active(r).stream().anyMatch(t->!(target.equals("napplication")?"revision":target).equals(t.getTaskDefinitionKey())))throw FlowService.conflict("未能正确恢复目标办理节点，操作已回滚");
  s.status(r,target.equals("napplication")?"RETURNED":"PENDING");String action=reclaim?"RECLAIM":"WITHDRAW";s.operation(id,actor,action,in.reason().trim());
  if(Boolean.TRUE.equals(in.notifyRecipients())&&Boolean.TRUE.equals(eligibility.get("withdrawAllowNotify")))for(String u:recipients)s.messages.send(action,u,reclaim?"流程已被收回":"流程已被撤回","原待办已取消，请查看最新办理状态。",id,action+":"+id+":"+in.version()+":"+u);
  s.event(action.toLowerCase(Locale.ROOT),id.toString(),reclaim?"按节点查看状态收回流程":"按撤回管理范围撤回到申请人",Map.of("targetNode",target,"viewed",eligibility.getOrDefault("reclaimViewed",false),"executeBefore",before,"reasonPresent",!in.reason().isBlank(),"previousTaskIds",tasks.stream().map(t->t.getId()).toList()));return Map.of("id",id,"status",target.equals("napplication")?"RETURNED":"PENDING");
 }
}
