package com.xinhuachao.platform.org;

import java.util.*;
import java.nio.charset.StandardCharsets;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;
import static com.xinhuachao.platform.org.DirectoryService.*;

@RestController
@RequestMapping("/api/admin/users")
public class PeopleController {
    private final JdbcClient db;private final AccessPolicy policy;private final AuditService audit;private final DirectoryService directory;private final PasswordEncoder encoder;
    public PeopleController(JdbcClient db,AccessPolicy policy,AuditService audit,DirectoryService directory,PasswordEncoder encoder) {this.db=db;this.policy=policy;this.audit=audit;this.directory=directory;this.encoder=encoder;}
    public record Create(@NotBlank @Pattern(regexp="[a-zA-Z][a-zA-Z0-9_.-]{2,63}") String username,
        @NotBlank @Size(max=100) String displayName,@NotBlank @Size(max=64) String orgId,
        @NotNull @Min(0) @Max(100) Integer securityLevel,@NotBlank @Size(max=72) String password,
        @NotNull @Size(max=30) List<@NotBlank @Size(max=32) String> roles,
        @NotNull @Size(max=30) List<@NotBlank @Size(max=64) String> positions) {}
    public record Edit(@NotBlank @Size(max=100) String displayName,@NotBlank @Size(max=64) String orgId,
        @NotNull @Min(0) @Max(100) Integer securityLevel,@NotNull @Min(1) Integer version,
        @NotNull @Size(max=30) List<@NotBlank @Size(max=32) String> roles,
        @NotNull @Size(max=30) List<@NotBlank @Size(max=64) String> positions) {}
    public record State(@NotNull Boolean enabled,@NotNull @Min(1) Integer version) {}
    public record Reset(@NotBlank @Size(max=72) String password,@NotNull @Min(1) Integer version) {}
    @DeleteMapping("/{username}") @PreAuthorize("hasAuthority('users:delete')") @Transactional
    public Map<String,Integer> remove(@PathVariable String username,@RequestParam int version,Authentication actor){
        policy.lockChanges();if(!policy.permissions(actor.getName()).contains("users:delete"))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);
        var before=directory.user(username);version(before,"access_version",version);
        if(username.equals(actor.getName()))throw conflict("不能删除当前登录账号");
        if(Boolean.TRUE.equals(directory.userImpact(username).get("blocked")))throw conflict("员工仍有待办或审批中的申请，请先完成交接");
        db.sql("UPDATE app_user SET enabled=false,deleted_at=now(),access_version=access_version+1 WHERE username=:u").param("u",username).update();policy.protectRecovery();
        audit.record(op("config","组织人员","user:delete","员工账号移入回收站","user",username),(String)before.get("display_name"),List.of(change("deleted","移入回收站",false,true)),Map.of("version",version+1,"historyPreserved",true));return Map.of("version",version+1);
    }
    @PostMapping("/{username}/restore") @PreAuthorize("hasAuthority('users:delete')") @Transactional
    public Map<String,Integer> restore(@PathVariable String username,@Valid @RequestBody State input,Authentication actor){
        policy.lockChanges();if(!policy.permissions(actor.getName()).contains("users:delete"))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);
        if(Boolean.TRUE.equals(input.enabled()))throw invalid("恢复账号后仍保持停用，请单独复核授权后启用");
        var rows=db.sql("SELECT display_name,access_version FROM app_user WHERE username=:u AND deleted_at IS NOT NULL FOR UPDATE").param("u",username).query().listOfRows();if(rows.isEmpty())throw missing();var before=rows.getFirst();version(before,"access_version",input.version());
        db.sql("UPDATE app_user SET deleted_at=NULL,enabled=false,access_version=access_version+1 WHERE username=:u").param("u",username).update();
        audit.record(op("config","组织人员","user:restore","恢复已删除员工账号","user",username),(String)before.get("display_name"),List.of(change("deleted","移入回收站",true,false)),Map.of("version",input.version()+1,"enabled",false));return Map.of("version",input.version()+1);
    }
    private void password(String value) {if(value.getBytes(StandardCharsets.UTF_8).length>72)throw invalid("密码最多支持 72 个 UTF-8 字节");}
    @PostMapping @PreAuthorize("hasAuthority('users:write') and hasAuthority('permissions:write')") @Transactional
    public Map<String,Object> create(@Valid @RequestBody Create input) {
        policy.lockChanges();directory.memberships(input.orgId(),input.roles(),input.positions());password(input.password());
        if(db.sql("SELECT count(*) FROM app_user WHERE lower(username)=lower(:u)").param("u",input.username()).query(Long.class).single()>0)throw conflict("账号已存在，请使用其他账号");
        db.sql("INSERT INTO app_user(username,display_name,password_hash,org_id,security_level) VALUES (:u,:name,:hash,:org,:level)")
            .param("u",input.username()).param("name",input.displayName().trim()).param("hash",encoder.encode(input.password())).param("org",input.orgId()).param("level",input.securityLevel()).update();
        directory.replaceMemberships(input.username(),input.roles(),input.positions());policy.protectRecovery();
        audit.record(op("config","组织人员","user:create","新增员工账号","user",input.username()),input.displayName().trim(),List.of(
            change("displayName","员工姓名",null,input.displayName().trim()),change("orgId","所属组织",null,input.orgId()),
            change("securityLevel","安全等级",null,input.securityLevel()),change("roles","所属角色",null,new TreeSet<>(input.roles())),
            change("positions","任职岗位",null,new TreeSet<>(input.positions())),change("enabled","账号启用",null,true)),Map.of("version",1));
        return Map.of("username",input.username(),"version",1);
    }
    @PutMapping("/{username}") @PreAuthorize("hasAuthority('users:write') and hasAuthority('permissions:write')") @Transactional
    public Map<String,Integer> edit(@PathVariable String username,@Valid @RequestBody Edit input) {
        policy.lockChanges();var before=directory.user(username);version(before,"access_version",input.version());
        directory.memberships(input.orgId(),input.roles(),input.positions());
        var roles=directory.roles(username);var positions=directory.positions(username);
        db.sql("UPDATE app_user SET display_name=:name,org_id=:org,security_level=:level,access_version=access_version+1 WHERE username=:u")
            .param("u",username).param("name",input.displayName().trim()).param("org",input.orgId()).param("level",input.securityLevel()).update();
        directory.replaceMemberships(username,input.roles(),input.positions());policy.protectRecovery();
        audit.record(op("config","组织人员","user:update","修改员工资料与授权归属","user",username),input.displayName().trim(),List.of(
            change("displayName","员工姓名",before.get("display_name"),input.displayName().trim()),change("orgId","所属组织",before.get("org_id"),input.orgId()),
            change("securityLevel","安全等级",before.get("security_level"),input.securityLevel()),change("roles","所属角色",roles,new TreeSet<>(input.roles())),
            change("positions","任职岗位",positions,new TreeSet<>(input.positions()))),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
    public record WorkContact(@Min(1) int version,@NotNull @Size(max=60) String phone,@NotNull @Size(max=160) @Email String email,@NotNull @Size(max=200) String location,@Size(max=60) String mobile,@Size(max=64) String employeeNo,@Size(max=100) String jobTitle,@Size(max=40) String jobGrade) {}
    @GetMapping("/{username}/work-contact") @PreAuthorize("hasAuthority('org:read')")
    public Map<String,Object> workContact(@PathVariable String username){return db.sql("SELECT work_contact->>'phone' AS phone,work_contact->>'email' AS email,work_contact->>'location' AS location,work_contact->>'mobile' AS mobile,work_contact->>'employeeNo' AS \"employeeNo\",work_contact->>'jobTitle' AS \"jobTitle\",work_contact->>'jobGrade' AS \"jobGrade\",work_contact_version AS version FROM app_user WHERE username=:u").param("u",username).query().listOfRows().stream().findFirst().orElseThrow(()->missing());}
    @PutMapping("/{username}/work-contact") @PreAuthorize("hasAuthority('users:write')") @Transactional
    public Map<String,Object> saveWorkContact(@PathVariable String username,@Valid @RequestBody WorkContact input){
        policy.lockChanges();directory.user(username);var before=workContact(username);version(before,"version",input.version());
        db.sql("UPDATE app_user SET work_contact=coalesce(work_contact,'{}'::jsonb)||jsonb_build_object('phone',CAST(:phone AS text),'email',CAST(:email AS text),'location',CAST(:location AS text),'mobile',coalesce(CAST(:mobile AS text),work_contact->>'mobile',''),'employeeNo',coalesce(CAST(:employeeNo AS text),work_contact->>'employeeNo',''),'jobTitle',coalesce(CAST(:jobTitle AS text),work_contact->>'jobTitle',''),'jobGrade',coalesce(CAST(:jobGrade AS text),work_contact->>'jobGrade','')),work_contact_version=work_contact_version+1 WHERE username=:u").param("u",username).param("phone",input.phone().trim()).param("email",input.email().trim()).param("location",input.location().trim()).param("mobile",input.mobile()==null?null:input.mobile().trim()).param("employeeNo",input.employeeNo()==null?null:input.employeeNo().trim()).param("jobTitle",input.jobTitle()==null?null:input.jobTitle().trim()).param("jobGrade",input.jobGrade()==null?null:input.jobGrade().trim()).update();
        audit.record(op("config","组织人员","user:work-contact","维护公开工作联系方式","user",username),"工作联系方式",List.of(),Map.of("version",input.version()+1,"fields",List.of("phone","mobile","email","location","employeeNo","jobTitle","jobGrade"),"valuesOmitted",true));return workContact(username);
    }
    @GetMapping("/{username}/impact") @PreAuthorize("hasAuthority('org:read')")
    public Map<String,Object> impact(@PathVariable String username) {return directory.userImpact(username);}
    @PutMapping("/{username}/state") @PreAuthorize("hasAuthority('users:write')") @Transactional
    public Map<String,Integer> state(@PathVariable String username,@Valid @RequestBody State input,Authentication auth) {
        policy.lockChanges();var before=directory.user(username);version(before,"access_version",input.version());
        if(!input.enabled()) {
            if(username.equals(auth.getName()))throw conflict("不能停用当前登录账号，请由其他管理员操作");
            if(Boolean.TRUE.equals(directory.userImpact(username).get("blocked")))throw conflict("员工仍有未办任务或审批中的申请，请完成处理或交接后再停用");
        } else directory.activeOrg((String)before.get("org_id"));
        db.sql("UPDATE app_user SET enabled=:enabled,access_version=access_version+1 WHERE username=:u").param("u",username).param("enabled",input.enabled()).update();
        policy.protectRecovery();
        audit.record(op("config","组织人员","user:state",input.enabled()?"启用员工账号":"停用员工账号","user",username),(String)before.get("display_name"),List.of(change("enabled","账号启用",before.get("enabled"),input.enabled())),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
    @PutMapping("/{username}/password") @PreAuthorize("hasAuthority('users:write')") @Transactional
    public Map<String,Integer> reset(@PathVariable String username,@Valid @RequestBody Reset input) {
        policy.lockChanges();var before=directory.user(username);version(before,"access_version",input.version());password(input.password());
        db.sql("UPDATE app_user SET password_hash=:hash,access_version=access_version+1 WHERE username=:u").param("u",username).param("hash",encoder.encode(input.password())).update();
        audit.record(op("config","组织人员","user:password","重置员工登录密码","user",username),(String)before.get("display_name"),List.of(),Map.of("credentialChanged",true,"version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
}
