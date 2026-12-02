package com.xinhuachao.platform.identity;

import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.audienceSql;

/** Application entries organize existing grants; an application never grants access to its children. */
@Service public class MobileApplicationService {
 private final JdbcClient db;
 private final SystemAddressService addresses;
 private final tools.jackson.databind.ObjectMapper json;
 public MobileApplicationService(JdbcClient db,SystemAddressService addresses,tools.jackson.databind.ObjectMapper json){
  this.db=db;this.addresses=addresses;this.json=json;
 }
 static final String ADMIN="EXISTS(SELECT 1 FROM user_role ur JOIN app_role role ON role.code=ur.role_code AND role.enabled WHERE ur.username=:u AND ur.role_code='ADMIN')";
 static final String POSITIONS="SELECT up.position_id FROM user_position up JOIN app_position pos ON pos.id=up.position_id JOIN org_unit org ON org.id=pos.org_id WHERE up.username=:u AND pos.enabled AND pos.deleted_at IS NULL AND org.enabled AND org.deleted_at IS NULL";
 static final String MEMBER="("+ADMIN+" OR a.desk->>'employee'='true' OR EXISTS(SELECT 1 FROM ("+POSITIONS+") membership WHERE jsonb_exists(a.desk->'positions',membership.position_id)))";
 public static String portalGuard(){
  String binding=" FROM mobile_application a WHERE a.mode='WORKBENCH' AND (a.portal_id=p.id OR jsonb_exists(a.desk->'portalAliases',p.id::text))";
  return "(NOT EXISTS(SELECT 1"+binding+") OR EXISTS(SELECT 1"+binding+" AND a.enabled AND a.deleted_at IS NULL AND a.availability='AVAILABLE' AND a.menu_id IN (:deskMenus) AND "+MEMBER+"))";
 }
 private static Map<String,AccessPolicy.Resource> menuIndex(List<AccessPolicy.Resource> menus){
  var index=new HashMap<String,AccessPolicy.Resource>();
  for(var menu:menus)index.put(menu.id(),menu);
  return index;
 }
 public static boolean descendant(List<AccessPolicy.Resource> menus,String id,String root){
  return descendant(menuIndex(menus),id,root);
 }
 private static boolean descendant(Map<String,AccessPolicy.Resource> index,String id,String root){
  var seen=new HashSet<String>();
  while(id!=null && seen.add(id)){
   if(id.equals(root))return true;
   var menu=index.get(id);
   id=menu==null?null:menu.parentId();
  }
  return false;
 }
 public List<Map<String,Object>> available(String actor,Set<String> grants,List<AccessPolicy.Resource> menus){
  var index=menuIndex(menus);
  var entriesByAncestor=new HashMap<String,List<AccessPolicy.Resource>>();
  menus.stream().filter(m->m.path()!=null && visible(index,m))
    .sorted(Comparator.comparingInt(AccessPolicy.Resource::sortOrder).thenComparing(AccessPolicy.Resource::id))
    .forEach(entry->{
      for(var menu=entry;menu!=null;menu=index.get(menu.parentId())){
        entriesByAncestor.computeIfAbsent(menu.id(),k->new ArrayList<>()).add(entry);
      }
    });
  var visiblePortals=grants.contains("portals:read")?new HashSet<>(db.sql("SELECT p.id FROM portal_template p WHERE p.enabled AND p.deleted_at IS NULL AND p.published_version IS NOT NULL AND (p.is_default OR "+audienceSql("p.audience",":u")+")").param("u",actor).query(UUID.class).list()):Set.<UUID>of();
  var result=new ArrayList<Map<String,Object>>();
  var configurations=db.sql("""
    WITH actor_positions AS (
      SELECT up.position_id,up.is_primary
      FROM user_position up JOIN app_position p ON p.id=up.position_id JOIN org_unit o ON o.id=p.org_id
      WHERE up.username=:u AND p.enabled AND p.deleted_at IS NULL AND o.enabled AND o.deleted_at IS NULL
    )
    SELECT a.*, matched.position_id IS NOT NULL AS position_match, coalesce(matched.is_primary,false) AS primary_match,
      coalesce(a.desk->>'employee','false')='true' AS employee,
      coalesce(profile->>'todoLabel',a.desk->>'todoLabel','岗位待办') AS todo_label,
      coalesce(profile->'widgets',a.desk->'widgets','[]'::jsonb)::text AS todo_widgets,
      a.desk->>'categoryId' AS category_id,
    """+ADMIN+"""
      AS administrator
    FROM mobile_application a JOIN access_resource module ON module.id=a.menu_id
    LEFT JOIN LATERAL (
      SELECT p.* FROM actor_positions p
      JOIN jsonb_array_elements_text(a.desk->'positions') WITH ORDINALITY bound(id,priority) ON bound.id=p.position_id
      ORDER BY p.is_primary DESC,bound.priority LIMIT 1
    ) matched ON true
    LEFT JOIN LATERAL jsonb_array_elements(a.desk->'positionTodos') profile ON profile->>'positionId'=matched.position_id
    WHERE a.deleted_at IS NULL AND module.enabled AND module.deleted_at IS NULL AND module.display_area NOT IN ('HIDDEN','HEADER')
    ORDER BY a.sort_order,a.id
    """).param("u",actor).query().listOfRows();
  var configuredRoots=new HashSet<String>();
  for(var c:configurations){String root=(String)c.get("menu_id");configuredRoots.add(root);if(!Boolean.TRUE.equals(c.get("enabled")))continue;
   boolean rootGranted=index.containsKey(root)&&grants.contains(root);
   var children=entriesByAncestor.getOrDefault(root,List.of());
   boolean direct=c.get("mode").equals("DIRECT");var target=children.stream().filter(m->m.id().equals(c.get("target_menu_id"))).findFirst();if(direct&&(!rootGranted||target.isEmpty()))continue;
   if(!direct && !Boolean.TRUE.equals(c.get("administrator")) && !Boolean.TRUE.equals(c.get("employee"))
      && !Boolean.TRUE.equals(c.get("position_match")))continue;
   var app=new LinkedHashMap<String,Object>();app.put("primaryPosition",Boolean.TRUE.equals(c.get("primary_match")));app.put("positionMatch",Boolean.TRUE.equals(c.get("position_match")));app.put("employee",Boolean.TRUE.equals(c.get("employee")));app.put("todoLabel",c.get("todo_label"));if(!direct)app.put("todoWidgets",json.readValue((String)c.get("todo_widgets"),List.class));app.put("categoryId",c.get("category_id"));app.put("id",c.get("id"));app.put("name",c.get("name"));app.put("description",c.get("description"));app.put("icon",c.get("icon"));app.put("menuId",root);app.put("mode",c.get("mode"));app.put("path","/modules/"+c.get("id"));app.put("targetPath",direct?target.get().path():"");app.put("portalId",rootGranted&&c.get("portal_id")!=null&&visiblePortals.contains(c.get("portal_id"))?c.get("portal_id"):null);app.put("availability",c.get("availability"));app.put("availabilityNote",c.get("availability_note"));app.put("sortOrder",c.get("sort_order"));result.add(app);
  }
  // Existing top-level modules remain discoverable without exposing their whole function tree.
  for(var root:menus){if(root.parentId()!=null||configuredRoots.contains(root.id())||!visible(index,root)||Set.of("menu:applications","menu:assistant",com.xinhuachao.platform.collaboration.PositionPortals.ROOT).contains(root.id()))continue;
   var children=entriesByAncestor.getOrDefault(root.id(),List.of());if(children.isEmpty())continue;
   result.add(new LinkedHashMap<>(Map.of("id",root.id(),"name",root.name(),"description",root.description(),"icon",root.icon(),"menuId",root.id(),"mode","DIRECT","path",root.path()!=null?root.path():children.getFirst().path(),"sortOrder",root.sortOrder())));
  }
  result.sort(Comparator.comparingInt(m->((Number)m.get("sortOrder")).intValue()));return result;
 }
 public static boolean visible(List<AccessPolicy.Resource> menus,AccessPolicy.Resource menu){
  return visible(menuIndex(menus),menu);
 }
 private static boolean visible(Map<String,AccessPolicy.Resource> index,AccessPolicy.Resource menu){
  var seen=new HashSet<String>();
  while(menu!=null && seen.add(menu.id())){
   if("HIDDEN".equals(menu.displayArea()) || "HEADER".equals(menu.displayArea()))return false;
   if(menu.parentId()==null)return true;
   menu=index.get(menu.parentId());
  }
  return false;
 }
 /** Applications arrive in their configured display order, which breaks ties between desks. */
 public static String homePath(List<Map<String,Object>> available,List<AccessPolicy.Resource> menus,boolean administrator){
  boolean catalog=menus.stream().anyMatch(menu->"/applications".equals(menu.path()));
  if(administrator&&catalog)return "/applications";
  String bestPath=null;
  int bestRank=Integer.MAX_VALUE;
  for(var app:available){
   if(!"WORKBENCH".equals(app.get("mode")) || "PREPARING".equals(app.get("availability")))continue;
   int rank=Boolean.TRUE.equals(app.get("primaryPosition"))?0:
       Boolean.TRUE.equals(app.get("positionMatch"))?1:Boolean.TRUE.equals(app.get("employee"))?3:2;
   if(rank<bestRank){bestRank=rank;bestPath=(String)app.get("path");}
  }
  if(bestPath!=null)return bestPath;
  return catalog?"/applications":"/no-access";
 }
 public Map<String,Object> require(String slug,String actor,Set<String> grants,List<AccessPolicy.Resource> menus){return available(actor,grants,menus).stream().filter(a->a.get("id").equals(slug)).findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.FORBIDDEN,"应用已停用或没有访问权限"));}
 public Map<String,Object> links(Map<String,Object> row){String id=(String)row.get("id");var result=new LinkedHashMap<>(row);result.put("mobileLink",addresses.url("mobile","/modules/"+id));return result;}
}
