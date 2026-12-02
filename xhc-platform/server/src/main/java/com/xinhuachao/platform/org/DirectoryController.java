package com.xinhuachao.platform.org;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.AuditService;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;
import static com.xinhuachao.platform.org.DirectoryService.*;

@RestController
@RequestMapping("/api/admin")
public class DirectoryController {
    private final JdbcClient db;private final AccessPolicy policy;private final AuditService audit;private final DirectoryService directory;
    public DirectoryController(JdbcClient db,AccessPolicy policy,AuditService audit,DirectoryService directory) {this.db=db;this.policy=policy;this.audit=audit;this.directory=directory;}
    public record OrgEdit(@NotBlank @Size(max=100) String name,@Size(max=64) String parentId,@NotNull Boolean enabled,@NotNull @Min(1) Integer version) {}
    public record PositionEdit(@NotBlank @Size(max=100) String name,@NotBlank @Size(max=64) String orgId,@NotNull Boolean enabled,@NotNull @Min(1) Integer version) {}
    public record RoleCreate(@NotBlank @Pattern(regexp="[A-Z][A-Z0-9_]{1,31}") String code,@NotBlank @Size(max=80) String name,@NotNull @Size(max=300) String description) {}
    public record RoleEdit(@NotBlank @Size(max=80) String name,@NotNull @Size(max=300) String description,@NotNull Boolean enabled,@NotNull @Min(1) Integer version) {}
    private Map<String,Object> row(String query,String id) {var rows=db.sql(query).param("id",id).query().listOfRows();if(rows.isEmpty())throw missing();return rows.getFirst();}
    @GetMapping("/directory/options") @PreAuthorize("hasAuthority('org:read')")
    public Map<String,Object> options() {return Map.of("roles",db.sql("SELECT code AS id,name,enabled FROM app_role ORDER BY code").query().listOfRows());}
    @PutMapping("/org/{id}") @PreAuthorize("hasAuthority('org:write')") @Transactional
    public Map<String,Integer> org(@PathVariable String id,@Valid @RequestBody OrgEdit input) {
        policy.lockChanges();var before=row("SELECT * FROM org_unit WHERE id=:id AND deleted_at IS NULL FOR UPDATE",id);version(before,"version",input.version());
        if(before.get("parent_id")==null) {
            if(input.parentId()!=null || !input.enabled())throw conflict("根公司不能移动或停用");
        } else {
            if(input.parentId()==null)throw invalid("请选择上级组织");
            directory.activeOrg(input.parentId());
            if(db.sql("WITH RECURSIVE tree AS (SELECT id FROM org_unit WHERE id=:id UNION ALL SELECT o.id FROM org_unit o JOIN tree t ON o.parent_id=t.id) SELECT count(*) FROM tree WHERE id=:parent")
                .param("id",id).param("parent",input.parentId()).query(Long.class).single()>0)throw conflict("上级组织不能是自己或自己的下级");
            if(before.get("kind").equals("BRANCH")&&!directory.exists("SELECT count(*) FROM org_unit WHERE id=:id AND kind IN ('COMPANY','BRANCH')",input.parentId()))throw invalid("分部必须位于公司或分部下");
        }
        if(db.sql("SELECT count(*) FROM org_unit WHERE id<>:id AND parent_id IS NOT DISTINCT FROM :parent AND name=:name").param("id",id).param("parent",input.parentId()).param("name",input.name().trim()).query(Long.class).single()>0)throw conflict("同一上级下已存在同名组织");
        if(!input.enabled()) {
            var impact=orgImpact(id);
            if(Boolean.TRUE.equals(impact.get("blocked")))throw conflict("组织仍有启用的下级、人员或岗位，请先完成调整再停用");
        }
        db.sql("UPDATE org_unit SET name=:name,parent_id=:parent,enabled=:enabled,version=version+1 WHERE id=:id")
            .param("id",id).param("name",input.name().trim()).param("parent",input.parentId()).param("enabled",input.enabled()).update();
        policy.protectRecovery();
        audit.record(op("config","组织人员","org:update","调整组织资料、层级与状态","org",id),input.name().trim(),List.of(change("name","组织名称",before.get("name"),input.name().trim()),change("parentId","上级组织",before.get("parent_id"),input.parentId()),change("enabled","组织启用",before.get("enabled"),input.enabled())),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
    @GetMapping("/org/{id}/impact") @PreAuthorize("hasAuthority('org:read')")
    public Map<String,Object> orgImpact(@PathVariable String id) {
        if(!directory.exists("SELECT count(*) FROM org_unit WHERE id=:id",id))throw missing();
        long children=db.sql("SELECT count(*) FROM org_unit WHERE parent_id=:id AND enabled").param("id",id).query(Long.class).single();
        long users=db.sql("SELECT count(*) FROM app_user WHERE org_id=:id AND enabled").param("id",id).query(Long.class).single();
        long positions=db.sql("SELECT count(*) FROM app_position WHERE org_id=:id AND enabled").param("id",id).query(Long.class).single();
        return Map.of("activeChildren",children,"activeUsers",users,"activePositions",positions,"blocked",children+users+positions>0);
    }
    @PutMapping("/positions/{id}") @PreAuthorize("hasAuthority('org:write')") @Transactional
    public Map<String,Integer> position(@PathVariable String id,@Valid @RequestBody PositionEdit input) {
        policy.lockChanges();var before=row("SELECT * FROM app_position WHERE id=:id AND deleted_at IS NULL FOR UPDATE",id);version(before,"version",input.version());
        if(input.enabled()||!input.orgId().equals(before.get("org_id")))directory.activeOrg(input.orgId());
        db.sql("UPDATE app_position SET name=:name,org_id=:org,enabled=:enabled,version=version+1 WHERE id=:id").param("id",id).param("name",input.name().trim()).param("org",input.orgId()).param("enabled",input.enabled()).update();
        policy.protectRecovery();
        audit.record(op("config","组织人员","position:update","修改岗位资料与状态","position",id),input.name().trim(),List.of(change("name","岗位名称",before.get("name"),input.name().trim()),change("orgId","所属组织",before.get("org_id"),input.orgId()),change("enabled","岗位启用",before.get("enabled"),input.enabled())),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
    @PostMapping("/roles") @PreAuthorize("hasAuthority('roles:write')") @Transactional
    public Map<String,Object> createRole(@Valid @RequestBody RoleCreate input) {
        policy.lockChanges();
        db.sql("INSERT INTO app_role(code,name,description) VALUES (:id,:name,:description)").param("id",input.code()).param("name",input.name().trim()).param("description",input.description().trim()).update();
        audit.record(op("config","角色权限","role:create","新增业务角色","role",input.code()),input.name().trim(),List.of(change("name","角色名称",null,input.name().trim()),change("description","角色说明",null,input.description().trim()),change("enabled","角色启用",null,true)),Map.of("version",1));
        return Map.of("code",input.code(),"version",1);
    }
    @PutMapping("/roles/{code}") @PreAuthorize("hasAuthority('roles:write')") @Transactional
    public Map<String,Integer> role(@PathVariable String code,@Valid @RequestBody RoleEdit input) {
        policy.lockChanges();var before=row("SELECT * FROM app_role WHERE code=:id FOR UPDATE",code);version(before,"version",input.version());
        db.sql("UPDATE app_role SET name=:name,description=:description,enabled=:enabled,version=version+1 WHERE code=:id").param("id",code).param("name",input.name().trim()).param("description",input.description().trim()).param("enabled",input.enabled()).update();
        policy.protectRecovery();
        audit.record(op("config","角色权限","role:update","修改角色资料与状态","role",code),input.name().trim(),List.of(change("name","角色名称",before.get("name"),input.name().trim()),change("description","角色说明",before.get("description"),input.description().trim()),change("enabled","角色启用",before.get("enabled"),input.enabled())),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
}
