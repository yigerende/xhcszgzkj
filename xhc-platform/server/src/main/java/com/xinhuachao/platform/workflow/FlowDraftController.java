package com.xinhuachao.platform.workflow;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/flows/drafts")
@PreAuthorize("hasAuthority('workflow:start') and hasAuthority('records:read')")
@Transactional(readOnly=true)
public class FlowDraftController {
 private final FlowService s;
 public FlowDraftController(FlowService s){this.s=s;}
 @GetMapping public Map<String,Object> list(Authentication auth,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q,@RequestParam(required=false) UUID categoryId){
  Pages.validate(page,pageSize);var grants=s.policy.permissions(auth.getName());var startable=s.startableDesigns(auth.getName());
  var params=new HashMap<String,Object>();params.put("actor",auth.getName());params.put("grants",s.json.writeValueAsString(grants));params.put("startable",s.json.writeValueAsString(startable));
  String from="""
   FROM workflow_form_draft d JOIN model_record r ON r.id=d.record_id
   JOIN workflow_design w ON w.id=d.workflow_id AND w.deleted_at IS NULL
   JOIN business_model m ON m.id=r.model_id AND m.deleted_at IS NULL
   WHERE r.owner=:actor AND r.approval_status='DRAFT' AND NOT r.archived
   AND jsonb_exists(CAST(:startable AS jsonb),w.id)
   AND jsonb_exists(CAST(:grants AS jsonb),'records:write')
   AND jsonb_exists(CAST(:grants AS jsonb),'model:'||r.model_id||':read')
   AND jsonb_exists(CAST(:grants AS jsonb),'model:'||r.model_id||':edit')
   AND jsonb_exists(CAST(:grants AS jsonb),'model:'||r.model_id||':create')
   """;
  if(q.length()>100)throw ModelSchema.bad("搜索内容过长");
  if(!q.isBlank()){params.put("q",q.trim());from+=" AND (strpos(lower(w.name),lower(:q))>0 OR r.number::text=:q)";}
  if(categoryId!=null){params.put("category",categoryId);from+=" AND w.category_id IN (WITH RECURSIVE tree AS (SELECT id FROM engine_category WHERE id=:category AND kind='flows' UNION SELECT c.id FROM engine_category c JOIN tree p ON c.parent_id=p.id AND c.kind='flows') SELECT id FROM tree)";}
  return Pages.query(s.db,"d.record_id,d.workflow_id,d.workflow_version,d.workflow_revision,w.name,r.number,r.updated_at",from,"r.updated_at DESC,r.id",params,page,pageSize);
 }
 @GetMapping("/{id}") public Map<String,Object> resume(@PathVariable UUID id,Authentication auth){
  s.policy.lockUse();var stored=s.db.sql("SELECT d.*,r.model_id,r.schema_version,r.owner,r.approval_status,r.archived FROM workflow_form_draft d JOIN model_record r ON r.id=d.record_id WHERE r.id=:id AND r.owner=:actor AND r.approval_status='DRAFT' AND NOT r.archived").param("id",id).param("actor",auth.getName()).query().listOfRows();
  if(stored.isEmpty())throw missing();var draft=stored.getFirst();String flow=(String)draft.get("workflow_id"),model=(String)draft.get("model_id");
  var current=s.db.sql("SELECT r.* FROM workflow_current_release r JOIN workflow_design d ON d.id=r.workflow_id AND d.published_version=r.version AND d.deleted_at IS NULL WHERE d.id=:flow").param("flow",flow).query().listOfRows();
  if(current.isEmpty())throw FlowService.conflict("流程暂不可用，请联系管理员；已填写的草稿仍然保留");
  var release=current.getFirst();var schema=new LinkedHashMap<>(s.startSchema(flow,integer(release,"version"),integer(release,"revision"),auth.getName()));
  var definition=s.models.parse(s.db.sql("SELECT definition::text FROM workflow_current_release WHERE workflow_id=:flow AND version=:v").param("flow",flow).param("v",release.get("version")).query(String.class).single());
  schema.put("workflowOpinion",FlowOpinions.settings(definition.get("application") instanceof Map<?,?> m?ModelSchema.cast(m):null));
  if(!model.equals(definition.get("modelId"))||integer(draft,"schema_version")!=((Number)definition.get("modelVersion")).intValue())throw FlowService.conflict("流程绑定表单已变更，请管理员核对草稿版本后再续填；原单据已保留");
  var rec=s.modelAccess.record(model,id,auth.getName(),true,false);var data=s.modelAccess.visible(model,auth.getName(),s.models.parse(rec.get("data_json")));var keys=ModelSchema.fields(schema).stream().map(f->f.get("key")).toList();data.keySet().removeIf(k->!keys.contains(k));
  var option=Map.of("id",flow,"name",release.get("name"),"version",release.get("version"),"revision",release.get("revision"),"model_id",model,"model_version",draft.get("schema_version"));
  var record=new LinkedHashMap<>(rec);record.remove("data");record.remove("data_json");record.put("data",data);
  return Map.of("option",option,"record",record,"definition",Map.of("id",model,"name",release.get("name"),"version",draft.get("schema_version"),"schema",schema));
 }
}
