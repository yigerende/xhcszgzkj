package com.xinhuachao.platform.platform;

import java.util.*;
import org.flowable.engine.RepositoryService;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;

@RestController
@RequestMapping("/api/admin")
public class PlatformController {
    private final JdbcClient db;
    private final RepositoryService repository;
    public PlatformController(JdbcClient db,RepositoryService repository) {this.db=db;this.repository=repository;}
    @GetMapping("/overview") @PreAuthorize("hasAuthority('platform:read')") public Map<String,Object> overview() {
        var out=new LinkedHashMap<String,Object>();out.put("application","芯华超企业协同平台");out.put("version","0.1.0");out.put("agentConnected",false);
        out.put("users",count("SELECT count(*) FROM app_user WHERE deleted_at IS NULL AND enabled"));out.put("orgUnits",count("SELECT count(*) FROM org_unit WHERE deleted_at IS NULL AND enabled"));
        out.put("portals",count("SELECT count(*) FROM portal_template WHERE deleted_at IS NULL"));out.put("publishedPortals",count("SELECT count(*) FROM portal_template WHERE deleted_at IS NULL AND enabled AND published_version IS NOT NULL"));
        out.put("workflows",count("SELECT count(*) FROM workflow_design WHERE deleted_at IS NULL AND published_version>0"));out.put("draftWorkflows",count("SELECT count(*) FROM workflow_design WHERE deleted_at IS NULL AND published_version=0"));
        out.put("models",count("SELECT count(*) FROM business_model WHERE deleted_at IS NULL"));out.put("publishedModels",count("SELECT count(*) FROM business_model WHERE deleted_at IS NULL AND published_version>0"));
        out.put("pendingWorkflows",count("SELECT count(*) FROM workflow_run WHERE deleted_at IS NULL AND status IN ('PENDING','RETURNED')"));out.put("pausedWorkflows",count("SELECT count(*) FROM workflow_run WHERE deleted_at IS NULL AND paused_at IS NOT NULL AND status IN ('PENDING','RETURNED')"));
        out.put("processDefinitions",repository.createProcessDefinitionQuery().latestVersion().count());return out;
    }
    private long count(String sql){return db.sql(sql).query(Long.class).single();}
    @GetMapping("/roles") @PreAuthorize("hasAuthority('permissions:read')") public List<Map<String,Object>> roles() {
        return db.sql("SELECT r.code,r.name,r.description,r.enabled,r.version,(SELECT count(*) FROM user_role ur WHERE ur.role_code=r.code) AS members,COALESCE(string_agg(DISTINCT p.resource_id,', ' ORDER BY p.resource_id),'') AS permissions FROM app_role r LEFT JOIN access_rule p ON p.subject_type='ROLE' AND r.code=p.subject_id GROUP BY r.code ORDER BY r.code").query().listOfRows();
    }
    @GetMapping("/users") @PreAuthorize("hasAuthority('org:read')") public List<Map<String,Object>> users() {
        var users=db.sql("SELECT u.username,u.display_name,u.display_name AS \"displayName\",u.org_id AS \"orgId\",o.name AS department,u.enabled,u.security_level AS \"securityLevel\",u.access_version AS version FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.deleted_at IS NULL ORDER BY u.username").query().listOfRows();
        var roles=db.sql("SELECT username,role_code FROM user_role ORDER BY role_code").query().listOfRows();
        var positions=db.sql("SELECT username,position_id FROM user_position ORDER BY position_id").query().listOfRows();
        return users.stream().map(row->{Map<String,Object> user=new LinkedHashMap<>(row);var ids=roles.stream().filter(r->r.get("username").equals(row.get("username"))).map(r->(String)r.get("role_code")).toList();
            user.put("roles",String.join(", ",ids));user.put("roleIds",ids);user.put("positionIds",positions.stream().filter(p->p.get("username").equals(row.get("username"))).map(p->p.get("position_id")).toList());return user;}).toList();
    }
    @GetMapping("/workflows") @PreAuthorize("hasAuthority('platform:read')") public List<Map<String,Object>> workflows() {
        return repository.createProcessDefinitionQuery().latestVersion().list().stream()
            .map(d -> Map.<String,Object>of("key",d.getKey(),"name",d.getName(),"version",d.getVersion(),"id",d.getId(),"suspended",d.isSuspended())).toList();
    }
}
