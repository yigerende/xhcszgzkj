package com.xinhuachao.platform.collaboration;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy.Resource;
import com.xinhuachao.platform.identity.MobileApplicationService;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.audienceSql;

public final class PositionPortals {
    private PositionPortals() {}
    public static final String ROOT = "menu:position-portals";

    // The same selection protects layout, content, files and navigation.
    static String visiblePortal() {
        String binding = " FROM access_resource m WHERE m.parent_id='" + ROOT
            + "' AND m.page_key='portal:'||p.id::text AND m.deleted_at IS NULL";
        String membership = """
            EXISTS (SELECT 1 FROM user_position up
                    JOIN app_position pos ON pos.id=up.position_id AND pos.enabled AND pos.deleted_at IS NULL
                    JOIN org_unit org ON org.id=pos.org_id AND org.enabled AND org.deleted_at IS NULL
                    JOIN app_user u ON u.username=up.username AND u.enabled
                    JOIN access_rule g ON g.subject_type='POSITION' AND g.subject_id=up.position_id
                    WHERE up.username=:u AND g.resource_id=m.id AND u.security_level BETWEEN g.min_level AND g.max_level)
            """;
        String admin = "EXISTS (SELECT 1 FROM user_role ur JOIN app_role role ON role.code=ur.role_code AND role.enabled WHERE ur.username=:u AND ur.role_code='ADMIN')";
        return "p.enabled AND p.deleted_at IS NULL AND (p.is_default OR " + audienceSql("p.audience",":u")
            + ") AND " + MobileApplicationService.portalGuard() + " AND (NOT EXISTS(SELECT 1" + binding
            + ") OR EXISTS(SELECT 1" + binding + " AND m.id IN (:deskMenus) AND (" + admin + " OR " + membership + ")))";
    }

    public record Navigation(List<Resource> menus, Map<String,String> desktopBindings) {}

    public static Navigation navigation(JdbcClient db, String actor, Set<String> grants, List<Resource> menus, boolean mobile) {
        var standalone = new HashSet<String>();
        var bindings = new HashMap<String,String>();
        if (!mobile && !menus.isEmpty() && grants.contains("portals:read")) {
            var menuIds = menus.stream().map(Resource::id).collect(java.util.stream.Collectors.toSet());
            // A workbench can use a published portal even when it has no standalone navigation entry.
            var rows = db.sql("""
                SELECT m.id AS target, p.id::text AS portal, r.configuration->>'entryMenuId' AS source,
                       coalesce((r.configuration#>>'{navigation,standalone}')::boolean,true) AS standalone,
                       (m.id IN (:deskMenus) AND m.display_area='NAVIGATION' AND NOT p.is_default AND
                """ + visiblePortal() + """
                       ) AS allowed
                FROM portal_template p JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version
                JOIN access_resource m ON m.page_key='portal:'||p.id::text AND m.parent_id=:root AND m.deleted_at IS NULL
                WHERE p.enabled AND p.deleted_at IS NULL
                ORDER BY p.priority DESC,p.id
                """).param("root",ROOT).param("deskMenus",menuIds).param("u",actor).query().listOfRows();
            for (var row : rows) {
                boolean allowed = Boolean.TRUE.equals(row.get("allowed"));
                if (allowed && Boolean.TRUE.equals(row.get("standalone"))) standalone.add((String)row.get("target"));
                String source = (String)row.get("source");
                if (source != null && menuIds.contains(source)) {
                    // An empty value distinguishes a restricted binding from an unconfigured workbench.
                    if (allowed) bindings.merge(source,(String)row.get("portal"),(first,next)->first.isEmpty()?next:first);
                    else bindings.putIfAbsent(source,"");
                }
            }
        }
        var visible = menus.stream().filter(m -> ROOT.equals(m.id()) ? !standalone.isEmpty()
                : !ROOT.equals(m.parentId()) || standalone.contains(m.id())).toList();
        return new Navigation(visible,bindings);
    }
}
