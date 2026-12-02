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
public class MenuController {
    private final JdbcClient db;
    private final AccessPolicy policy;
    private final AuditService audit;
    public MenuController(JdbcClient db,AccessPolicy policy,AuditService audit) {this.db=db;this.policy=policy;this.audit=audit;}
    @GetMapping("/api/admin/menus") @PreAuthorize("hasAuthority('permissions:read')")
    public List<AccessPolicy.Resource> list(@RequestParam(defaultValue="") String q) {
        if(q.length()>100) throw invalid("搜索内容不能超过 100 字");
        var menus=policy.menuResources();
        var term=q.trim().toLowerCase(Locale.ROOT);
        if(term.isEmpty()) return menus;
        var ids=new HashSet<String>();
        for(var m:menus) if((m.name()+" "+m.description()).toLowerCase(Locale.ROOT).contains(term)) {
            ids.add(m.id());String parent=m.parentId();var visited=new HashSet<String>();while(parent!=null&&visited.add(parent)){ids.add(parent);String current=parent;parent=menus.stream().filter(x->x.id().equals(current)).map(AccessPolicy.Resource::parentId).filter(Objects::nonNull).findFirst().orElse(null);}
            if(m.kind().equals("TOP_MENU"))menus.stream().filter(c->m.id().equals(c.parentId())).forEach(c->ids.add(c.id()));
        }
        return menus.stream().filter(m->ids.contains(m.id())).toList();
    }
    @GetMapping("/api/admin/menus/page") @PreAuthorize("hasAuthority('permissions:read')")
    public Map<String,Object> page(@RequestParam(defaultValue="") String rootId,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="ALL") String status,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize){
        if(rootId.length()>100||q.length()>100||!Set.of("ALL","ON","OFF").contains(status))throw invalid("查询参数无效");
        var result=com.xinhuachao.platform.common.Pages.query(db,"id","FROM access_resource WHERE deleted_at IS NULL AND kind IN ('TOP_MENU','SIDE_MENU') AND (:q='' OR strpos(lower(name || ' ' || coalesce(description,'')),lower(:q))>0) AND (:status='ALL' OR enabled=(:status='ON')) AND (:root='' OR id IN (WITH RECURSIVE subtree AS (SELECT id FROM access_resource WHERE parent_id=:root AND deleted_at IS NULL AND kind IN ('TOP_MENU','SIDE_MENU') UNION ALL SELECT r.id FROM access_resource r JOIN subtree t ON r.parent_id=t.id WHERE r.deleted_at IS NULL AND r.kind IN ('TOP_MENU','SIDE_MENU')) SELECT id FROM subtree))","sort_order,id",Map.of("q",q.trim(),"status",status,"root",rootId),page,pageSize);
        @SuppressWarnings("unchecked") var items=(List<Map<String,Object>>)result.get("items");var ids=items.stream().map(m->(String)m.get("id")).toList();var all=policy.menuResources();
        var index=new HashMap<String,AccessPolicy.Resource>();all.forEach(r->index.put(r.id(),r));var ancestors=new LinkedHashSet<String>();
        for(String id:ids){var r=index.get(id);var seen=new HashSet<String>();while(r!=null&&r.parentId()!=null&&seen.add(r.parentId())){if(!ids.contains(r.parentId()))ancestors.add(r.parentId());r=index.get(r.parentId());}}
        result.put("items",all.stream().filter(r->ids.contains(r.id())).toList());result.put("ancestors",all.stream().filter(r->ancestors.contains(r.id())).toList());return result;
    }
    /** Sibling pagination: a directory's children never consume another directory's page slots. */
    @GetMapping("/api/admin/menus/tree") @PreAuthorize("hasAuthority('permissions:read')")
    public Map<String,Object> tree(@RequestParam(defaultValue="") String parentId,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="false") boolean expand) {
        if(parentId.length()>100)throw invalid("目录参数无效");
        var index=new LinkedHashMap<String,AccessPolicy.Resource>();policy.menuResources().forEach(r->index.put(r.id(),r));
        if(!parentId.isEmpty()&&!index.containsKey(parentId))throw missing();
        var result=branch(parentId,page,pageSize,index);
        if(expand){var children=new LinkedHashMap<String,Object>();
            @SuppressWarnings("unchecked") var items=(List<AccessPolicy.Resource>)result.get("items");
            if(!items.isEmpty()){
                var ids=items.stream().map(AccessPolicy.Resource::id).toList();
                var firstChildren=db.sql("""
                    SELECT id,parent_id,total FROM (
                      SELECT id,parent_id,count(*) OVER (PARTITION BY parent_id) AS total,
                             row_number() OVER (PARTITION BY parent_id ORDER BY sort_order,id) AS ordinal
                      FROM access_resource WHERE deleted_at IS NULL AND kind IN ('TOP_MENU','SIDE_MENU') AND parent_id IN (:ids)
                    ) ranked WHERE ordinal<=10 ORDER BY parent_id,ordinal
                    """).param("ids",ids).query().listOfRows();
                var groups=new LinkedHashMap<String,List<AccessPolicy.Resource>>();
                var totals=new HashMap<String,Long>();
                for(var child:firstChildren){
                    var parent=(String)child.get("parent_id");
                    var resource=index.get((String)child.get("id"));
                    if(resource!=null)groups.computeIfAbsent(parent,k->new ArrayList<>()).add(resource);
                    totals.put(parent,((Number)child.get("total")).longValue());
                }
                groups.forEach((parent,group)->children.put(parent,Map.of("items",group,"total",totals.get(parent),"page",1,"pageSize",10)));
            }
            result.put("branches",children);
        }
        return result;
    }
    private Map<String,Object> branch(String parent,int page,int pageSize,Map<String,AccessPolicy.Resource> index) {
        var result=com.xinhuachao.platform.common.Pages.query(db,"id","FROM access_resource WHERE deleted_at IS NULL AND kind IN ('TOP_MENU','SIDE_MENU') AND parent_id IS NOT DISTINCT FROM NULLIF(:parent,'')","sort_order,id",Map.of("parent",parent),page,pageSize);
        @SuppressWarnings("unchecked") var rows=(List<Map<String,Object>>)result.get("items");
        result.put("items",rows.stream().map(r->index.get((String)r.get("id"))).filter(Objects::nonNull).toList());return result;
    }
    @GetMapping("/api/admin/menus/pages") @PreAuthorize("hasAuthority('permissions:read')")
    public Map<String,Object> pages() {
        var pages=new ArrayList<>(PortalPages.ALL);
        for(var p:ManagementPages.ALL)pages.add(new PortalPages.Page(p.pageKey(),"管理 · "+p.name(),p.path(),"在员工门户使用同一管理功能；另需功能权限："+String.join(" / ",p.permissions())));
        pages.add(new PortalPages.Page("link","网页链接",null,"打开配置的 HTTP/HTTPS 网页或已登记的站内页面"));
        for(var m:db.sql("SELECT m.id,r.name FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.deleted_at IS NULL ORDER BY r.name").query().listOfRows())
            pages.add(new PortalPages.Page("model:"+m.get("id"),"台账 · "+m.get("name"),"/ledger/"+m.get("id"),"独立业务台账：新增、查询、编辑、归档及流程；仍需模型操作授权"));
        for(var v:db.sql("SELECT m.id,r.name,v->>'id' AS view_id,v->>'name' AS view_name FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version CROSS JOIN LATERAL jsonb_array_elements(coalesce(r.schema->'workspace'->'views','[]'::jsonb)) v WHERE m.deleted_at IS NULL ORDER BY r.name").query().listOfRows())
            pages.add(new PortalPages.Page("model-view:"+v.get("id")+":"+v.get("view_id"),v.get("name")+" · "+v.get("view_name"),"/model-view/"+v.get("id")+"/"+v.get("view_id"),"已发布模型的配置视图；同时校验台账和当前数据权限"));
        for(var portal:db.sql("SELECT id,name FROM portal_template WHERE deleted_at IS NULL AND enabled AND published_version>0 ORDER BY name").query().listOfRows())pages.add(new PortalPages.Page("portal:"+portal.get("id"),"门户 · "+portal.get("name"),"/portals/"+portal.get("id"),"挂载已发布门户；同时校验门户适用范围和组件权限"));
        return Map.of("pages",pages,"icons",PortalPages.ICONS);
    }
    @GetMapping("/api/admin/menus/{id}") @PreAuthorize("hasAuthority('permissions:read')")
    public AccessPolicy.Resource detail(@PathVariable String id) {
        return policy.menuResources().stream().filter(r->r.id().equals(id)).findFirst().orElseThrow(MenuController::missing);
    }
    public record Input(@NotBlank @Size(max=100) String name,@NotNull @Pattern(regexp="TOP_MENU|SIDE_MENU") String kind,
        @Size(max=100) String parentId,@Size(max=100) String pageKey,@NotBlank @Size(max=30) String icon,
        @NotNull @Min(0) @Max(9999) Integer sortOrder,@NotNull Boolean enabled,
        @NotNull @Min(0) @Max(100) Integer minLevel,@NotNull @Size(max=300) String description,
        @Min(1) Integer version,@Size(max=2000) String linkUrl,@Pattern(regexp="NAVIGATION|HEADER|HIDDEN") String displayArea) {}
    private String validate(Input input,String id) {
        if(input.displayArea()!=null&&!input.displayArea().equals("NAVIGATION")) {
            if(input.pageKey()==null||input.pageKey().equals("workspace"))throw invalid("顶部图标或隐藏入口需要绑定具体页面");
            if(db.sql("SELECT count(*) FROM access_resource WHERE parent_id=:id AND deleted_at IS NULL AND kind IN ('TOP_MENU','SIDE_MENU')").param("id",id).query(Long.class).single()>0)throw invalid("含下级菜单的目录不能设置为顶部图标或隐藏入口");
        }
        if(input.parentId()!=null&&db.sql("SELECT count(*) FROM access_resource WHERE id=:id AND display_area<>'NAVIGATION'").param("id",input.parentId()).query(Long.class).single()>0)throw invalid("请使用普通导航目录作为上级");
        if(!PortalPages.ICONS.contains(input.icon())) throw invalid("请选择支持的菜单图标");
        if(input.kind().equals("TOP_MENU")) {
            if(input.parentId()!=null)throw invalid("顶部菜单不能设置上级");
            if(input.pageKey()==null)return null;
        }
        if(input.kind().equals("SIDE_MENU") && (input.parentId()==null || db.sql("SELECT count(*) FROM access_resource WHERE id=:id AND kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL").param("id",input.parentId()).query(Long.class).single()==0))
            throw invalid("请选择有效的上级菜单");
        if(input.parentId()!=null) {
            var parents=new HashMap<String,String>();policy.menuResources().forEach(x->parents.put(x.id(),x.parentId()));
            var seen=new HashSet<String>();String cursor=input.parentId();
            while(cursor!=null){if(cursor.equals(id)||!seen.add(cursor))throw invalid("不能将菜单放入自身或自己的下级");cursor=parents.get(cursor);}
        }
        if("link".equals(input.pageKey())) {validateLink(input.linkUrl());return "/links/"+id.replace(':','-');}
        if(input.linkUrl()!=null&&!input.linkUrl().isBlank())throw invalid("只有网页链接类型可填写地址");
        // A nested directory groups authorized descendants without inventing a landing page.
        if(input.pageKey()==null)return null;
        if(input.pageKey()!=null&&input.pageKey().startsWith("management:"))return ManagementPages.byKey(input.pageKey()).orElseThrow(()->invalid("请选择已登记的管理页面")).path();
        if(input.pageKey()!=null&&input.pageKey().startsWith("portal:")) {
            String portal=input.pageKey().substring(7);if(!portal.matches("[a-fA-F0-9-]{36}")||db.sql("SELECT count(*) FROM portal_template WHERE id::text=:id AND deleted_at IS NULL AND published_version>0").param("id",portal).query(Integer.class).single()!=1)throw invalid("请选择已发布门户");return "/portals/"+portal;
        }
        if(input.pageKey()!=null&&input.pageKey().startsWith("model-view:")) {
            var parts=input.pageKey().split(":");if(parts.length!=3||db.sql("SELECT count(*) FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version CROSS JOIN LATERAL jsonb_array_elements(coalesce(r.schema->'workspace'->'views','[]'::jsonb)) v WHERE m.deleted_at IS NULL AND m.id=:m AND v->>'id'=:v").param("m",parts[1]).param("v",parts[2]).query(Long.class).single()!=1)throw invalid("请选择已发布的应用视图");
            return "/model-view/"+parts[1]+"/"+parts[2];
        }
        if(input.pageKey()!=null&&input.pageKey().startsWith("model:")) {
            String model=input.pageKey().substring(6);
            if(db.sql("SELECT count(*) FROM business_model WHERE deleted_at IS NULL AND id=:id AND published_version>0").param("id",model).query(Long.class).single()==0)throw invalid("请选择已发布的模型台账");
            return "/ledger/"+model;
        }
        var page=PortalPages.ALL.stream().filter(p->p.key().equals(input.pageKey())).findFirst().orElseThrow(()->invalid("请选择已注册的业务页面"));
        return page.key().equals("workspace")?"/workspace/"+id.replace(':','-'):page.path();
    }
    private void validateLink(String url) {
        if(url==null||url.isBlank()||!url.equals(url.trim())||url.contains("\\")||url.chars().anyMatch(c->c<32||c==127))throw invalid("请填写有效网页地址");
        try {
            var uri=new java.net.URI(url);
            if(url.startsWith("/")&&!url.startsWith("//")) {
                if(uri.getRawAuthority()!=null||uri.getPath()==null||!uri.getPath().equals(uri.normalize().getPath())||db.sql("SELECT count(*) FROM access_resource WHERE path=:p AND kind IN ('TOP_MENU','SIDE_MENU') AND page_key<>'link' AND deleted_at IS NULL").param("p",uri.getPath()).query(Long.class).single()==0)throw invalid("站内链接必须指向已登记的业务页面");
            } else if(uri.getScheme()==null||!Set.of("http","https").contains(uri.getScheme())||uri.getHost()==null||uri.getUserInfo()!=null)throw invalid("仅支持 HTTP/HTTPS 网页地址，不允许脚本、文件或含凭据的地址");
        } catch(java.net.URISyntaxException e){throw invalid("网页地址格式错误");}
    }
    private void bindModel(String page) {
        if(page!=null&&page.startsWith("model:"))db.sql("UPDATE access_resource SET page_key=:page,version=version+1 WHERE id=:id AND page_key IS DISTINCT FROM :page")
            .param("page",page).param("id",page+":read").update();
    }
    private Object safeMenu(AccessPolicy.Resource r){
        var value=new LinkedHashMap<String,Object>();value.put("id",r.id());value.put("name",r.name());value.put("kind",r.kind());value.put("parentId",r.parentId());value.put("pageKey",r.pageKey());value.put("path",r.path());value.put("version",r.version());value.put("icon",r.icon());value.put("sortOrder",r.sortOrder());value.put("enabled",r.enabled());value.put("minLevel",r.minLevel());value.put("description",r.description());value.put("linkConfigured",r.linkUrl()!=null);value.put("displayArea",r.displayArea());return value;
    }
    @PostMapping("/api/admin/menus") @PreAuthorize("hasAuthority('permissions:write')") @Transactional
    public Map<String,Object> create(@Valid @RequestBody Input input) {
        policy.lockChanges();var id="menu:custom:"+UUID.randomUUID().toString().replace("-","");
        var path=validate(input,id);
        db.sql("""
          INSERT INTO access_resource(id,name,kind,parent_id,page_key,path,icon,sort_order,enabled,min_level,description,link_url,display_area)
          VALUES (:id,:name,:kind,:parent,:page,:path,:icon,:sort,:enabled,:min,:description,:link,:area)
          """).param("id",id).param("name",input.name().trim()).param("kind",input.kind()).param("parent",input.parentId())
            .param("page",input.pageKey()).param("path",path).param("icon",input.icon()).param("sort",input.sortOrder())
            .param("enabled",input.enabled()).param("min",input.minLevel()).param("description",input.description().trim()).param("link","link".equals(input.pageKey())?input.linkUrl():null).param("area",input.displayArea()==null?"NAVIGATION":input.displayArea()).update();
        bindModel(input.pageKey());
        db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id",id).update();
        audit.record(op("config","菜单管理","menu:create","新增前台菜单","menu",id),input.name().trim(),
            List.of(change("menu","菜单配置",null,safeMenu(detail(id))),change("initialAccess","初始授权",null,"ROLE:ADMIN / 0–100")),Map.of());
        return Map.of("id",id,"version",1);
    }
    private Map<String,Object> locked(String id,Integer version) {
        if(version==null || version<1)throw invalid("请提供当前菜单版本");
        var rows=db.sql("SELECT * FROM access_resource WHERE id=:id AND kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL FOR UPDATE").param("id",id).query().listOfRows();
        if(rows.isEmpty())throw missing();var current=rows.getFirst();
        if(((Number)current.get("version")).intValue()!=version)throw new ResponseStatusException(HttpStatus.CONFLICT,"菜单已被其他管理员修改，请刷新后重试");
        return current;
    }
    @PutMapping("/api/admin/menus/{id}") @PreAuthorize("hasAuthority('permissions:write')") @Transactional
    public Map<String,Integer> update(@PathVariable String id,@Valid @RequestBody Input input) {
        policy.lockChanges();var current=locked(id,input.version());
        if(!current.get("kind").equals(input.kind()))throw invalid("请通过拖动或移动菜单功能调整层级");
        var path=validate(input,id);var before=detail(id);
        db.sql("""
          UPDATE access_resource SET name=:name,parent_id=:parent,page_key=:page,path=:path,icon=:icon,sort_order=:sort,
            enabled=:enabled,min_level=:min,description=:description,link_url=:link,display_area=:area,version=version+1 WHERE id=:id
          """).param("id",id).param("name",input.name().trim()).param("parent",input.parentId()).param("page",input.pageKey())
            .param("path",path).param("icon",input.icon()).param("sort",input.sortOrder()).param("enabled",input.enabled())
            .param("min",input.minLevel()).param("description",input.description().trim()).param("link","link".equals(input.pageKey())?input.linkUrl():null).param("area",input.displayArea()==null?current.get("display_area"):input.displayArea()).update();
        bindModel(input.pageKey());
        policy.protectRecovery();
        audit.record(op("config","菜单管理","menu:update","修改前台菜单","menu",id),input.name().trim(),changes(before,detail(id)),Map.of());
        return Map.of("version",input.version()+1);
    }
    @DeleteMapping("/api/admin/menus/{id}") @PreAuthorize("hasAuthority('permissions:write')") @Transactional
    public Map<String,Boolean> delete(@PathVariable String id,@RequestParam int version) {
        policy.lockChanges();locked(id,version);var before=detail(id);
        if(db.sql("SELECT count(*) FROM access_resource WHERE parent_id=:id AND deleted_at IS NULL").param("id",id).query(Long.class).single()>0)
            throw new ResponseStatusException(HttpStatus.CONFLICT,"该菜单仍有下级，请先移动或删除下级菜单");
        db.sql("UPDATE access_resource SET deleted_at=now(),enabled=false,version=version+1 WHERE id=:id").param("id",id).update();
        policy.protectRecovery();
        audit.record(op("config","菜单管理","menu:delete","删除前台菜单","menu",id),before.name(),
            List.of(change("menu","已删除的菜单配置",safeMenu(before),null)),Map.of("retainsBusinessData",true));
        return Map.of("deleted",true);
    }
    @GetMapping("/api/navigation/resolve")
    public Map<String,String> resolve(@RequestParam String path,Authentication auth) {return resolve(path,auth,policy.menuResources());}
    public Map<String,String> resolve(String path,Authentication auth,List<AccessPolicy.Resource> resources) {
        if(path.length()>100)throw invalid("页面地址不受支持");
        var menu=resources.stream().filter(r->!r.kind().equals("FUNCTION")&&path.equals(r.path())).findFirst();
        if(menu.isEmpty() || auth.getAuthorities().stream().noneMatch(a->a.getAuthority().equals(menu.get().id()))) {
            AuditContext.reason("MENU_ACCESS_DENIED");
            throw new ResponseStatusException(HttpStatus.FORBIDDEN,"菜单不存在、已删除或没有访问权限");
        }
        AuditContext.detail("menuId",menu.get().id());
        var m=menu.get();
        if(m.pageKey().startsWith("management:")&&!ManagementPages.visible(m.pageKey(),policy.permissions(auth.getName())))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有此管理功能的操作权限");
        if(m.pageKey().startsWith("model:")&&!policy.permissions(auth.getName()).containsAll(Set.of("records:read",m.pageKey()+":read")))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有此台账的查看权限");
        if(m.pageKey().startsWith("model-view:")&&!policy.permissions(auth.getName()).containsAll(Set.of("records:read","model:"+m.pageKey().split(":")[1]+":read")))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有此应用视图的数据权限");
        var result=new HashMap<String,String>();result.put("id",m.id());result.put("pageKey",m.pageKey());result.put("name",m.name());
        if("link".equals(m.pageKey())){validateLink(m.linkUrl());result.put("linkUrl",m.linkUrl());}
        return result;
    }
    private List<AuditService.Change> changes(AccessPolicy.Resource before,AccessPolicy.Resource after) {
        return List.of(change("name","菜单名称",before.name(),after.name()),change("parentId","上级菜单",before.parentId(),after.parentId()),
            change("pageKey","绑定页面",before.pageKey(),after.pageKey()),change("path","页面地址",before.path(),after.path()),
            change("icon","菜单图标",before.icon(),after.icon()),change("sortOrder","显示顺序",before.sortOrder(),after.sortOrder()),
            change("enabled","启用状态",before.enabled(),after.enabled()),change("minLevel","最低安全等级",before.minLevel(),after.minLevel()),
            change("description","菜单说明",before.description(),after.description()),change("displayArea","电脑端展示位置",before.displayArea(),after.displayArea()),change("linkChanged","链接已变更",null,!Objects.equals(before.linkUrl(),after.linkUrl())));
    }
    private static ResponseStatusException missing(){return new ResponseStatusException(HttpStatus.NOT_FOUND,"菜单不存在或已删除");}
    private static ResponseStatusException invalid(String reason){return new ResponseStatusException(HttpStatus.BAD_REQUEST,reason);}
}
