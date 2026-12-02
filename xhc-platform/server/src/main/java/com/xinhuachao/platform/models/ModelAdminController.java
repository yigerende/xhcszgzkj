package com.xinhuachao.platform.models;

import java.util.*;
import com.xinhuachao.platform.platform.EngineCategoryService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController
@RequestMapping("/api/admin/models")
@PreAuthorize("hasAuthority('models:read')")
public class ModelAdminController {
    private final ModelViewNavigation navigation;private final ReferenceIntegrity integrity;private final CrmRecordSources recordSources;private final EngineCategoryService categories;private final ModelService s;private final ModelBrowserService browsers;private final ExtensionCatalog extensions;
    public ModelAdminController(ModelService service,ModelBrowserService browsers,ExtensionCatalog extensions,EngineCategoryService categories,CrmRecordSources recordSources,ReferenceIntegrity integrity,ModelViewNavigation navigation){this.navigation=navigation;this.integrity=integrity;this.recordSources=recordSources;this.categories=categories;s=service;this.browsers=browsers;this.extensions=extensions;}
    public record Create(@NotBlank @Pattern(regexp="[a-z][a-z0-9_]{1,39}") String id,@NotBlank @Size(max=100) String name,@NotNull @Size(max=300) String description,@NotNull UUID categoryId,@NotNull Map<String,Object> schema) {}
    public record Save(@NotBlank @Size(max=100) String name,@NotNull @Size(max=300) String description,@NotNull Map<String,Object> schema,@Min(1) int version) {}
    public record Version(@Min(1) int version) {}
    @GetMapping("/source-catalog/crm") public List<Map<String,Object>> crmSources(Authentication actor){return recordSources.options(actor.getName());}
    @GetMapping("/source-catalog/crm/{kind}") public Map<String,Object> crmSource(@PathVariable String kind,Authentication actor){return Map.of("schema",recordSources.schema(kind,actor.getName()));}
    @GetMapping public List<Map<String,Object>> list(){return s.db.sql("SELECT category_id,id,name,description,version,published_version,updated_by,updated_at FROM business_model WHERE deleted_at IS NULL ORDER BY updated_at DESC,id").query().listOfRows();}
    @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String id){return s.configuration(s.model(id,false));}
    @GetMapping("/{id}/versions") public List<Map<String,Object>> versions(@PathVariable String id){s.model(id,false);return s.db.sql("SELECT version,name,published_by,published_at FROM model_release WHERE model_id=:id ORDER BY version DESC").param("id",id).query().listOfRows();}
    @GetMapping("/{id}/versions/{version}") public Map<String,Object> version(@PathVariable String id,@PathVariable int version){return s.configuration(s.release(id,version));}
    @PostMapping @Transactional
    @PreAuthorize("hasAuthority('models:write') and hasAuthority('models:read')")
    public Map<String,Object> create(@Valid @RequestBody Create input,Authentication auth){
        s.policy.lockChanges();s.require(auth.getName(),"models:read","models:write");categories.category("models",input.categoryId());ModelSchema.validate(input.schema());browsers.validateSchema(input.schema());extensions.validate(input.schema());
        s.db.sql("INSERT INTO business_model(id,name,description,schema,updated_by,category_id) VALUES (:id,:name,:description,CAST(:schema AS jsonb),:u,:category)")
            .param("category",input.categoryId()).param("id",input.id()).param("name",input.name().trim()).param("description",input.description().trim()).param("schema",s.json.writeValueAsString(input.schema())).param("u",auth.getName()).update();
        for(var action:List.of("read","create","edit","delete")){
            var resource=s.permission(input.id(),action);var label=switch(action){case "read"->"查看本人台账";case "create"->"新增本人记录";case "edit"->"编辑本人记录";default->"归档本人记录";};
            s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id,description,page_key) VALUES (:id,:name,'FUNCTION',:parent,:description,:page)")
                .param("page",action.equals("read")?"records":null).param("id",resource).param("name",input.name().trim().substring(0,Math.min(75,input.name().trim().length()))+" · "+label)
                .param("parent",action.equals("read")?"records:read":s.permission(input.id(),"read")).param("description","模型 "+input.id()+" 的"+label+"；由服务器限制记录归属").update();
            s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id",resource).update();
        }
        s.modelAudit("create",input.id(),input.name().trim(),0,1,Map.of("initialGrant","ADMIN","scope","OWNER","fieldCount",ModelSchema.fields(input.schema()).size()));
        return get(input.id());
    }
    @PutMapping("/{id}") @Transactional
    @PreAuthorize("hasAuthority('models:write') and hasAuthority('models:read')")
    public Map<String,Object> save(@PathVariable String id,@Valid @RequestBody Save input,Authentication auth){
        s.policy.lockChanges();s.require(auth.getName(),"models:read","models:write");var old=s.model(id,true);
        if(integer(old,"version")!=input.version())throw stale();ModelSchema.validate(input.schema());browsers.validateSchema(input.schema());extensions.validate(input.schema());
        s.db.sql("UPDATE business_model SET name=:name,description=:description,schema=CAST(:schema AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=:id")
            .param("id",id).param("name",input.name().trim()).param("description",input.description().trim()).param("schema",s.json.writeValueAsString(input.schema())).param("u",auth.getName()).update();
        s.modelAudit("save",id,input.name().trim(),input.version(),input.version()+1,Map.of("fieldCount",ModelSchema.fields(input.schema()).size(),"schemaContentOmitted",true));return get(id);
    }
    @PostMapping("/{id}/publish") @Transactional
    @PreAuthorize("hasAuthority('models:publish') and hasAuthority('models:read')")
    public Map<String,Object> publish(@PathVariable String id,@Valid @RequestBody Version input,Authentication auth){
        s.policy.lockChanges();s.require(auth.getName(),"models:read","models:publish");var old=s.model(id,true);
        if(integer(old,"version")!=input.version())throw stale();ModelSchema.validate(s.parse(old.get("schema_json")));browsers.validateSchema(s.parse(old.get("schema_json")));extensions.validate(s.parse(old.get("schema_json")));int release=integer(old,"published_version")+1;
        if(release>1&&!ModelConstraints.uniqueRules(s.parse(old.get("schema_json"))).equals(ModelConstraints.uniqueRules(s.parse(s.release(id,release-1).get("schema_json")))))throw ModelSchema.bad("已发布模型的唯一键不能直接变更；请先安排数据及历史版本迁移");
        if(((Number)navigation.get(id).get("version")).intValue()>0)navigation.validate(s.parse(old.get("schema_json")),ModelSchema.cast(navigation.get(id).get("configuration")));
        navigation.ledger.validatePublish(id,s.parse(old.get("schema_json")));integrity.publish(id,s.parse(old.get("schema_json")));
        s.db.sql("INSERT INTO model_release(model_id,version,name,description,schema,published_by) SELECT id,:release,name,description,schema,:u FROM business_model WHERE id=:id")
            .param("id",id).param("release",release).param("u",auth.getName()).update();
        s.db.sql("UPDATE business_model SET published_version=:release,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id")
            .param("id",id).param("release",release).param("u",auth.getName()).update();
        integrity.verifyExisting(id);
        browsers.registerModel(id,(String)old.get("name"),release,s.parse(old.get("schema_json")),auth.getName());
        s.modelAudit("publish",id,(String)old.get("name"),input.version(),input.version()+1,Map.of("publishedVersion",release,"scope","OWNER","existingRecordsPinned",true));return get(id);
    }
}
