package com.xinhuachao.platform.identity;

import java.util.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.collaboration.PositionPortals;
import com.xinhuachao.platform.audit.AuditContext;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class IdentityController {
    private final JdbcClient db;
    private final AccessPolicy policy;
    private final MenuController menus;
    private final MobileApplicationService applications;
    private final ObjectMapper json;
    public IdentityController(JdbcClient db,AccessPolicy policy,MenuController menus,MobileApplicationService applications,ObjectMapper json) { this.db = db;this.policy=policy;this.menus=menus;this.applications=applications;this.json=json; }
    @GetMapping("/csrf") public Map<String,String> csrf(CsrfToken csrf) {
        return Map.of("token",csrf.getToken(),"headerName",csrf.getHeaderName());
    }
    /** One fresh request shares the request-local permission snapshot for identity and route checks. */
    @GetMapping("/navigation") public org.springframework.http.ResponseEntity<Map<String,Object>> navigation(@RequestParam String path,@RequestParam(defaultValue="false") boolean admin,@RequestHeader(value="X-Menu-Revision",required=false) String previous,Authentication auth) {
        if(path.length()>100 || !path.startsWith("/"))throw new ResponseStatusException(org.springframework.http.HttpStatus.BAD_REQUEST,"页面地址无效");
        var user=me(auth);String target=path;boolean allowed=true;
        var grants=auth.getAuthorities().stream().map(Object::toString).collect(java.util.stream.Collectors.toSet());
        if(!path.equals("/no-access")) {
            if(admin) {
                allowed=grants.contains("ROLE_ADMIN") && ManagementPages.ALL.stream().anyMatch(p->p.adminPath().equals(path)&&p.granted(grants));
            } else {
                try { @SuppressWarnings("unchecked") var currentMenus=(List<AccessPolicy.Resource>)user.get("menus");if(path.startsWith("/modules/")){
                    if(((List<?>)user.get("applications")).stream().noneMatch(a->path.equals(((Map<?,?>)a).get("path"))))throw new ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);
                }else if("/no-access".equals(((Map<?,?>)user.get("mobileDeskRoutes")).get(path)))throw new ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);
                else if(!path.equals("/")||!mobileRequest())menus.resolve(path,auth,currentMenus); }
                catch(ResponseStatusException ex) {if(ex.getStatusCode().value()!=403)throw ex;allowed=false;}
            }
        }
        if(!allowed){target="/no-access";AuditContext.reason("MENU_ACCESS_DENIED");}
        AuditContext.detail("allowed",allowed);AuditContext.detail("surface",admin?"admin":"portal");
        if(allowed && previous!=null) {
            String revision;
            try {
                revision=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(json.writeValueAsBytes(user)));
            } catch(NoSuchAlgorithmException ex) { throw new IllegalStateException(ex); }
            var result=new LinkedHashMap<String,Object>();
            result.put("revision",revision);
            result.put("target",target);
            result.put("allowed",true);
            if(!revision.equals(previous)) result.put("user",user);
            return org.springframework.http.ResponseEntity.ok(result);
        }
        return org.springframework.http.ResponseEntity.status(allowed?200:403).body(Map.of("user",user,"target",target,"allowed",allowed));
    }
    private boolean mobileRequest(){var attrs=org.springframework.web.context.request.RequestContextHolder.getRequestAttributes();return attrs instanceof org.springframework.web.context.request.ServletRequestAttributes request && "mobile".equals(request.getRequest().getHeader("X-XHC-Client"));}
    @GetMapping("/me") public Map<String,Object> me(Authentication auth) {
        var user = db.sql("SELECT username,display_name,org_id,security_level FROM app_user WHERE username=:name AND enabled=true")
            .param("name",auth.getName()).query().singleRow();
        var permissions=policy.permissions(auth.getName());
        boolean mobile=mobileRequest();
        var portals=PositionPortals.navigation(db,auth.getName(),permissions,policy.menus(permissions),mobile);
        var visibleMenus=portals.menus();
        var available=applications.available(auth.getName(),permissions,visibleMenus);
        Map<String,String> routes=new LinkedHashMap<>();
        if(mobile){
            var permitted=new HashMap<String,Map<String,Object>>();available.forEach(a->permitted.put((String)a.get("id"),a));
            var denied=new HashSet<String>();
            for(var row:db.sql("SELECT e.id,e.path FROM mobile_desk_entry e JOIN mobile_application a ON a.id=e.id ORDER BY a.sort_order,a.id").query().listOfRows()){
                String path=(String)row.get("path");var app=permitted.get(row.get("id"));
                if(app==null){denied.add(path);continue;}
                if(Boolean.TRUE.equals(app.get("primaryPosition")))routes.put(path,(String)app.get("path"));else routes.putIfAbsent(path,(String)app.get("path"));
            }
            denied.removeAll(routes.keySet());visibleMenus=visibleMenus.stream().filter(m->m.path()==null||!denied.contains(m.path())||m.parentId()==null).toList();
            // A root can still grant business functions while its workbench landing is unavailable.
            for(var m:visibleMenus)if(m.path()!=null&&denied.contains(m.path()))routes.put(m.path(),"/no-access");
        }
        return Map.of("desktopPortals",portals.desktopBindings(),"username",user.get("username"),"displayName",user.get("display_name"),"orgId",user.get("org_id"),
            "securityLevel",user.get("security_level"),"menus",visibleMenus,
            "applications",available,"mobileDeskRoutes",routes,"mobileHomePath",MobileApplicationService.homePath(available,visibleMenus,auth.getAuthorities().stream().anyMatch(a->a.getAuthority().equals("ROLE_ADMIN"))),
            "permissions",auth.getAuthorities().stream().map(Object::toString).sorted().toList());
    }
}
