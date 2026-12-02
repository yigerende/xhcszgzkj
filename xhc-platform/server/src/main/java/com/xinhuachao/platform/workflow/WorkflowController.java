package com.xinhuachao.platform.workflow;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.flowable.engine.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.AuditService;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

@RestController
@RequestMapping("/api/workflow")
public class WorkflowController {
    private final JdbcClient db;
    private final RuntimeService runtime;
    private final TaskService tasks;
    private final AuditService audit;
    private final com.xinhuachao.platform.identity.AccessPolicy policy;
    public WorkflowController(JdbcClient db, RuntimeService runtime, TaskService tasks, AuditService audit,com.xinhuachao.platform.identity.AccessPolicy policy) {
        this.db=db;this.runtime=runtime;this.tasks=tasks;this.audit=audit;this.policy=policy;
    }
    public record Start(@NotBlank @Size(max=160) String title,@NotBlank @Size(max=2000) String description) {}
    public record Complete(@NotNull Boolean approved) {}

    @GetMapping("/requests") @PreAuthorize("hasAuthority('workflow:read')") public List<Map<String,Object>> requests(Authentication auth) {
        return db.sql("SELECT id,title,description,applicant,approver,status,created_at,completed_at FROM business_request WHERE deleted_at IS NULL AND applicant=:user ORDER BY created_at DESC LIMIT 100")
            .param("user",auth.getName()).query().listOfRows();
    }
    @GetMapping("/inbox") public Map<String,Object> inbox(@RequestParam(defaultValue="mine") String mode,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="ALL") String status,Authentication auth){
        if(q.length()>100||!Set.of("mine","tasks","handled").contains(mode)||!Set.of("ALL","PENDING","APPROVED","REJECTED").contains(status))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"查询参数无效");
        String grant=mode.equals("tasks")?"workflow:tasks":mode.equals("handled")?"workflow:handled":"workflow:read";
        if(!policy.permissions(auth.getName()).contains(grant))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有列表访问权限");
        String from="FROM business_request r "+(mode.equals("tasks")?"JOIN act_ru_task t ON t.proc_inst_id_=r.process_id WHERE r.deleted_at IS NULL AND r.status='PENDING' AND t.assignee_=:user ":mode.equals("handled")?"WHERE r.deleted_at IS NULL AND r.approver=:user AND r.status IN ('APPROVED','REJECTED') ":"WHERE r.deleted_at IS NULL AND r.applicant=:user ");
        from+=" AND (:status='ALL' OR r.status=:status) AND (:q='' OR strpos(lower(r.title || ' ' || r.description),lower(:q))>0)";
        return com.xinhuachao.platform.common.Pages.query(db,"r.id,r.title,r.description,r.applicant,r.approver,r.status,r.created_at,r.completed_at"+(mode.equals("tasks")?",t.id_ AS \"taskId\"":""),from,"r.created_at DESC,r.id DESC",Map.of("user",auth.getName(),"q",q.trim(),"status",status),page,pageSize);
    }
    @PostMapping("/requests") @PreAuthorize("hasAuthority('workflow:start')") @Transactional
    public Map<String,String> start(@Valid @RequestBody Start input,Authentication auth) {
        policy.lockChanges();
        if(!policy.permissions(auth.getName()).contains("workflow:start")) throw new ResponseStatusException(HttpStatus.FORBIDDEN,"账号权限已变更，请刷新后重试");
        if(!policy.permissions("admin").containsAll(Set.of("workflow:tasks","workflow:approve")))throw new ResponseStatusException(HttpStatus.CONFLICT,"当前基础流程审批人不可用，请联系管理员恢复审批权限");
        var id=UUID.randomUUID().toString();
        db.sql("INSERT INTO business_request(id,title,description,applicant,approver,status) VALUES (:id,:title,:description,:user,'admin','PENDING')")
            .param("id",id).param("title",input.title()).param("description",input.description()).param("user",auth.getName()).update();
        var process=runtime.startProcessInstanceByKey("foundationApproval",id,Map.of("applicant",auth.getName(),"approver","admin"));
        db.sql("UPDATE business_request SET process_id=:process WHERE id=:id").param("process",process.getId()).param("id",id).update();
        audit.record(op("business","流程中心","workflow:start","提交业务申请","request",id),"基础申请",
            List.of(change("status","申请状态",null,"PENDING")),Map.of("processId",process.getId()));
        return Map.of("id",id,"processId",process.getId(),"status","PENDING");
    }
    @GetMapping("/tasks") @PreAuthorize("hasAuthority('workflow:tasks')") public List<Map<String,Object>> tasks(Authentication auth) {
        return tasks.createTaskQuery().processDefinitionKey("foundationApproval").taskAssignee(auth.getName()).orderByTaskCreateTime().desc().listPage(0,100).stream().map(task -> {
            var request=db.sql("SELECT id,title,description,applicant,status,created_at FROM business_request WHERE process_id=:process")
                .param("process",task.getProcessInstanceId()).query().singleRow();
            var result=new LinkedHashMap<String,Object>(request);result.put("taskId",task.getId());return (Map<String,Object>)result;
        }).toList();
    }
    @PostMapping("/tasks/{id}/complete") @PreAuthorize("hasAuthority('workflow:approve')") @Transactional
    public Map<String,String> complete(@PathVariable String id,@Valid @RequestBody Complete input,Authentication auth) {
        policy.lockChanges();
        if(!policy.permissions(auth.getName()).contains("workflow:approve"))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"审批权限已变更");
        var task=tasks.createTaskQuery().processDefinitionKey("foundationApproval").taskId(id).taskAssignee(auth.getName()).singleResult();
        if(task==null) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"待办不存在或不属于当前用户");
        var request=db.sql("SELECT id,status FROM business_request WHERE process_id=:process FOR UPDATE")
            .param("process",task.getProcessInstanceId()).query().singleRow();
        if(!"PENDING".equals(request.get("status"))) throw new ResponseStatusException(HttpStatus.CONFLICT,"该申请已经处理");
        var status=input.approved()?"APPROVED":"REJECTED";
        tasks.complete(id,Map.of("approved",input.approved()));
        db.sql("UPDATE business_request SET status=:status,completed_at=now() WHERE id=:id")
            .param("status",status).param("id",request.get("id")).update();
        audit.record(op("business","流程中心","workflow:"+status.toLowerCase(),input.approved()?"通过申请审批":"拒绝申请审批","request",(String)request.get("id")),"基础申请",
            List.of(change("status","申请状态","PENDING",status)),Map.of("processId",task.getProcessInstanceId(),"taskId",id));
        return Map.of("status",status);
    }
    private Map<String,Object> visibleRequest(String id,String user){
        var row=db.sql("SELECT id,applicant,approver,status FROM business_request WHERE deleted_at IS NULL AND id=:id").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND,"申请不存在或无权查看"));
        var grants=policy.permissions(user);
        boolean owner=user.equals(row.get("applicant"))&&grants.contains("workflow:read");
        boolean handler=user.equals(row.get("approver"))&&(grants.contains("workflow:tasks")||!"PENDING".equals(row.get("status"))&&grants.contains("workflow:handled"));
        if(!owner&&!handler)throw new ResponseStatusException(HttpStatus.NOT_FOUND,"申请不存在或无权查看");
        return row;
    }
    private Map<String,Object> person(String username){
        return Map.of("id",username,"name",db.sql("SELECT display_name FROM app_user WHERE username=:u").param("u",username).query(String.class).optional().orElse(username));
    }
    @GetMapping("/route-preview") public Map<String,Object> routePreview(@RequestParam(required=false) String requestId,Authentication auth){
        String applicant=auth.getName(),approver="admin",state="EXPECTED";
        if(requestId!=null){var row=visibleRequest(requestId,auth.getName());applicant=(String)row.get("applicant");approver=(String)row.get("approver");state="PENDING".equals(row.get("status"))?"ACTIVE":"HANDLED";}
        else if(!policy.permissions(auth.getName()).contains("workflow:start"))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有发起申请权限");
        return Map.of("application",Map.of("name","申请","people",List.of(person(applicant))),"archive",Map.of("name","归档"),"steps",List.of(Map.of("id","foundationApproval","name","管理员审批","kind","APPROVAL","mode","ANY","state",state,"actual",requestId!=null,"people",List.of(person(approver)))));
    }
    @GetMapping("/requests/{id}/history") @PreAuthorize("hasAnyAuthority('workflow:read','workflow:tasks','workflow:handled')") public List<Map<String,Object>> history(@PathVariable String id,Authentication auth) {
        visibleRequest(id,auth.getName());
        return db.sql("SELECT id,actor,actor_name,summary,action,outcome,trust,created_at,CASE action WHEN 'workflow:start' THEN 'PENDING' WHEN 'workflow:approved' THEN 'APPROVED' WHEN 'workflow:rejected' THEN 'REJECTED' END AS status FROM audit_event WHERE resource_id=:id AND object_type='request' AND stage IN ('BUSINESS','LEGACY') ORDER BY id").param("id",id).query().listOfRows();
    }
}
