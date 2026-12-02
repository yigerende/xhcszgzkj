package com.xinhuachao.platform.identity;

import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

/** PostgreSQL is the authority. Every authenticated request evaluates current membership and policy. */
@Service
public class AccessPolicy {
    private final JdbcClient db;
    private static final String REQUEST_SNAPSHOT=AccessPolicy.class.getName()+".snapshot";
    private static final class RequestSnapshot {
        boolean reusable=true;
        final Map<String,Set<String>> users=new HashMap<>();
    }
    private RequestSnapshot requestSnapshot() {
        if(!(RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes attributes))return null;
        var request=attributes.getRequest();
        var snapshot=(RequestSnapshot)request.getAttribute(REQUEST_SNAPSHOT);
        if(snapshot==null){snapshot=new RequestSnapshot();request.setAttribute(REQUEST_SNAPSHOT,snapshot);}
        return snapshot;
    }
    private void invalidateSnapshot(boolean configurationChange) {
        com.xinhuachao.platform.common.ReadRequestMemo.disable();
        var snapshot=requestSnapshot();
        if(snapshot!=null){snapshot.users.clear();if(configurationChange)snapshot.reusable=false;}
    }
    public AccessPolicy(JdbcClient db) {this.db=db;}
    public record Resource(String id,String name,String kind,String parentId,String path,String icon,int sortOrder,boolean enabled,int minLevel,int version,String pageKey,String description,String linkUrl,String displayArea) {}
    public List<Resource> resources() {
        return db.sql("""
          SELECT r.id,r.name,r.kind,CASE WHEN r.kind='FUNCTION' AND r.page_key IS NOT NULL THEN m.id ELSE r.parent_id END AS parent_id,
            r.path,r.icon,r.sort_order,r.enabled,r.min_level,r.version,r.page_key,r.description,r.link_url,r.display_area
          FROM access_resource r LEFT JOIN access_resource m ON r.kind='FUNCTION' AND r.page_key=m.page_key
            AND m.kind IN ('TOP_MENU','SIDE_MENU') AND m.deleted_at IS NULL
          WHERE r.deleted_at IS NULL ORDER BY r.sort_order,r.id
          """)
            .query(Resource.class).list();
    }
    private record GrantNode(String id,String parentId) {}
    public Set<String> permissions(String username) {
        // Never cache across requests. Configuration mutations may change grants repeatedly in one transaction.
        var snapshot=requestSnapshot();
        if(snapshot!=null&&snapshot.reusable&&snapshot.users.containsKey(username))return snapshot.users.get(username);
        // One statement reads membership, level, rules and resources from the same committed snapshot.
        // Resolve matching grants once; avoid rechecking every role/position for each resource.
        // MATERIALIZED is local to this statement, never a cross-request authorization cache.
        var rows=db.sql("""
          WITH RECURSIVE ancestors AS (
            SELECT o.id,o.parent_id FROM org_unit o JOIN app_user u ON u.org_id=o.id WHERE u.username=:u AND u.enabled
            UNION ALL SELECT o.id,o.parent_id FROM org_unit o JOIN ancestors a ON a.parent_id=o.id
          ), eligible_rules AS MATERIALIZED (
            SELECT DISTINCT g.resource_id FROM access_rule g CROSS JOIN app_user u
            WHERE u.username=:u AND u.enabled AND u.security_level BETWEEN g.min_level AND g.max_level AND (
                g.subject_type='ALL' OR
                (g.subject_type='USER' AND g.subject_id=u.username) OR
                (g.subject_type='ROLE' AND g.subject_id IN (SELECT ur.role_code FROM user_role ur JOIN app_role ar ON ar.code=ur.role_code WHERE ur.username=:u AND ar.enabled)) OR
                (g.subject_type='POSITION' AND g.subject_id IN (SELECT up.position_id FROM user_position up JOIN app_position p ON p.id=up.position_id JOIN org_unit o ON o.id=p.org_id WHERE up.username=:u AND p.enabled AND o.enabled)) OR
                (g.subject_type IN ('DEPARTMENT','BRANCH') AND g.subject_id IN (SELECT o.id FROM org_unit o WHERE o.enabled) AND (g.subject_id=u.org_id OR (g.include_descendants AND g.subject_id IN (SELECT id FROM ancestors))))
              )
          )
          SELECT r.id,CASE WHEN r.kind='FUNCTION' AND r.page_key IS NOT NULL THEN m.id ELSE r.parent_id END AS parent_id
          FROM access_resource r LEFT JOIN access_resource m ON r.kind='FUNCTION' AND r.page_key=m.page_key
            AND m.kind IN ('TOP_MENU','SIDE_MENU') AND m.deleted_at IS NULL
          JOIN eligible_rules granted ON granted.resource_id=r.id
          CROSS JOIN app_user u WHERE u.username=:u AND u.enabled AND r.enabled AND r.deleted_at IS NULL
            AND u.security_level>=r.min_level AND (r.kind<>'FUNCTION' OR r.page_key IS NULL OR m.id IS NOT NULL)
            AND NOT EXISTS(SELECT 1 FROM ancestors a JOIN org_unit o ON o.id=a.id WHERE NOT o.enabled)
          """).param("u",username).query((rs,index)->new GrantNode(rs.getString("id"),rs.getString("parent_id"))).list();
        var byId=new HashMap<String,GrantNode>();
        rows.forEach(r->byId.put(r.id(),r));
        var result=new HashSet<String>();var checked=new HashMap<String,Boolean>();
        for(var id:byId.keySet()) if(allowed(id,byId,checked,new HashSet<>())) result.add(id);
        var granted=Set.copyOf(result);
        if(snapshot!=null&&snapshot.reusable)snapshot.users.put(username,granted);
        return granted;
    }
    private boolean allowed(String id,Map<String,GrantNode> rows,Map<String,Boolean> checked,Set<String> visiting) {
        if(checked.containsKey(id)) return checked.get(id);
        if(!visiting.add(id)) return false;
        var r=rows.get(id);
        boolean ok=r!=null
            && (r.parentId()==null || allowed(r.parentId(),rows,checked,visiting));
        visiting.remove(id);checked.put(id,ok);return ok;
    }
    /** Navigation needs only menu rows; avoid joining every model/function resource a second time. */
    public List<Resource> menuResources() {
        return com.xinhuachao.platform.common.ReadRequestMemo.get("access:menu-resources",()->db.sql("SELECT id,name,kind,parent_id,path,icon,sort_order,enabled,min_level,version,page_key,description,link_url,display_area FROM access_resource WHERE deleted_at IS NULL AND kind IN ('TOP_MENU','SIDE_MENU') ORDER BY sort_order,id") 
            .query((rs,i)->new Resource(rs.getString(1),rs.getString(2),rs.getString(3),rs.getString(4),
                rs.getString(5),rs.getString(6),rs.getInt(7),rs.getBoolean(8),rs.getInt(9),rs.getInt(10),
                rs.getString(11),rs.getString(12),rs.getString(13),rs.getString(14))).list());
    }
    public List<Resource> menus(Set<String> permissions) {
        var available=menuResources().stream().filter(r->permissions.contains(r.id())).toList();
        var index=new HashMap<String,Resource>();available.forEach(r->index.put(r.id(),r));
        var visible=new LinkedHashMap<String,Resource>();
        for(var r:available)if((r.pageKey()==null||!r.pageKey().startsWith("model:")||(permissions.contains("records:read")&&permissions.contains(r.pageKey()+":read")))
            &&(r.pageKey()==null||!r.pageKey().startsWith("model-view:")||permissions.containsAll(Set.of("records:read","model:"+r.pageKey().split(":")[1]+":read")))
            &&(r.pageKey()==null||!r.pageKey().startsWith("management:")||ManagementPages.visible(r.pageKey(),permissions)))visible.put(r.id(),r);
        // A menu may bind a page and also contain other pages. Preserve authorized children
        // when the parent's own page is unavailable, exposing that parent only as a directory.
        for(var r:List.copyOf(visible.values())){
            var seen=new HashSet<String>();String parent=r.parentId();
            while(parent!=null&&seen.add(parent)){
                var p=index.get(parent);if(p==null)break;
                visible.putIfAbsent(p.id(),new Resource(p.id(),p.name(),p.kind(),p.parentId(),null,p.icon(),p.sortOrder(),p.enabled(),p.minLevel(),p.version(),null,p.description(),null,p.displayArea()));parent=p.parentId();
            }
        }
        var granted=available.stream().filter(r->visible.containsKey(r.id())).map(r->visible.get(r.id())).toList();
        return granted.stream().filter(r->!r.kind().equals("TOP_MENU") || r.path()!=null || granted.stream().anyMatch(c->r.id().equals(c.parentId()))).toList();
    }
    /** Business mutations share the policy barrier; authorization/configuration changes stay exclusive. */
    /** Correlated, database-side equivalent for audience reports; never materializes an unpaged user list. */
    public static String permissionSql(String userExpression,String resourceParameter) {
        if(!userExpression.matches("[a-z]+\\.[a-z_]+")||!resourceParameter.matches(":[a-zA-Z]+"))throw new IllegalArgumentException();
        return "EXISTS(WITH RECURSIVE chain AS (SELECT r.id,CASE WHEN r.kind='FUNCTION' AND r.page_key IS NOT NULL THEN m.id ELSE r.parent_id END AS parent_id,r.enabled AND r.deleted_at IS NULL AND (r.kind<>'FUNCTION' OR r.page_key IS NULL OR m.id IS NOT NULL) AS valid,r.min_level FROM access_resource r LEFT JOIN access_resource m ON r.kind='FUNCTION' AND r.page_key=m.page_key AND m.kind IN ('TOP_MENU','SIDE_MENU') AND m.deleted_at IS NULL WHERE r.id="+resourceParameter+" UNION SELECT r.id,r.parent_id,r.enabled AND r.deleted_at IS NULL,r.min_level FROM access_resource r JOIN chain c ON c.parent_id=r.id),orgs AS (SELECT o.id,o.parent_id,o.enabled FROM org_unit o JOIN app_user x ON x.org_id=o.id WHERE x.username="+userExpression+" UNION SELECT o.id,o.parent_id,o.enabled FROM org_unit o JOIN orgs p ON p.parent_id=o.id) SELECT 1 FROM app_user au WHERE au.username="+userExpression+" AND au.enabled AND NOT EXISTS(SELECT 1 FROM orgs WHERE NOT enabled) AND EXISTS(SELECT 1 FROM chain) AND NOT EXISTS(SELECT 1 FROM chain r WHERE NOT r.valid OR au.security_level<r.min_level OR NOT EXISTS(SELECT 1 FROM access_rule g WHERE g.resource_id=r.id AND au.security_level BETWEEN g.min_level AND g.max_level AND (g.subject_type='ALL' OR (g.subject_type='USER' AND g.subject_id=au.username) OR (g.subject_type='ROLE' AND EXISTS(SELECT 1 FROM user_role ur JOIN app_role ar ON ar.code=ur.role_code WHERE ur.username=au.username AND ur.role_code=g.subject_id AND ar.enabled)) OR (g.subject_type='POSITION' AND EXISTS(SELECT 1 FROM user_position up JOIN app_position p ON p.id=up.position_id JOIN org_unit o ON o.id=p.org_id WHERE up.username=au.username AND up.position_id=g.subject_id AND p.enabled AND o.enabled)) OR (g.subject_type IN ('DEPARTMENT','BRANCH') AND EXISTS(SELECT 1 FROM org_unit o WHERE o.id=g.subject_id AND o.enabled) AND (g.subject_id=au.org_id OR (g.include_descendants AND g.subject_id IN (SELECT id FROM orgs))))))))";
    }
    public void lockUse() {db.sql("SELECT pg_advisory_xact_lock_shared(82745109)").query().singleRow();invalidateSnapshot(false);requireManagementEntry();}
    public void lockCommand(String key) {db.sql("SELECT pg_advisory_xact_lock(hashtextextended(:key,82745110))").param("key",key).query().singleRow();}
    public void lockChanges() {db.sql("SELECT pg_advisory_xact_lock(82745109)").query().singleRow();invalidateSnapshot(true);requireManagementEntry();}
    /** Recheck mounted-page access after waiting on the same policy barrier as menu revocation. */
    private void requireManagementEntry(){
        if(!(RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes attributes))return;
        var request=attributes.getRequest();if(!request.getRequestURI().startsWith("/api/admin/"))return;
        var principal=request.getUserPrincipal();if(principal==null)throw new ResponseStatusException(HttpStatus.FORBIDDEN,"管理功能未授权");
        String user=principal.getName();
        if(db.sql("SELECT EXISTS(SELECT 1 FROM user_role ur JOIN app_role ar ON ar.code=ur.role_code JOIN app_user u ON u.username=ur.username WHERE u.username=:u AND u.enabled AND ar.enabled AND ur.role_code='ADMIN')").param("u",user).query(Boolean.class).single())return;
        if(!ManagementPages.apiAllowed(request.getRequestURI(),request.getMethod(),permissions(user),menuResources()))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"管理菜单或功能授权已变化");
    }
    public void protectRecovery() {
        var admins=db.sql("SELECT u.username FROM app_user u JOIN user_role r ON r.username=u.username JOIN app_role ar ON ar.code=r.role_code WHERE u.enabled AND ar.enabled AND r.role_code='ADMIN'").query(String.class).list();
        if(admins.stream().noneMatch(u->permissions(u).containsAll(Set.of("permissions:read","permissions:write"))))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"必须保留至少一位能够查看并维护授权的有效管理员");
    }
}
