package com.xinhuachao.platform.identity;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.audit.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

@RestController public class MobileApplicationController {
 private final tools.jackson.databind.ObjectMapper json;private final JdbcClient db;private final AccessPolicy policy;private final AuditService audit;private final MobileApplicationService applications;
 public MobileApplicationController(JdbcClient db,AccessPolicy policy,AuditService audit,MobileApplicationService applications,tools.jackson.databind.ObjectMapper json){this.json=json;this.db=db;this.policy=policy;this.audit=audit;this.applications=applications;}
 public record Input(@Pattern(regexp="[a-z][a-z0-9-]{1,63}") String id,@NotBlank @Size(max=80) String name,@Size(max=300) String description,@NotBlank @Size(max=40) String icon,@NotBlank String menuId,UUID portalId,@NotNull @Pattern(regexp="WORKBENCH|DIRECT") String mode,String targetMenuId,boolean enabled,@Min(0) @Max(10000) int sortOrder,@Min(1) int version,@Pattern(regexp="AVAILABLE|PREPARING") String availability,@Size(max=200) String availabilityNote,@Valid Desk desk){}
 public record PositionTodo(@NotBlank String positionId,@NotBlank @Size(max=8) String todoLabel,
                           @NotNull @Size(max=16) List<@NotBlank String> widgets){}
 public record Desk(@NotBlank @Size(max=8) String todoLabel,UUID categoryId,@NotNull @Size(max=300) List<@NotBlank String> positions,@NotNull @Size(max=16) List<@NotBlank String> widgets, @Size(max=300) List<@NotNull @Valid PositionTodo> positionTodos){}
 @GetMapping("/api/mobile-applications/{id}") public Map<String,Object> runtime(@PathVariable String id,Authentication auth){var grants=policy.permissions(auth.getName());var menus=policy.menus(grants);var app=new LinkedHashMap<>(applications.require(id,auth.getName(),grants,menus));app.put("menus",menus.stream().filter(m->MobileApplicationService.descendant(menus,m.id(),(String)app.get("menuId"))&&MobileApplicationService.visible(menus,m)).toList());return app;}
 @GetMapping("/api/admin/mobile-applications") @PreAuthorize("hasAuthority('applications:manage')") public Map<String,Object> list(@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize){if(q.length()>100)throw bad("搜索内容过长");return Pages.query(db,"a.*,a.desk::text AS desk_json,m.name AS menu_name,p.name AS portal_name","FROM mobile_application a JOIN access_resource m ON m.id=a.menu_id LEFT JOIN portal_template p ON p.id=a.portal_id WHERE a.deleted_at IS NULL AND (:q='' OR strpos(lower(a.name||' '||a.description),lower(:q))>0)","a.sort_order,a.id",Map.of("q",q.trim()),page,pageSize);}
 @GetMapping("/api/admin/mobile-applications/options") @PreAuthorize("hasAuthority('applications:manage')") public Map<String,Object> options(){return Map.of("menus",policy.menuResources(),"positions",db.sql("SELECT p.id,o.name||' · '||p.name AS name FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.enabled AND o.enabled AND p.deleted_at IS NULL ORDER BY o.name,p.name").query().listOfRows(),"categories",db.sql("SELECT id,name FROM engine_category WHERE kind='flows' ORDER BY name,id").query().listOfRows(),"widgets",db.sql("SELECT p.id AS portal_id,w->>'id' AS id,w->>'title' AS name FROM portal_template p JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version CROSS JOIN LATERAL jsonb_array_elements(r.configuration->'widgets') w WHERE w->>'type' IN ('records','crmRecords') AND p.enabled AND p.deleted_at IS NULL").query().listOfRows(),"portals",db.sql("SELECT id,name FROM portal_template WHERE deleted_at IS NULL AND enabled AND published_version IS NOT NULL ORDER BY name").query().listOfRows());}
 @GetMapping("/api/admin/mobile-applications/{id}") @PreAuthorize("hasAuthority('applications:manage')") public Map<String,Object> detail(@PathVariable String id){return applications.links(one(id));}
 @PostMapping("/api/admin/mobile-applications") @Transactional @PreAuthorize("hasAuthority('applications:manage')") public Map<String,Object> create(@Valid @RequestBody Input in,Authentication auth){write(auth);validate(in);if(in.id()==null||db.sql("SELECT count(*) FROM mobile_application WHERE id=:id").param("id",in.id()).query(Long.class).single()>0)throw bad("应用标识已使用");db.sql("INSERT INTO mobile_application(id,name,description,icon,menu_id,portal_id,mode,target_menu_id,enabled,sort_order,updated_by,availability,availability_note) VALUES(:id,:n,:d,:i,:m,:p,:mode,:t,:e,:s,:u,:av,:an)").params(params(in,auth)).update();saveDesk(in);event(in.id(),"create",1);return detail(in.id());}
 @PutMapping("/api/admin/mobile-applications/{id}") @Transactional @PreAuthorize("hasAuthority('applications:manage')") public Map<String,Object> save(@PathVariable String id,@Valid @RequestBody Input in,Authentication auth){write(auth);if(!id.equals(in.id()))throw bad("应用标识不可更改");var old=one(id);version(old,in.version());validate(in);db.sql("UPDATE mobile_application SET name=:n,description=:d,icon=:i,menu_id=:m,portal_id=:p,mode=:mode,target_menu_id=:t,enabled=:e,sort_order=:s,availability=:av,availability_note=:an,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").params(params(in,auth)).update();saveDesk(in);event(id,"save",in.version()+1);return detail(id);}
 @DeleteMapping("/api/admin/mobile-applications/{id}") @Transactional @PreAuthorize("hasAuthority('applications:manage')") public Map<String,Object> remove(@PathVariable String id,@RequestParam int version,Authentication auth){write(auth);version(one(id),version);if(db.sql("SELECT count(*) FROM feishu_application WHERE mobile_application_id=:id AND deleted_at IS NULL").param("id",id).query(Long.class).single()>0)throw bad("请先解除飞书应用关联");db.sql("UPDATE mobile_application SET enabled=false,deleted_at=now(),version=version+1 WHERE id=:id").param("id",id).update();event(id,"delete",version+1);return Map.of("deleted",true);}
 private void saveDesk(Input in){
  var desk=in.desk();if(desk==null)return;
  for(var id:new HashSet<>(desk.positions()))if(!db.sql("SELECT EXISTS(SELECT 1 FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.id=:id AND p.enabled AND o.enabled AND p.deleted_at IS NULL)").param("id",id).query(Boolean.class).single())throw bad("岗位已失效，请重新选择");
  if(desk.categoryId()!=null&&!db.sql("SELECT EXISTS(SELECT 1 FROM engine_category WHERE kind='flows' AND id=:id)").param("id",desk.categoryId()).query(Boolean.class).single())throw bad("流程分类无效");
  // Older clients can change the other desk settings without dropping per-position rules.
  var profiles=desk.positionTodos();
  if(profiles==null){
   String old=db.sql("SELECT coalesce(desk->'positionTodos','[]'::jsonb)::text FROM mobile_application WHERE id=:id")
      .param("id",in.id()).query(String.class).single();
   profiles=Arrays.stream(json.readValue(old,PositionTodo[].class)).filter(rule->desk.positions().contains(rule.positionId())).toList();
  }
  var seen=new HashSet<String>();
  var widgets=new HashSet<>(desk.widgets());
  for(var rule:profiles){
   if(!desk.positions().contains(rule.positionId()) || !seen.add(rule.positionId()))throw bad("岗位待办规则需要选择本应用的岗位，每个岗位只能配置一次");
   widgets.addAll(rule.widgets());
  }
  if(!widgets.isEmpty()){
   var ids=db.sql("SELECT w->>'id' FROM portal_template p JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version CROSS JOIN LATERAL jsonb_array_elements(r.configuration->'widgets') w WHERE p.id=:p AND w->>'type' IN ('records','crmRecords')").param("p",in.portalId()).query(String.class).list();
   if(!ids.containsAll(widgets))throw bad("请选择当前门户已发布的业务组件");
  }
  var config=new Desk(desk.todoLabel(),desk.categoryId(),desk.positions(),desk.widgets(),profiles);
  db.sql("UPDATE mobile_application SET desk=desk||CAST(:config AS jsonb) WHERE id=:id").param("config",json.writeValueAsString(config)).param("id",in.id()).update();
 }
 private void validate(Input in){if(!PortalPages.ICONS.contains(in.icon()))throw bad("请选择图标库中的图标");var menus=policy.menuResources();if(menus.stream().noneMatch(m->m.id().equals(in.menuId())&&m.parentId()==null&&m.enabled()))throw bad("请选择有效的一级业务模块");if(in.portalId()!=null&&db.sql("SELECT count(*) FROM portal_template WHERE id=:id AND deleted_at IS NULL AND enabled AND published_version IS NOT NULL").param("id",in.portalId()).query(Long.class).single()==0)throw bad("请选择已发布门户");if("DIRECT".equals(in.mode())&&menus.stream().noneMatch(m->m.id().equals(in.targetMenuId())&&m.path()!=null&&m.enabled()&&MobileApplicationService.descendant(menus,m.id(),in.menuId())))throw bad("直接打开页面必须属于当前模块");}
 private Map<String,Object> params(Input in,Authentication a){var p=new HashMap<String,Object>();p.put("id",in.id());p.put("n",in.name().trim());p.put("d",Objects.toString(in.description(),""));p.put("i",in.icon());p.put("m",in.menuId());p.put("p",in.portalId());p.put("mode",in.mode());p.put("t",in.targetMenuId());p.put("e",in.enabled());p.put("s",in.sortOrder());p.put("u",a.getName());p.put("av",Objects.toString(in.availability(),"AVAILABLE"));p.put("an",Objects.toString(in.availabilityNote(),""));return p;}
 private Map<String,Object> one(String id){return db.sql("SELECT *,desk::text AS desk_json FROM mobile_application WHERE id=:id AND deleted_at IS NULL").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));}
 private void write(Authentication a){policy.lockChanges();if(!policy.permissions(a.getName()).contains("applications:manage"))throw new ResponseStatusException(HttpStatus.FORBIDDEN);}
 private void version(Map<String,Object> row,int v){if(((Number)row.get("version")).intValue()!=v)throw new ResponseStatusException(HttpStatus.CONFLICT,"应用配置已变更，请刷新");}
 private void event(String id,String verb,int version){audit.record(AuditCatalog.op("config","移动应用","application:"+verb,"维护移动应用工作台","application",id),id,List.of(),Map.of("version",version));}
 private static ResponseStatusException bad(String message){return new ResponseStatusException(HttpStatus.BAD_REQUEST,message);}
}
