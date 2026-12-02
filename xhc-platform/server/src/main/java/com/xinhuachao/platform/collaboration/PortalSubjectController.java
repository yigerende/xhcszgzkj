package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

@RestController
@PreAuthorize("hasAuthority('portals:read') and hasAuthority('directory:read')")
@org.springframework.transaction.annotation.Transactional(readOnly=true)
public class PortalSubjectController {
 final PortalController portals;final CollaborationSupport s;final PortalSubjectScope scopes;final PortalAnalytics analytics;final com.xinhuachao.platform.models.ModelQueryService queries;
 public PortalSubjectController(PortalController portals,CollaborationSupport s,PortalSubjectScope scopes,PortalAnalytics analytics,com.xinhuachao.platform.models.ModelQueryService queries){this.portals=portals;this.s=s;this.scopes=scopes;this.analytics=analytics;this.queries=queries;}
 void allowed(UUID id,String page,Authentication actor){var c=map(portals.assigned(id,actor).get("configuration"));if(list(c.get("pages"),8).stream().map(CollaborationSupport::map).noneMatch(p->page.equals(p.get("id"))&&Boolean.TRUE.equals(p.get("scopeEnabled"))))throw bad("本页尚未开启组织分析");}
 @GetMapping("/api/portal/{id}/subjects/{pageId}/organizations")
 public Map<String,Object> organizations(@PathVariable UUID id,@PathVariable String pageId,@RequestParam(defaultValue="") String parent,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){
  allowed(id,pageId,actor);if(parent.length()>64||q.length()>100)throw bad("组织搜索条件过长");
  String search=q.trim();
  return Pages.query(s.db,"o.id,o.name,coalesce((SELECT p.name FROM org_unit p WHERE p.id=o.parent_id),'公司组织') AS department,EXISTS(SELECT 1 FROM org_unit c WHERE c.parent_id=o.id AND c.enabled) AS has_children","FROM ("+PortalDirectoryController.ACTIVE+"SELECT * FROM active_org) o WHERE (:q<>'' AND strpos(lower(o.name),lower(:q))>0 OR :q='' AND (:parent='' AND o.parent_id IS NULL OR o.parent_id=:parent))","o.name,o.id",Map.of("parent",parent,"q",search),page,pageSize);
 }
 @GetMapping("/api/portal/{id}/subjects/{pageId}/people")
 public Map<String,Object> people(@PathVariable UUID id,@PathVariable String pageId,@RequestParam(defaultValue="") String organization,@RequestParam(defaultValue="") String position,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){
  allowed(id,pageId,actor);scopes.select(organization,"",position,actor.getName());if(q.length()>100)throw bad("搜索条件过长");
  String where="FROM app_user u JOIN ("+PortalDirectoryController.ACTIVE+"SELECT * FROM active_org) o ON o.id=u.org_id WHERE u.enabled AND (:q='' OR strpos(lower(u.display_name),lower(:q))>0 OR strpos(lower(u.username),lower(:q))>0)";
  var params=new HashMap<String,Object>();params.put("q",q.trim());
  if(!organization.isBlank()||!position.isBlank()){var metric=Map.<String,Object>of("scopePersonField","@owner");String clause=scopes.condition(metric,new PortalSubjectScope.Selection(organization,"",position),params).replace("r.owner","u.username");where+=" AND "+clause;}
  return Pages.query(s.db,"u.username AS id,u.display_name AS name,o.name AS department",where,"u.display_name,u.username",params,page,pageSize);
 }
 @GetMapping("/api/portal/{id}/subjects/{pageId}/positions")
 public Map<String,Object> positions(@PathVariable UUID id,@PathVariable String pageId,@RequestParam(defaultValue="") String organization,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){
  allowed(id,pageId,actor);scopes.select(organization,"","",actor.getName());if(q.length()>100)throw bad("搜索条件过长");
  var params=new HashMap<String,Object>();params.put("q",q.trim());String where="FROM app_position p JOIN ("+PortalDirectoryController.ACTIVE+"SELECT * FROM active_org) o ON o.id=p.org_id WHERE p.enabled AND (:q='' OR strpos(lower(p.name),lower(:q))>0)";
  if(!organization.isBlank()){params.put("positionOrganization",organization);where+=" AND p.org_id IN ("+PortalSubjectScope.organizations("positionOrganization")+")";}
  return Pages.query(s.db,"p.id,p.name,o.name AS department",where,"p.name,p.id",params,page,pageSize);
 }
 @GetMapping("/api/portal/{id}/subject-records/{widgetId}")
 public Map<String,Object> records(@PathVariable UUID id,@PathVariable String widgetId,@RequestParam(defaultValue="false") boolean desktopTable,@RequestParam(defaultValue="") String organization,@RequestParam(defaultValue="") String person,@RequestParam(defaultValue="") String position,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){
  var c=map(portals.widgetLayout(id,widgetId,actor).get("configuration"));var widget=list(c.get("widgets"),64).stream().map(CollaborationSupport::map).filter(w->widgetId.equals(w.get("id"))&&Set.of("records","crmRecords").contains(w.get("type"))).findFirst().orElseThrow(com.xinhuachao.platform.models.ModelService::missing);
  if(widget.containsKey("recordView"))throw bad("台账视图请使用组件的授权记录入口");
  allowed(id,(String)widget.get("pageId"),actor);var selection=scopes.select(organization,person,position,actor.getName());var mapping=map(widget.getOrDefault("recordScope",Map.of()));var params=new HashMap<String,Object>();String condition=scopes.condition(mapping,selection,params);if(condition==null)throw bad("此明细尚未配置当前层级的业务归属");
  String source=(String)widget.get("sourceId"),q=(String)widget.getOrDefault("query","");var deps=scopes.dependencies(mapping,selection);
  if(widget.get("type").equals("records")){
   int version=((Number)s.models.model(source,false).get("published_version")).intValue();var versions=analytics.compatibleVersions(source,version,actor.getName(),deps);params.put("subjectVersions",versions);condition+=" AND r.schema_version IN (:subjectVersions)";
   return queries.query(source,actor.getName(),q,"{}",page,pageSize,false,false,condition,params);
  }
  analytics.checkFields("crm",source,0,actor.getName(),deps);String tab=PortalRecordOptions.crmTab(widget);
  String status=desktopTable?(String)map(widget.getOrDefault("appearance",Map.of())).getOrDefault("desktopStatus",""):"";
  return analytics.crm.list(source,actor.getName(),q,status,tab,null,page,pageSize,false,"",condition,params);
 }
}
