package com.xinhuachao.platform.workflow;
import java.util.*;
import com.xinhuachao.platform.platform.EngineCategoryService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/admin/flow-designs") @PreAuthorize("hasAuthority('flows:read')")
public class FlowAdminController {
 private final FlowService s;private final EngineCategoryService categories;public FlowAdminController(FlowService s,EngineCategoryService categories){this.s=s;this.categories=categories;}
 public record Create(@Pattern(regexp="[a-z][a-z0-9_]{1,39}") @NotBlank String id,@NotBlank @Size(max=100) String name,@NotNull UUID categoryId,@NotNull Map<String,Object> definition){}
 public record Save(@NotBlank @Size(max=100) String name,@Min(1) int version,@NotNull Map<String,Object> definition){}
 public record Version(@Min(1) int version){}
 @GetMapping public List<Map<String,Object>> list(){return s.db.sql("SELECT category_id,id,name,version,published_version,updated_at FROM workflow_design WHERE deleted_at IS NULL ORDER BY updated_at DESC,id").query().listOfRows();}
 @GetMapping("/options") public Map<String,Object> options(){return Map.of(
  "users",s.db.sql("SELECT username AS id,display_name AS name FROM app_user WHERE enabled ORDER BY username").query().listOfRows(),
  "roles",s.db.sql("SELECT code AS id,name FROM app_role WHERE enabled ORDER BY code").query().listOfRows(),
  "positions",s.db.sql("SELECT p.id,p.name FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.enabled AND o.enabled ORDER BY p.id").query().listOfRows(),
  "departments",s.db.sql("SELECT id,name FROM org_unit WHERE enabled ORDER BY id").query().listOfRows(),
  "models",s.db.sql("SELECT model_id AS id,version,name FROM model_release ORDER BY name,version DESC").query().listOfRows());}
 @GetMapping("/model-schema/{id}/{version}") public Map<String,Object> modelSchema(@PathVariable String id,@PathVariable int version){return s.models.configuration(s.models.release(id,version));}
 public record ParticipantPreview(@NotNull Map<String,Object> definition,@NotBlank String nodeId,@NotBlank String applicant,UUID recordId,@NotNull Map<String,Object> data){}
 @PostMapping("/participant-preview") @Transactional
 public Map<String,Object> participantPreview(@Valid @RequestBody ParticipantPreview in,Authentication auth){
  s.policy.lockUse();s.models.require(auth.getName(),"flows:read");s.validate(in.definition(),false);var node=FlowService.configuredNodes(in.definition()).stream().filter(n->in.nodeId().equals(n.get("id"))).findFirst().orElseThrow(com.xinhuachao.platform.models.ModelService::missing);
  var data=in.data();if(in.recordId()!=null){var record=s.modelAccess.record((String)in.definition().get("modelId"),in.recordId(),auth.getName(),false,false);if(!record.get("owner").equals(in.applicant()))throw com.xinhuachao.platform.models.ModelSchema.bad("示例单据与发起人不一致");data=s.models.parse(record.get("data_json"));}
  else if(s.db.sql("SELECT count(*) FROM app_user WHERE username=:u AND enabled").param("u",in.applicant()).query(Integer.class).single()!=1)throw com.xinhuachao.platform.models.ModelSchema.bad("请选择有效发起人");
  var context=new FlowParticipants.Context(in.applicant(),null,data,s.schema(in.definition()));var result=Set.of("napplication","narchive").contains(node.get("id"))?s.people.resolveScope(node,context):s.people.resolveNode(node,context);return Map.of("users",result.users(),"evidence",result.evidence(),"fallbackUsed",result.fallbackUsed(),"blocked",result.users().isEmpty(),"previewOnly",true);
 }
 @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String id){return s.config(s.design(id,false));}
 @GetMapping("/{id}/versions") public List<Map<String,Object>> versions(@PathVariable String id){return s.db.sql("SELECT version,revision,name,published_by,published_at,reason FROM workflow_current_release WHERE workflow_id=:id ORDER BY version DESC").param("id",id).query().listOfRows();}
 @GetMapping("/{id}/versions/{version}") public Map<String,Object> release(@PathVariable String id,@PathVariable int version){var rows=s.db.sql("SELECT *,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",version).query().listOfRows();if(rows.isEmpty())throw missing();return s.config(rows.getFirst());}
 @PostMapping @Transactional @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write')")
 public Map<String,Object> create(@Valid @RequestBody Create in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:write");categories.category("flows",in.categoryId());FlowDefinition.text(in.name().trim(),100);s.validate(in.definition(),false);
  s.db.sql("INSERT INTO workflow_design(id,name,definition,updated_by,category_id) VALUES (:id,:name,CAST(:d AS jsonb),:u,:category)").param("category",in.categoryId()).param("id",in.id()).param("name",in.name().trim()).param("d",s.json.writeValueAsString(in.definition())).param("u",auth.getName()).update();
  s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES (:id,:name,'FUNCTION','workflow:start','发起本流程；仍需本人台账权限及匹配的表单版本')").param("id","flow:"+in.id()+":start").param("name",in.name().trim().substring(0,Math.min(in.name().trim().length(),75))+" · 发起审批").update();
  s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id","flow:"+in.id()+":start").update();
  for(String op:List.of("monitor","intervene")){
   s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES (:id,:name,'FUNCTION',:parent,:description)").param("id","flow:"+in.id()+":"+op).param("name",in.name().trim().substring(0,Math.min(in.name().trim().length(),70))+(op.equals("monitor")?" · 监控":" · 干预")).param("parent",op.equals("monitor")?"flows:monitor":"flow:"+in.id()+":monitor").param("description","本流程的显式监控权限；表单仍受台账权限，干预还需全局功能权限").update();
   s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id","flow:"+in.id()+":"+op).update();
  }
  s.configEvent("create",in.id(),1);return get(in.id());
 }
 @PutMapping("/{id}") @Transactional @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write')")
 public Map<String,Object> save(@PathVariable String id,@Valid @RequestBody Save in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:write");FlowDefinition.text(in.name().trim(),100);var old=s.design(id,true);if(integer(old,"version")!=in.version())throw stale();s.validate(in.definition(),false);
  s.db.sql("UPDATE workflow_design SET name=:name,definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("name",in.name().trim()).param("d",s.json.writeValueAsString(in.definition())).param("u",auth.getName()).update();s.configEvent("save",id,in.version()+1);return get(id);
 }
 @PostMapping("/{id}/validate") public Map<String,Object> check(@PathVariable String id,@RequestParam(required=false) Integer targetVersion,Authentication auth){var old=targetVersion==null?s.design(id,false):FlowDesignPreviewController.load(s,id,"version:"+targetVersion);s.validate(s.models.parse(old.get("definition_json")),true);return Map.of("valid",true,"version",old.get("version"),"readiness",new FlowReadiness(s).inspect(s.models.parse(old.get("definition_json")),auth.getName(),true));}
 @PostMapping("/{id}/publish") @Transactional @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:publish')")
 public Map<String,Object> publish(@PathVariable String id,@Valid @RequestBody Version in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:publish");var old=s.design(id,true);if(integer(old,"version")!=in.version())throw stale();var d=s.models.parse(old.get("definition_json"));s.validate(d,true);int v=s.db.sql("SELECT coalesce(max(version),0)+1 FROM workflow_release WHERE workflow_id=:id").param("id",id).query(Integer.class).single();
  String key="configured_"+id;var deployment=s.repository.createDeployment().name((String)old.get("name")).addBpmnModel(key+".bpmn20.xml",FlowDefinition.bpmn(key,(String)old.get("name"),d)).deploy();
  var process=s.repository.createProcessDefinitionQuery().deploymentId(deployment.getId()).singleResult();
  s.db.sql("INSERT INTO workflow_release(workflow_id,version,name,definition,process_definition_id,published_by) VALUES (:id,:v,:name,CAST(:d AS jsonb),:process,:u)").param("id",id).param("v",v).param("name",old.get("name")).param("d",old.get("definition_json")).param("process",process.getId()).param("u",auth.getName()).update();
  s.db.sql("UPDATE workflow_design SET published_version=:v,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("v",v).param("u",auth.getName()).update();s.configEvent("publish",id,v);return get(id);
 }
 public record NewVersion(@Min(1) int version,@Min(1) int sourceVersion,@Min(1) int activeVersion){}
 @PostMapping("/{id}/new-version") @Transactional @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write') and hasAuthority('flows:publish')")
 public Map<String,Object> newVersion(@PathVariable String id,@Valid @RequestBody NewVersion in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:write","flows:publish");var old=s.design(id,true);
  if(integer(old,"version")!=in.version()||integer(old,"published_version")!=in.activeVersion())throw stale();
  var source=s.db.sql("SELECT name,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",in.sourceVersion()).query().listOfRows().stream().findFirst().orElseThrow(com.xinhuachao.platform.models.ModelService::missing);
  s.db.sql("UPDATE workflow_design SET name=:name,definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("name",source.get("name")).param("d",source.get("definition_json")).param("u",auth.getName()).param("id",id).update();
  return publish(id,new Version(in.version()+1),auth);
 }
 public record Activate(@Min(1) int version,@Min(1) int targetVersion,@NotBlank @Size(max=300) String reason){}
 @PostMapping("/{id}/activate") @Transactional @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:publish')")
 public Map<String,Object> activate(@PathVariable String id,@Valid @RequestBody Activate in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:publish");var old=s.design(id,true);
  if(integer(old,"version")!=in.version())throw stale();FlowDefinition.text(in.reason().trim(),300);
  var rows=s.db.sql("SELECT *,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",in.targetVersion()).query().listOfRows();
  if(rows.isEmpty())throw missing();var target=rows.getFirst();s.validate(s.models.parse(target.get("definition_json")),true);
  var process=s.repository.createProcessDefinitionQuery().processDefinitionId((String)target.get("process_definition_id")).singleResult();
  if(process==null||process.isSuspended())throw com.xinhuachao.platform.models.ModelSchema.bad("目标版本的流程部署不可用");
  int previous=integer(old,"published_version");if(previous==in.targetVersion())return get(id);
  s.db.sql("UPDATE workflow_design SET published_version=:v,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id").param("id",id).param("v",in.targetVersion()).param("u",auth.getName()).update();
  s.audit.record(com.xinhuachao.platform.audit.AuditCatalog.op("config","流程管理","flow:activate","切换流程活动版本","workflow",id),"新申请使用活动版本",List.of(),Map.of("fromVersion",previous,"toVersion",in.targetVersion(),"reason",in.reason().trim(),"runningInstancesUnchanged",true));
  return get(id);
 }

}
