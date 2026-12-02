package com.xinhuachao.platform.identity;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

@RestController
public class MenuMoveController {
    private final JdbcClient db;
    private final AccessPolicy policy;
    private final AuditService audit;
    public MenuMoveController(JdbcClient db,AccessPolicy policy,AuditService audit) {this.db=db;this.policy=policy;this.audit=audit;}
    public record Version(@NotBlank @Size(max=100) String id,@NotNull @Min(1) Integer version) {}
    public record Move(@NotBlank @Size(max=100) String id,@Size(max=100) String parentId,
        @Size(max=100) String beforeId,@NotEmpty @Size(max=10000) List<@NotNull @Valid Version> versions) {}

    @PostMapping("/api/admin/menus/move") @PreAuthorize("hasAuthority('permissions:write')") @Transactional
    public Map<String,Object> move(@Valid @RequestBody Move input) {
        policy.lockChanges();
        var menus=policy.resources().stream().filter(r->!r.kind().equals("FUNCTION")).toList();
        var byId=new HashMap<String,AccessPolicy.Resource>();menus.forEach(r->byId.put(r.id(),r));
        var source=byId.get(input.id());
        if(source==null)throw new ResponseStatusException(HttpStatus.NOT_FOUND,"菜单不存在或已删除");
        // Check the complete snapshot, including hidden/disabled siblings and changed parent grants.
        var versions=new HashMap<String,Integer>();
        for(var v:input.versions())if(versions.put(v.id(),v.version())!=null)throw invalid("菜单版本快照包含重复节点");
        if(versions.size()!=menus.size() || menus.stream().anyMatch(r->!Objects.equals(versions.get(r.id()),r.version())))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"菜单或授权已被其他管理员修改，请刷新后重新移动");
        var parent=byId.get(input.parentId());
        if(input.parentId()!=null && parent==null)throw invalid("请选择有效的上级菜单");
        if(parent!=null&&!parent.displayArea().equals("NAVIGATION"))throw invalid("顶部图标与隐藏入口不能作为目录");
        if(input.id().equals(input.parentId()) || input.id().equals(input.beforeId()))throw invalid("不能将菜单移到自身内部或以自身为定位项");
        var visited=new HashSet<String>();String ancestor=input.parentId();
        while(ancestor!=null){if(ancestor.equals(source.id())||!visited.add(ancestor))throw invalid("不能移入自身或自己的下级菜单");var entry=byId.get(ancestor);ancestor=entry==null?null:entry.parentId();}
        var before=byId.get(input.beforeId());
        if(input.beforeId()!=null && (before==null || !Objects.equals(before.parentId(),input.parentId())))
            throw invalid("排序定位项不属于目标层级");

        var destination=new ArrayList<>(menus.stream().filter(r->Objects.equals(r.parentId(),input.parentId())&&!r.id().equals(source.id())).toList());
        int index=input.beforeId()==null?destination.size():destination.indexOf(before);
        destination.add(index,source);
        var orders=new LinkedHashMap<String,Integer>();
        assignOrders(destination,orders);
        if(!Objects.equals(source.parentId(),input.parentId()))
            assignOrders(menus.stream().filter(r->Objects.equals(r.parentId(),source.parentId())&&!r.id().equals(source.id())).toList(),orders);
        String kind=input.parentId()==null?"TOP_MENU":"SIDE_MENU";
        String page=source.pageKey(),path=source.path();
        // A directory retains its identity and authorization chain at every depth.
        var changes=new ArrayList<AuditService.Change>();
        for(var entry:orders.entrySet()) {
            var old=byId.get(entry.getKey());boolean moved=old.id().equals(source.id());
            String nextKind=moved?kind:old.kind(),nextParent=moved?input.parentId():old.parentId();
            String nextPage=moved?page:old.pageKey(),nextPath=moved?path:old.path();
            if(old.sortOrder()==entry.getValue() && old.kind().equals(nextKind) && Objects.equals(old.parentId(),nextParent)
                && Objects.equals(old.pageKey(),nextPage) && Objects.equals(old.path(),nextPath))continue;
            db.sql("""
              UPDATE access_resource SET kind=:kind,parent_id=:parent,page_key=:page,path=:path,sort_order=:sort,version=version+1 WHERE id=:id
              """).param("id",old.id()).param("kind",nextKind).param("parent",nextParent).param("page",nextPage)
                .param("path",nextPath).param("sort",entry.getValue()).update();
            changes.add(change(old.id(),old.name(),layout(old.kind(),old.parentId(),old.pageKey(),old.path(),old.sortOrder()),
                layout(nextKind,nextParent,nextPage,nextPath,entry.getValue())));
        }
        policy.protectRecovery();
        audit.record(op("config","菜单管理","menu:move","移动菜单及调整层级顺序","menu",source.id()),source.name(),changes,
            Map.of("destinationParent",input.parentId()==null?"ROOT":input.parentId(),"beforeId",input.beforeId()==null?"END":input.beforeId(),"changedMenus",changes.size()));
        return Map.of("moved",!changes.isEmpty(),"changedMenus",changes.size());
    }
    private void assignOrders(List<AccessPolicy.Resource> siblings,Map<String,Integer> orders) {
        if(siblings.size()>9999)throw invalid("同一级菜单数量超过支持范围");
        int step=siblings.size()<=999?10:1;
        for(int i=0;i<siblings.size();i++)orders.put(siblings.get(i).id(),(i+1)*step);
    }
    private Map<String,Object> layout(String kind,String parent,String page,String path,int order) {
        var result=new LinkedHashMap<String,Object>();result.put("kind",kind);result.put("parentId",parent);
        result.put("pageKey",page);result.put("path",path);result.put("sortOrder",order);return result;
    }
    private static ResponseStatusException invalid(String message){return new ResponseStatusException(HttpStatus.BAD_REQUEST,message);}
}
