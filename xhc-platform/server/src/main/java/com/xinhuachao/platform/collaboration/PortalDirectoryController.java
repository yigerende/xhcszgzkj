package com.xinhuachao.platform.collaboration;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelService.missing;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Generic organization source for configured portal directory widgets. No HR model or duplicate people store. */
@RestController @PreAuthorize("hasAuthority('portals:read') and hasAuthority('directory:read')")
@org.springframework.transaction.annotation.Transactional(readOnly=true)
public class PortalDirectoryController {
 final PortalController portals;final JdbcClient db;
 public PortalDirectoryController(PortalController portals,JdbcClient db){this.portals=portals;this.db=db;}
 Map<String,Object> widget(UUID id,String widget,Authentication actor){var config=map(portals.widgetLayout(id,widget,actor).get("configuration"));return list(config.get("widgets"),64).stream().map(CollaborationSupport::map).filter(w->widget.equals(w.get("id"))&&"directory".equals(w.get("type"))).findFirst().orElseThrow(()->missing());}
 static final String ACTIVE="WITH RECURSIVE active_org AS (SELECT id,parent_id,name,CASE WHEN kind='BRANCH' THEN name ELSE '' END AS branch FROM org_unit WHERE enabled AND parent_id IS NULL UNION ALL SELECT o.id,o.parent_id,o.name,CASE WHEN o.kind='BRANCH' THEN o.name ELSE p.branch END FROM org_unit o JOIN active_org p ON o.parent_id=p.id WHERE o.enabled) ";
 static final String SCOPE="WITH RECURSIVE scope_org AS (SELECT id FROM org_unit WHERE enabled AND id IN (:roots) UNION SELECT o.id FROM org_unit o JOIN scope_org p ON o.parent_id=p.id WHERE o.enabled) SELECT id FROM scope_org";
 List<?> roots(Map<String,Object> widget){return (List<?>)widget.getOrDefault("directoryRoots",List.of());}
 Map<String,Object> scopeParams(Map<String,Object> widget){var roots=roots(widget);var params=new HashMap<String,Object>();params.put("allRoots",roots.isEmpty());params.put("roots",roots.isEmpty()?List.of(""):roots);return params;}
 @GetMapping("/api/portal/{id}/directory/{widget}")
 public Map<String,Object> people(@PathVariable UUID id,@PathVariable String widget,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="") String organization,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){
  var w=widget(id,widget,actor);if(q.length()>100||organization.length()>64)throw bad("目录查询条件过长");
  var selected=(List<?>)w.getOrDefault("directoryFields",List.of("department","positions","phone","email","location"));
  String columns="u.username AS id,u.display_name AS name";
  if(selected.contains("department"))columns+=",o.name AS department";
  if(selected.contains("branch"))columns+=",o.branch AS branch";
  if(selected.contains("positions"))columns+=",coalesce(p.names,'') AS positions";
  if(selected.contains("manager"))columns+=",coalesce((SELECT manager.display_name FROM app_user manager WHERE manager.username=u.manager_username AND manager.enabled),'') AS manager";
  for(String key:List.of("phone","mobile","email","location","employeeNo","jobTitle","jobGrade"))if(selected.contains(key))columns+=",coalesce(u.work_contact->>'"+key+"','') AS \""+key+"\"";
  String from="FROM app_user u JOIN ("+ACTIVE+"SELECT * FROM active_org) o ON o.id=u.org_id LEFT JOIN LATERAL (SELECT string_agg(ap.name,'、' ORDER BY ap.name) AS names FROM user_position up JOIN app_position ap ON ap.id=up.position_id JOIN ("+ACTIVE+"SELECT * FROM active_org) po ON po.id=ap.org_id WHERE up.username=u.username AND ap.enabled) p ON true WHERE u.enabled AND (:q='' OR strpos(lower(concat_ws(' ',u.display_name,o.name,p.names)),lower(:q))>0) AND (:org='' OR u.org_id IN (WITH RECURSIVE branch AS (SELECT id FROM org_unit WHERE enabled AND id=:org UNION ALL SELECT c.id FROM org_unit c JOIN branch b ON c.parent_id=b.id WHERE c.enabled) SELECT id FROM branch))";
  from+=" AND (:allRoots OR u.org_id IN ("+SCOPE+"))";
  from=from.replace("u.display_name,o.name,p.names","u.display_name,o.name,p.names,u.work_contact->>'employeeNo'");
  var params=scopeParams(w);params.put("q",q.trim());params.put("org",organization);
  return Pages.query(db,columns,from,"u.display_name,u.username",params,page,pageSize);
 }
 @GetMapping("/api/portal/{id}/directory/{widget}/organizations")
 public Map<String,Object> organizations(@PathVariable UUID id,@PathVariable String widget,@RequestParam(defaultValue="") String parent,@RequestParam(defaultValue="1") int page,Authentication actor){
  var w=widget(id,widget,actor);if(parent.length()>64)throw bad("组织标识无效");var params=scopeParams(w);params.put("parent",parent);
  return Pages.query(db,"o.id,o.name,EXISTS(SELECT 1 FROM org_unit c WHERE c.parent_id=o.id AND c.enabled) AS has_children","FROM ("+ACTIVE+"SELECT * FROM active_org) o WHERE (CASE WHEN :parent='' THEN (CASE WHEN :allRoots THEN o.parent_id IS NULL ELSE o.id IN (:roots) END) ELSE o.parent_id=:parent END) AND (:allRoots OR o.id IN ("+SCOPE+"))","o.name,o.id",params,page,50);
 }
}
