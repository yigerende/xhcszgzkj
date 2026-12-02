package com.xinhuachao.platform.collaboration;
import java.util.*;
import java.nio.charset.StandardCharsets;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.org.PeopleController;
import com.xinhuachao.platform.org.DirectoryService;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelService.missing;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/portal/{portal}/directory/{widget}/people/{person}")
@PreAuthorize("hasAuthority('portals:read') and hasAuthority('directory:read')")
@Transactional(readOnly=true)
public class DirectoryProfileController {
 final PortalDirectoryController directory;final CollaborationSupport s;final ModelWorkspaceService workspaces;final ModelAccessService access;final PasswordEncoder encoder;
 public DirectoryProfileController(PortalDirectoryController directory,CollaborationSupport s,ModelWorkspaceService workspaces,ModelAccessService access,PasswordEncoder encoder){this.directory=directory;this.s=s;this.workspaces=workspaces;this.access=access;this.encoder=encoder;}
 Map<String,Object> config(UUID portal,String widget,String person,Authentication actor){
  s.require(actor.getName(),"portals:read","directory:read");var w=directory.widget(portal,widget,actor);if(!w.containsKey("directoryProfile"))throw missing();
  var params=directory.scopeParams(w);params.put("person",person);
  if(s.db.sql("SELECT count(*) FROM app_user u JOIN ("+PortalDirectoryController.ACTIVE+"SELECT * FROM active_org) o ON o.id=u.org_id WHERE u.username=:person AND u.enabled AND u.deleted_at IS NULL AND (:allRoots OR u.org_id IN ("+PortalDirectoryController.SCOPE+"))").params(params).query(Long.class).single()!=1)throw missing();
  return map(w.get("directoryProfile"));
 }
 String selectedView(Map<String,Object> section,String person,String actor){return person.equals(actor)&&section.get("selfView") instanceof String sv&&!sv.isBlank()?sv:(String)section.get("view");}
 Map<String,Object> definition(Map<String,Object> section,String person,String actor){
  String model=(String)section.get("model"),field=(String)section.get("personField");var d=workspaces.definition(model,selectedView(section,person,actor),actor);
  if(ModelSchema.fields(map(d.get("schema"))).stream().noneMatch(f->field.equals(f.get("key"))&&"person".equals(f.get("type")))||"HIDDEN".equals(access.fields(model,actor).get(field)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"无人员关联字段权限");return d;
 }
 boolean protectedAccount(String person){
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM user_role WHERE username=:u AND role_code='ADMIN')").param("u",person).query(Boolean.class).single())return true;
  return !Collections.disjoint(s.policy.permissions(person),Set.of("users:write","users:password-reset","permissions:write","roles:write","users:delete","portals:manage"));
 }
 @GetMapping public Map<String,Object> profile(@PathVariable UUID portal,@PathVariable String widget,@PathVariable String person,Authentication actor){
  var c=config(portal,widget,person,actor);var row=s.db.sql("SELECT u.username AS id,u.display_name AS name,u.access_version AS version,u.work_contact_version AS contact_version,u.work_contact::text AS contact_json,o.name AS department,coalesce((SELECT string_agg(p.name,'、' ORDER BY p.name) FROM user_position up JOIN app_position p ON p.id=up.position_id WHERE up.username=u.username AND p.enabled),'') AS positions FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u").param("u",person).query().singleRow();var personInfo=new LinkedHashMap<>(row);personInfo.put("contact",s.parse(personInfo.remove("contact_json")));
  var sections=new ArrayList<Map<String,Object>>();for(Object raw:list(c.getOrDefault("sections",List.of()),30)){
   var section=map(raw);try{var d=definition(section,person,actor.getName());var out=new LinkedHashMap<>(section);out.put("canCreate",Boolean.TRUE.equals(section.get("allowCreate"))&&Boolean.TRUE.equals(d.get("canCreate")));if(section.get("flowId") instanceof String flow&&!s.policy.permissions(actor.getName()).containsAll(Set.of("workflow:start","flow:"+flow+":start")))out.remove("flowId");sections.add(out);}catch(ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;}
  }
  var grants=s.policy.permissions(actor.getName());boolean operations=Boolean.TRUE.equals(c.get("accountActions"));
  return Map.of("overview",Boolean.TRUE.equals(c.get("overview")),"person",personInfo,"sections",sections,"canEditContact",operations&&grants.contains("directory:manage"),"canResetPassword",operations&&grants.contains("users:password-reset")&&!person.equals(actor.getName())&&!protectedAccount(person));
 }
 @GetMapping("/overview") public Map<String,Object> overview(@PathVariable UUID portal,@PathVariable String widget,@PathVariable String person,Authentication actor){
  var c=config(portal,widget,person,actor);if(!Boolean.TRUE.equals(c.get("overview")))throw missing();var counts=new ArrayList<Map<String,Object>>();var events=new ArrayList<Map<String,Object>>();
  for(Object raw:list(c.getOrDefault("sections",List.of()),30)){
   var section=map(raw);try{definition(section,person,actor.getName());var result=workspaces.recentRecords((String)section.get("model"),selectedView(section,person,actor.getName()),actor.getName(),"r.data->:directoryProfileField->>'id'=:directoryProfilePerson",Map.of("directoryProfileField",section.get("personField"),"directoryProfilePerson",person));
    counts.add(Map.of("id",section.get("id"),"title",section.get("title"),"total",result.get("total")));
    String date=Objects.toString(section.get("eventDateField"),"");var eventRows=result;
    if(!date.isBlank())eventRows=workspaces.timelineRecords((String)section.get("model"),selectedView(section,person,actor.getName()),actor.getName(),"r.data->:directoryProfileField->>'id'=:directoryProfilePerson",Map.of("directoryProfileField",section.get("personField"),"directoryProfilePerson",person),date);
    for(Object row:(List<?>)eventRows.get("items")){var r=map(row);String at=date.isBlank()?r.get("updated_at").toString():Objects.toString(map(r.get("data")).get(date),"");if(at.isBlank())continue;events.add(Map.of("id",r.get("id"),"model",section.get("model"),"section",section.get("title"),"title",r.get("title"),"updatedAt",r.get("updated_at").toString(),"eventAt",at,"timeKind",date.isBlank()?"UPDATED":"BUSINESS","number",r.get("number")));}
   }catch(ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;}
  }
  events.sort(Comparator.comparing((Map<String,Object> e)->e.get("eventAt").toString()).reversed());var unique=new LinkedHashMap<String,Map<String,Object>>();for(var e:events)unique.putIfAbsent(e.get("model")+":"+e.get("id"),e);
  return Map.of("sections",counts,"recent",unique.values().stream().limit(10).toList(),"note","按配置的业务日期或更新时间排列最近十条记录；时间类型单独标注，查看原单据确认。");
 }
 @GetMapping("/sections/{section}") public Map<String,Object> records(@PathVariable UUID portal,@PathVariable String widget,@PathVariable String person,@PathVariable String section,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){
  var c=config(portal,widget,person,actor);var selected=list(c.getOrDefault("sections",List.of()),30).stream().map(CollaborationSupport::map).filter(x->section.equals(x.get("id"))).findFirst().orElseThrow(()->missing());var d=definition(selected,person,actor.getName());
  var result=workspaces.records((String)selected.get("model"),selectedView(selected,person,actor.getName()),actor.getName(),q,"{}",page,pageSize,"r.data->:directoryProfileField->>'id'=:directoryProfilePerson",Map.of("directoryProfileField",selected.get("personField"),"directoryProfilePerson",person));result.put("definition",d);return result;
 }
 @PutMapping("/password") @PreAuthorize("hasAuthority('users:password-reset')") @Transactional
 public Map<String,Integer> reset(@PathVariable UUID portal,@PathVariable String widget,@PathVariable String person,@Valid @RequestBody PeopleController.Reset input,Authentication actor){
  s.policy.lockChanges();s.require(actor.getName(),"users:password-reset");var c=config(portal,widget,person,actor);
  if(!Boolean.TRUE.equals(c.get("accountActions"))||person.equals(actor.getName())||protectedAccount(person))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"此账号须由授权系统管理员维护");
  if(input.password().length()<8||input.password().getBytes(StandardCharsets.UTF_8).length>72)throw bad("新密码须为 8 位以上，最多 72 个 UTF-8 字节");
  var row=s.db.sql("SELECT access_version FROM app_user WHERE username=:u FOR UPDATE").param("u",person).query().singleRow();DirectoryService.version(row,"access_version",input.version());
  s.db.sql("UPDATE app_user SET password_hash=:hash,access_version=access_version+1 WHERE username=:u").param("u",person).param("hash",encoder.encode(input.password())).update();
  s.audit.record(op("config","组织人员","user:password","人事重置普通员工密码","user",person),"重置登录凭据",List.of(),Map.of("version",input.version()+1,"credentialChanged",true,"valuesOmitted",true));return Map.of("version",input.version()+1);
 }
 @PutMapping("/contact") @PreAuthorize("hasAuthority('directory:manage')") @Transactional
 public Map<String,Integer> contact(@PathVariable UUID portal,@PathVariable String widget,@PathVariable String person,@Valid @RequestBody PeopleController.WorkContact input,Authentication actor){
  s.policy.lockChanges();s.require(actor.getName(),"directory:manage");var c=config(portal,widget,person,actor);if(!Boolean.TRUE.equals(c.get("accountActions")))throw missing();
  var row=s.db.sql("SELECT work_contact::text AS contact,work_contact_version AS version FROM app_user WHERE username=:u FOR UPDATE").param("u",person).query().singleRow();DirectoryService.version(row,"version",input.version());var data=new LinkedHashMap<>(s.parse(row.get("contact")));
  data.put("phone",input.phone().trim());data.put("email",input.email().trim());data.put("location",input.location().trim());
  if(input.mobile()!=null)data.put("mobile",input.mobile().trim());if(input.employeeNo()!=null)data.put("employeeNo",input.employeeNo().trim());if(input.jobTitle()!=null)data.put("jobTitle",input.jobTitle().trim());if(input.jobGrade()!=null)data.put("jobGrade",input.jobGrade().trim());
  s.db.sql("UPDATE app_user SET work_contact=CAST(:data AS jsonb),work_contact_version=work_contact_version+1 WHERE username=:u").param("u",person).param("data",s.json.writeValueAsString(data)).update();
  s.audit.record(op("config","组织人员","user:work-contact","维护公开工作资料","user",person),"工作资料",List.of(),Map.of("version",input.version()+1,"valuesOmitted",true));return Map.of("version",input.version()+1);
 }
}
