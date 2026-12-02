package com.xinhuachao.platform.models;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;
import static com.xinhuachao.platform.models.ModelService.*;

@org.springframework.transaction.annotation.Transactional(readOnly=true)
@RestController
@RequestMapping("/api/models")
@PreAuthorize("hasAuthority('records:read')")
public class ModelRecordController {
    private final LedgerConfiguration ledger;private final ModelService s;private final ModelAccessService access;private final ModelValueService values;private final ModelQueryService queries;private final com.xinhuachao.platform.workflow.FlowService flows;
    public ModelRecordController(LedgerConfiguration ledger,ModelService service,ModelAccessService access,ModelValueService values,ModelQueryService queries,com.xinhuachao.platform.workflow.FlowService flows){this.ledger=ledger;this.flows=flows;s=service;this.access=access;this.values=values;this.queries=queries;}
    public record Create(@Min(1) int schemaVersion,@NotNull UUID requestId,@NotNull Map<String,Object> data,Boolean draft,@Valid WorkflowForm workflow) {}
    public record Edit(@Min(1) int version,@NotNull Map<String,Object> data,Boolean draft,@Valid WorkflowForm workflow) {}
    public record WorkflowForm(@NotBlank String id,@Min(1) int version,@Min(0) int revision) {}
    public record Version(@Min(1) int version) {}
    private void allow(String id,String username,String action){s.require(username,"records:read",s.permission(id,"read"));if(!action.equals("read"))s.require(username,"records:write",s.permission(id,action));}
    @GetMapping public List<Map<String,Object>> list(Authentication auth){
        var permissions=s.policy.permissions(auth.getName());return s.db.sql("SELECT m.id,r.name,r.description,r.version FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.deleted_at IS NULL ORDER BY r.name,m.id")
            .query().listOfRows().stream().filter(r->permissions.contains(s.permission((String)r.get("id"),"read"))).toList();
    }
    @GetMapping("/{id}") public Map<String,Object> definition(@PathVariable String id,Authentication auth){allow(id,auth.getName(),"read");var m=s.model(id,false);var out=s.configuration(s.release(id,integer(m,"published_version")));out.put("schema",access.schema(id,auth.getName(),ledger.apply(id,integer(m,"published_version"),ModelSchema.cast(out.get("schema")))));return out;}
    @GetMapping("/{id}/records") public Map<String,Object> records(@PathVariable String id,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="{}") String filters,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="false") boolean archived,Authentication auth){return queries.query(id,auth.getName(),q,filters,page,pageSize,archived,false);}
    @GetMapping("/{id}/export") @PreAuthorize("hasAuthority('records:export')") public org.springframework.http.ResponseEntity<String> export(@PathVariable String id,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="{}") String filters,@RequestParam(defaultValue="false") boolean archived,Authentication auth){
      var result=queries.query(id,auth.getName(),q,filters,1,5000,archived,true);var columns=(List<?>)result.get("columns");var csv=new StringBuilder("\ufeff编号,标题,状态");for(var c:columns)csv.append(',').append(ModelQueryService.cell(ModelSchema.cast(c).get("label")));csv.append("\r\n");
      for(var raw:(List<?>)result.get("items")){var r=ModelSchema.cast(raw);csv.append(ModelQueryService.cell(r.get("number"))).append(',').append(ModelQueryService.cell(r.get("title"))).append(',').append(ModelQueryService.cell(r.get("approval_status")));for(var c:columns)csv.append(',').append(ModelQueryService.cell(ModelSchema.cast(r.get("data")).get(ModelSchema.cast(c).get("field"))));csv.append("\r\n");}
      return org.springframework.http.ResponseEntity.ok().header("Content-Disposition","attachment; filename=records.csv").header("Cache-Control","no-store").contentType(new org.springframework.http.MediaType("text","csv",java.nio.charset.StandardCharsets.UTF_8)).body(csv.toString());
    }
    private Map<String,Object> owned(String id,UUID record,String user,boolean lock){return access.record(id,record,user,lock,lock);}
    private Map<String,Object> detail(Map<String,Object> r,String user){var out=new LinkedHashMap<>(r);out.remove("data_json");String model=(String)r.get("model_id");out.put("data",access.visible(model,user,s.parse(r.get("data_json"))));var release=s.release(model,integer(r,"schema_version"));var schema=access.schema(model,user,s.parse(release.get("schema_json")));if(schema.get("presentation") instanceof Map<?,?>)schema=FormPresentation.render(schema,ModelSchema.cast(schema.get("presentation")),ModelSchema.cast(out.get("data")),Map.of());out.put("schema",schema);var visibleKeys=ModelSchema.fields(schema).stream().map(f->f.get("key")).toList();ModelSchema.cast(out.get("data")).keySet().removeIf(k->!visibleKeys.contains(k));out.put("modelName",release.get("name"));boolean editable=false;try{access.record(model,(UUID)r.get("id"),user,true,false);editable=true;}catch(org.springframework.web.server.ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;}boolean locked=ModelConstraints.locked(s.parse(release.get("schema_json")),s.parse(r.get("data_json")));out.put("locked",locked);out.put("can_edit",editable&&!locked&&!Boolean.TRUE.equals(r.get("archived"))&&Set.of("DRAFT","RETURNED","WITHDRAWN").contains(r.get("approval_status")));boolean archivable=false;try{access.record(model,(UUID)r.get("id"),user,"delete",false);archivable=true;}catch(org.springframework.web.server.ResponseStatusException e){if(e.getStatusCode().value()!=403&&e.getStatusCode().value()!=404)throw e;}out.put("can_archive",archivable&&!locked&&!Boolean.TRUE.equals(r.get("archived"))&&!Set.of("PENDING","RETURNED").contains(r.get("approval_status")));return out;}
    @GetMapping("/{id}/records/{record}") public Map<String,Object> get(@PathVariable String id,@PathVariable UUID record,Authentication auth){allow(id,auth.getName(),"read");return detail(owned(id,record,auth.getName(),false),auth.getName());}
    @GetMapping("/{id}/records/{record}/print") public Map<String,Object> print(@PathVariable String id,@PathVariable UUID record,Authentication auth){return get(id,record,auth);}
    @PostMapping("/{id}/records") @Transactional public Map<String,Object> create(@PathVariable String id,@Valid @RequestBody Create input,Authentication auth){
        s.policy.lockUse();allow(id,auth.getName(),"create");s.lockModel(id);s.policy.lockCommand("record:"+id+":"+auth.getName()+":"+input.requestId());var m=s.model(id,false);
        var existing=s.db.sql("SELECT *,data::text AS data_json FROM model_record WHERE model_id=:id AND owner=:u AND request_key=:key").param("id",id).param("u",auth.getName()).param("key",input.requestId()).query().listOfRows();
        if(!existing.isEmpty()){
            var r=existing.getFirst();var normalized=normalizeWrite(writeSchema(id,integer(r,"schema_version"),input.workflow(),auth.getName()),input.data(),s.parse(r.get("data_json")),auth.getName(),Boolean.TRUE.equals(input.draft()));
            boolean same=s.db.sql("SELECT data=CAST(:data AS jsonb) FROM model_record WHERE id=:id").param("data",s.json.writeValueAsString(normalized)).param("id",r.get("id")).query(Boolean.class).single();
            if(integer(r,"schema_version")!=input.schemaVersion()||!same)throw stale();AuditContext.current().details.put("idempotentReplay",true);return formDetail(r,auth.getName(),writeSchema(id,integer(r,"schema_version"),input.workflow(),auth.getName()),input.workflow());
        }
        if(input.workflow()==null&&input.schemaVersion()!=integer(m,"published_version"))throw stale();var schema=writeSchema(id,input.schemaVersion(),input.workflow(),auth.getName());var record=UUID.randomUUID();try(var trace=s.trace.open(record,null,auth.getName(),"napplication","申请填写",null,"SAVE",schema,FormTrace.modes(schema))){var data=normalizeWrite(schema,access.merge(id,auth.getName(),input.data(),Map.of()),Map.of(),auth.getName(),Boolean.TRUE.equals(input.draft()));access.validateNormalized(id,auth.getName(),schema,data,Map.of());
        s.db.sql("INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key) VALUES (:record,:id,:v,:u,(SELECT org_id FROM app_user WHERE username=:u),CAST(:data AS jsonb),:key)")
            .param("record",record).param("id",id).param("v",input.schemaVersion()).param("u",auth.getName()).param("data",s.json.writeValueAsString(data)).param("key",input.requestId()).update();
        values.attach(record,schema,data);trackDraft(record,input.workflow());recordAudit("create",id,record,0,1,input.schemaVersion(),List.of());return formDetail(owned(id,record,auth.getName(),false),auth.getName(),schema,input.workflow());}
    }
    @PutMapping("/{id}/records/{record}") @Transactional public Map<String,Object> edit(@PathVariable String id,@PathVariable UUID record,@Valid @RequestBody Edit input,Authentication auth){
        s.policy.lockUse();allow(id,auth.getName(),"edit");var snapshot=owned(id,record,auth.getName(),false);values.sources.lock(s.parse(s.release(id,integer(snapshot,"schema_version")).get("schema_json")),input.data(),s.parse(snapshot.get("data_json")));var r=owned(id,record,auth.getName(),true);
        if(!Set.of("DRAFT","RETURNED","WITHDRAWN").contains(r.get("approval_status")))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.CONFLICT,"审批中或已通过的记录不可直接编辑");
        if(integer(r,"version")!=input.version()||Boolean.TRUE.equals(r.get("archived")))throw stale();
        int v=integer(r,"schema_version");var previous=s.parse(r.get("data_json"));var schema=writeSchema(id,v,input.workflow(),auth.getName());try(var trace=s.trace.open(record,null,auth.getName(),"napplication","申请修改",null,"SAVE",schema,FormTrace.modes(schema))){var data=normalizeWrite(schema,access.merge(id,auth.getName(),input.data(),previous),previous,auth.getName(),Boolean.TRUE.equals(input.draft()));
        access.validateNormalized(id,auth.getName(),schema,data,previous);var differences=data.keySet().stream().filter(k->!Objects.equals(s.json.writeValueAsString(data.get(k)),s.json.writeValueAsString(previous.get(k))))
            .map(k->change(k,k,previous.get(k)==null?null:"旧值已隐藏",data.get(k)==null?null:"新值已隐藏")).toList();
        s.db.sql("UPDATE model_record SET data=CAST(:data AS jsonb),version=version+1,updated_at=now() WHERE id=:record").param("data",s.json.writeValueAsString(data)).param("record",record).update();
        values.attach(record,schema,data);trackDraft(record,input.workflow());recordAudit("edit",id,record,input.version(),input.version()+1,v,differences);return formDetail(owned(id,record,auth.getName(),false),auth.getName(),schema,input.workflow());}
    }
    @PostMapping("/{id}/records/{record}/archive") @Transactional public Map<String,Object> archive(@PathVariable String id,@PathVariable UUID record,@Valid @RequestBody Version input,Authentication auth){
        s.policy.lockChanges();allow(id,auth.getName(),"delete");var r=access.record(id,record,auth.getName(),"delete",true);
        if(Set.of("PENDING","RETURNED").contains(r.get("approval_status")))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.CONFLICT,"未完成的审批记录不可归档");
        if(integer(r,"version")!=input.version()||Boolean.TRUE.equals(r.get("archived")))throw stale();
        if(s.db.sql("SELECT EXISTS(SELECT 1 FROM model_record_reference x JOIN model_record r ON r.id=x.record_id WHERE x.model_target=:id AND NOT r.archived AND r.id<>:id)").param("id",record).query(Boolean.class).single())throw ModelSchema.bad("存在未归档的关联记录，不能归档当前记录");
        try(var trace=s.trace.open(record,null,auth.getName(),"record","台账归档",null,"ARCHIVE",s.parse(s.release(id,integer(r,"schema_version")).get("schema_json")),Map.of())){s.db.sql("UPDATE model_record SET archived=true,version=version+1,updated_at=now() WHERE id=:record").param("record",record).update();
        recordAudit("archive",id,record,input.version(),input.version()+1,integer(r,"schema_version"),List.of(change("archived","归档状态",false,true)));return Map.of("archived",true);}
    }
    @GetMapping("/{id}/records/{record}/history") public List<Map<String,Object>> history(@PathVariable String id,@PathVariable UUID record,Authentication auth){
        allow(id,auth.getName(),"read");owned(id,record,auth.getName(),false);
        return s.db.sql("SELECT id,actor_name,action,summary,created_at FROM audit_event WHERE object_type='model-record' AND resource_id=:id AND stage='BUSINESS' ORDER BY id").param("id",record.toString()).query().listOfRows();
    }
    @GetMapping("/{id}/records/{record}/history/page") public Map<String,Object> historyPage(@PathVariable String id,@PathVariable UUID record,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){allow(id,auth.getName(),"read");owned(id,record,auth.getName(),false);return com.xinhuachao.platform.common.Pages.query(s.db,"id,actor_name,action,summary,created_at","FROM audit_event WHERE object_type='model-record' AND resource_id=:id AND stage='BUSINESS'","id DESC",Map.of("id",record.toString()),page,pageSize);}
    private Map<String,Object> writeSchema(String model,int version,WorkflowForm workflow,String actor){return workflow==null?s.parse(s.release(model,version).get("schema_json")):flows.applicationWriteSchema(model,version,workflow.id(),workflow.version(),workflow.revision(),actor);}
    private Map<String,Object> normalizeWrite(Map<String,Object> schema,Map<String,Object> input,Map<String,Object> previous,String actor,boolean draft){
        var result=values.normalize(schema,input,previous,actor,draft);
        for(var f:ModelSchema.fields(schema))if(!f.containsKey("calculation")&&(Boolean.TRUE.equals(f.get("readOnly"))||Boolean.TRUE.equals(f.get("hidden")))&&(!ModelSchema.equivalent(input.get(f.get("key")),previous.get(f.get("key")))||!ModelSchema.equivalent(result.get(f.get("key")),previous.get(f.get("key")))))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN,"申请节点包含不可编辑字段");
        return result;
    }
    private Map<String,Object> formDetail(Map<String,Object> record,String actor,Map<String,Object> schema,WorkflowForm workflow){
        var out=detail(record,actor);if(workflow==null)return out;String model=(String)record.get("model_id");var data=access.visible(model,actor,s.parse(record.get("data_json")));schema=access.schema(model,actor,schema);var modes=new HashMap<String,String>();for(var f:ModelSchema.fields(schema))if(Boolean.TRUE.equals(f.get("hidden")))modes.put((String)f.get("key"),"HIDDEN");schema=FormPresentation.render(schema,schema.get("presentation") instanceof Map<?,?>?ModelSchema.cast(schema.get("presentation")):Map.of(),data,modes);var keys=ModelSchema.fields(schema).stream().map(f->f.get("key")).toList();data.keySet().removeIf(k->!keys.contains(k));out.put("data",data);out.put("schema",schema);return out;
    }
    private void trackDraft(UUID record,WorkflowForm workflow){if(workflow==null)return;s.db.sql("INSERT INTO workflow_form_draft(record_id,workflow_id,workflow_version,workflow_revision) VALUES (:record,:flow,:v,:r) ON CONFLICT(record_id) DO UPDATE SET workflow_id=EXCLUDED.workflow_id,workflow_version=EXCLUDED.workflow_version,workflow_revision=EXCLUDED.workflow_revision,updated_at=now()") .param("record",record).param("flow",workflow.id()).param("v",workflow.version()).param("r",workflow.revision()).update();}
    private void recordAudit(String action,String id,UUID record,int before,int after,int schema,List<AuditService.Change> fields){
        var changes=new ArrayList<>(fields);changes.add(change("version","记录版本",before,after));
        s.audit.record(op("business","业务台账","record:"+action,switch(action){case "create"->"新增业务记录";case "edit"->"修改业务记录";default->"归档业务记录";},"model-record",record.toString()),"业务台账记录",changes,Map.of("modelId",id,"schemaVersion",schema,"scope","CURRENT_POLICY","fieldValuesOmitted",true));
    }
}
