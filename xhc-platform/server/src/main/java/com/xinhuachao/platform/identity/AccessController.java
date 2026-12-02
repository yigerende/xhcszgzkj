package com.xinhuachao.platform.identity;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

@RestController
public class AccessController {
    private final JdbcClient db;
    private final AccessPolicy policy;
    private final AuditService audit;
    private final com.xinhuachao.platform.org.DirectoryService directory;
    public AccessController(JdbcClient db,AccessPolicy policy,AuditService audit,com.xinhuachao.platform.org.DirectoryService directory) {this.db=db;this.policy=policy;this.audit=audit;this.directory=directory;}
    @GetMapping("/api/access/check/{id}")
    public Map<String,Boolean> checkAccess(@PathVariable String id,Authentication auth) {
        if(!id.matches("[a-z][a-z0-9_]*:[a-z0-9_:]+") || auth.getAuthorities().stream().noneMatch(a->a.getAuthority().equals(id))) {
            AuditContext.reason("RESOURCE_ACCESS_DENIED");
            throw new ResponseStatusException(HttpStatus.FORBIDDEN,"当前账号没有此资源权限或安全等级不满足要求");
        }
        return Map.of("allowed",true);
    }
    @GetMapping("/api/navigation/access/{id}")
    public Map<String,Boolean> access(@PathVariable String id,Authentication auth) {
        if(!id.startsWith("menu:") || policy.menus(policy.permissions(auth.getName())).stream().noneMatch(m->m.id().equals(id))) {
            AuditContext.reason("MENU_ACCESS_DENIED");
            throw new ResponseStatusException(HttpStatus.FORBIDDEN,"当前账号没有此菜单权限或安全等级不满足要求");
        }
        return Map.of("allowed",true);
    }
    @GetMapping("/api/admin/access/resources") @PreAuthorize("hasAuthority('permissions:read')")
    public List<AccessPolicy.Resource> resources() {return policy.resources();}
    private List<Map<String,Object>> rules(String id) {
        return db.sql("SELECT subject_type AS \"subjectType\",subject_id AS \"subjectId\",include_descendants AS \"includeDescendants\",min_level AS \"minLevel\",max_level AS \"maxLevel\" FROM access_rule WHERE resource_id=:id ORDER BY id")
            .param("id",id).query().listOfRows();
    }
    @GetMapping("/api/admin/access/resources/{id}") @PreAuthorize("hasAuthority('permissions:read')")
    public Map<String,Object> resource(@PathVariable String id) {
        var resource=policy.resources().stream().filter(r->r.id().equals(id)).findFirst().orElseThrow(()->missing());
        return Map.of("resource",resource,"rules",rules(id));
    }
    @GetMapping("/api/admin/access/options") @PreAuthorize("hasAuthority('permissions:read')")
    public Map<String,Object> options() {
        var users=db.sql("""
          SELECT u.username,u.display_name AS "displayName",u.org_id AS "orgId",o.name AS department,u.enabled,
            u.security_level AS "securityLevel",u.access_version AS version
          FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.deleted_at IS NULL ORDER BY u.username
          """).query().listOfRows();
        var memberships=db.sql("SELECT username,role_code FROM user_role ORDER BY role_code").query().listOfRows();
        var positions=db.sql("SELECT username,position_id FROM user_position ORDER BY is_primary DESC,position_id").query().listOfRows();
        var enriched=users.stream().map(row->{var u=new LinkedHashMap<>(row);
            u.put("roles",memberships.stream().filter(r->r.get("username").equals(u.get("username"))).map(r->r.get("role_code")).toList());
            u.put("positions",positions.stream().filter(r->r.get("username").equals(u.get("username"))).map(r->r.get("position_id")).toList());return u;}).toList();
        return Map.of("users",enriched,
            "units",db.sql("SELECT id,name,kind,parent_id AS \"parentId\",enabled,version FROM org_unit WHERE deleted_at IS NULL ORDER BY sort_order,created_at,id").query().listOfRows(),
            "roles",db.sql("SELECT code AS id,name,enabled,version FROM app_role ORDER BY code").query().listOfRows(),
            "positions",db.sql("SELECT p.id,p.name,p.org_id AS \"orgId\",o.name AS department,p.enabled,p.version FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.deleted_at IS NULL AND o.deleted_at IS NULL ORDER BY p.name,p.id").query().listOfRows());
    }
    public record Rule(@NotNull @Pattern(regexp="DEPARTMENT|BRANCH|ALL|USER|ROLE|POSITION") String subjectType,
        @NotBlank @Size(max=64) String subjectId,boolean includeDescendants,
        @NotNull @Min(0) @Max(100) Integer minLevel,@NotNull @Min(0) @Max(100) Integer maxLevel) {}
    public record Edit(@NotBlank @Size(max=100) String name,@NotNull Boolean enabled,
        @NotNull @Min(0) @Max(100) Integer minLevel,@NotNull @Min(1) Integer version,
        @NotNull @Size(max=100) List<@Valid Rule> rules) {}
    @PutMapping("/api/admin/access/resources/{id}") @PreAuthorize("hasAuthority('permissions:write')") @Transactional
    public Map<String,Integer> save(@PathVariable String id,@Valid @RequestBody Edit input) {
        policy.lockChanges();
        var old=db.sql("SELECT * FROM access_resource WHERE id=:id AND deleted_at IS NULL FOR UPDATE").param("id",id).query().listOfRows();
        if(old.isEmpty()) throw missing();
        var before=old.getFirst();
        if(((Number)before.get("version")).intValue()!=input.version()) throw stale();
        var keys=new HashSet<String>();
        for(var rule:input.rules()) {
            if(rule.minLevel()>rule.maxLevel() || (rule.includeDescendants() && !Set.of("DEPARTMENT","BRANCH").contains(rule.subjectType()))) throw invalid("请检查等级区间和下级范围");
            validateSubject(rule);
            if(!keys.add(rule.subjectType()+":"+rule.subjectId()+":"+rule.includeDescendants()+":"+rule.minLevel()+":"+rule.maxLevel())) throw invalid("存在重复授权规则");
        }
        var previousRules=rules(id);
        db.sql("UPDATE access_resource SET name=:name,enabled=:enabled,min_level=:level,version=version+1 WHERE id=:id")
            .param("id",id).param("name",input.name().trim()).param("enabled",input.enabled()).param("level",input.minLevel()).update();
        db.sql("DELETE FROM access_rule WHERE resource_id=:id").param("id",id).update();
        for(var rule:input.rules()) db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id,include_descendants,min_level,max_level) VALUES (:id,:type,:subject,:children,:min,:max)")
            .param("id",id).param("type",rule.subjectType()).param("subject",rule.subjectId()).param("children",rule.includeDescendants()).param("min",rule.minLevel()).param("max",rule.maxLevel()).update();
        policy.protectRecovery();
        audit.record(op("config","角色权限","permissions:save","保存资源授权规则","permission",id),input.name().trim(),List.of(
            change("name","资源名称",before.get("name"),input.name().trim()),change("enabled","资源启用",before.get("enabled"),input.enabled()),
            change("minLevel","资源最低安全等级",before.get("min_level"),input.minLevel()),change("rules","授权对象及等级区间",previousRules,rules(id))),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
    private void validateSubject(Rule r) {
        boolean exists=switch(r.subjectType()) {
            case "ALL"->r.subjectId().equals("*");
            case "USER"->exists("SELECT count(*) FROM app_user WHERE username=:id",r.subjectId());
            case "ROLE"->exists("SELECT count(*) FROM app_role WHERE code=:id",r.subjectId());
            case "POSITION"->exists("SELECT count(*) FROM app_position WHERE id=:id",r.subjectId());
            case "DEPARTMENT"->exists("SELECT count(*) FROM org_unit WHERE id=:id AND kind='DEPARTMENT'",r.subjectId());
            case "BRANCH"->exists("SELECT count(*) FROM org_unit WHERE id=:id AND kind IN ('BRANCH','COMPANY')",r.subjectId());
            default->false;
        };
        if(!exists) throw invalid("授权对象不存在或类型不匹配");
    }
    private boolean exists(String sql,String id) {return db.sql(sql).param("id",id).query(Long.class).single()>0;}
    public record Profile(@NotBlank @Size(max=64) String orgId,@NotNull @Min(0) @Max(100) Integer securityLevel,
        @NotNull @Min(1) Integer version,@NotNull @Size(max=30) List<@NotBlank @Size(max=32) String> roles,
        @NotNull @Size(max=30) List<@NotBlank @Size(max=64) String> positions) {}
    @PutMapping("/api/admin/access/users/{username}") @PreAuthorize("hasAuthority('permissions:write')") @Transactional
    public Map<String,Integer> profile(@PathVariable String username,@Valid @RequestBody Profile input) {
        policy.lockChanges();
        var rows=db.sql("SELECT org_id,security_level,access_version FROM app_user WHERE username=:u AND deleted_at IS NULL FOR UPDATE").param("u",username).query().listOfRows();
        if(rows.isEmpty()) throw missing();var before=rows.getFirst();
        if(((Number)before.get("access_version")).intValue()!=input.version()) throw stale();
        directory.memberships(input.orgId(),input.roles(),input.positions());
        var previousRoles=db.sql("SELECT role_code FROM user_role WHERE username=:u ORDER BY role_code").param("u",username).query(String.class).list();
        var previousPositions=db.sql("SELECT position_id FROM user_position WHERE username=:u ORDER BY is_primary DESC,position_id").param("u",username).query(String.class).list();
        db.sql("UPDATE app_user SET org_id=:org,security_level=:level,access_version=access_version+1 WHERE username=:u")
            .param("u",username).param("org",input.orgId()).param("level",input.securityLevel()).update();
        db.sql("DELETE FROM user_role WHERE username=:u").param("u",username).update();
        for(var id:new TreeSet<>(input.roles())) db.sql("INSERT INTO user_role(username,role_code) VALUES (:u,:id)").param("u",username).param("id",id).update();
        db.sql("DELETE FROM user_position WHERE username=:u").param("u",username).update();
        for(var id:new LinkedHashSet<>(input.positions())) db.sql("INSERT INTO user_position(username,position_id,is_primary) VALUES (:u,:id,:main)").param("u",username).param("id",id).param("main",id.equals(input.positions().getFirst())).update();
        policy.protectRecovery();
        audit.record(op("config","角色权限","user:access","调整人员安全等级及授权归属","user",username),username,List.of(
            change("orgId","所属组织",before.get("org_id"),input.orgId()),change("securityLevel","人员安全等级",before.get("security_level"),input.securityLevel()),
            change("roles","所属角色",previousRoles,new TreeSet<>(input.roles())),change("positions","所属岗位",previousPositions,new LinkedHashSet<>(input.positions()))),Map.of("version",input.version()+1));
        return Map.of("version",input.version()+1);
    }
    @GetMapping("/api/admin/access/preview/{username}") @PreAuthorize("hasAuthority('permissions:read')")
    public Map<String,Object> preview(@PathVariable String username) {
        if(!exists("SELECT count(*) FROM app_user WHERE username=:id",username)) throw missing();
        var permissions=policy.permissions(username);
        var person=db.sql("SELECT enabled,security_level FROM app_user WHERE username=:u").param("u",username).query().singleRow();
        var resources=policy.resources();var names=new HashMap<String,String>();resources.forEach(r->names.put(r.id(),r.name()));
        var diagnostics=resources.stream().map(r->{boolean allowed=permissions.contains(r.id());String reason=allowed?"当前授权链通过":!Boolean.TRUE.equals(person.get("enabled"))?"员工账号已停用":!r.enabled()?"资源已停用":((Number)person.get("security_level")).intValue()<r.minLevel()?"安全等级低于资源要求":r.parentId()!=null&&!permissions.contains(r.parentId())?"上级未授权："+names.getOrDefault(r.parentId(),r.parentId()):"未命中该项的人员、部门、角色或岗位授权范围";return Map.of("id",r.id(),"name",r.name(),"kind",r.kind(),"allowed",allowed,"reason",reason);}).toList();
        return Map.of("username",username,"permissions",new TreeSet<>(permissions),"menus",policy.menus(permissions),"diagnostics",diagnostics);
    }
    public record Position(@NotBlank @Size(max=100) String name,@NotBlank @Size(max=64) String orgId) {}
    @GetMapping("/api/admin/positions") @PreAuthorize("hasAuthority('org:read')")
    public List<Map<String,Object>> positions() {return db.sql("SELECT p.id,p.name,p.org_id AS \"orgId\",o.name AS department,p.enabled,p.version,(SELECT count(*) FROM user_position up JOIN app_user u ON u.username=up.username WHERE up.position_id=p.id AND u.deleted_at IS NULL) AS members FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.deleted_at IS NULL AND o.deleted_at IS NULL ORDER BY p.name,p.id").query().listOfRows();}
    @PostMapping("/api/admin/positions") @PreAuthorize("hasAuthority('org:write')") @Transactional
    public Map<String,String> position(@Valid @RequestBody Position input) {
        policy.lockChanges();directory.activeOrg(input.orgId());
        var id=UUID.randomUUID().toString();
        db.sql("INSERT INTO app_position(id,name,org_id) VALUES (:id,:name,:org)").param("id",id).param("name",input.name().trim()).param("org",input.orgId()).update();
        audit.record(op("config","组织人员","position:create","新增组织岗位","position",id),input.name().trim(),List.of(change("name","岗位名称",null,input.name().trim()),change("orgId","所属组织",null,input.orgId())),Map.of());
        return Map.of("id",id);
    }
    private static ResponseStatusException missing() {return new ResponseStatusException(HttpStatus.NOT_FOUND,"配置对象不存在");}
    private static ResponseStatusException stale() {return new ResponseStatusException(HttpStatus.CONFLICT,"配置已被其他管理员更新，请重新加载后再保存");}
    private static ResponseStatusException invalid(String reason) {return new ResponseStatusException(HttpStatus.BAD_REQUEST,reason);}
}
