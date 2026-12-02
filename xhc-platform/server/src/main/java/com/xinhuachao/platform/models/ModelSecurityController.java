package com.xinhuachao.platform.models;
import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/model-security") @PreAuthorize("hasAuthority('models:read') and hasAuthority('permissions:read')")
public class ModelSecurityController {
 final ModelService s;public ModelSecurityController(ModelService s){this.s=s;}
 public record Scope(@Pattern(regexp="read|edit") @NotNull String operation,@Pattern(regexp="DEPARTMENT|SUBTREE|SPECIFIED|ALL|PERSON_FIELD|RELATED_PERSON") @NotNull String scope,String departmentId,Map<String,Object> configuration){}
 public record Field(@NotBlank String field){}
 @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String id){s.model(id,false);return Map.of("scopes",s.db.sql("SELECT * FROM model_scope_rule WHERE model_id=:id").param("id",id).query().listOfRows(),"fields",s.db.sql("SELECT * FROM model_field_policy WHERE model_id=:id").param("id",id).query().listOfRows());}
 void resource(String id,String name,String parent,boolean initial){
  s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id) VALUES (:id,:name,'FUNCTION',:parent)").param("id",id).param("name",name.substring(0,Math.min(100,name.length()))).param("parent",parent).update();
  if(initial)s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ALL','*')").param("id",id).update();
 }
 @PostMapping("/{id}/scopes") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('permissions:write')")
 public Map<String,Object> scope(@PathVariable String id,@Valid @RequestBody Scope in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"models:read","permissions:write");var m=s.model(id,false);if(in.scope().equals("SPECIFIED")){if(in.departmentId()==null||s.db.sql("SELECT count(*) FROM org_unit WHERE id=:id AND enabled").param("id",in.departmentId()).query(Integer.class).single()!=1)throw ModelSchema.bad("请选择有效部门");}
  var config=in.configuration()==null?Map.<String,Object>of():in.configuration();
  if(in.scope().equals("PERSON_FIELD")){if(!config.keySet().equals(Set.of("field")))throw ModelSchema.bad("请选择人员字段");personField(s.parse(m.get("schema_json")),config.get("field"));}
  else if(in.scope().equals("RELATED_PERSON")){if(!config.keySet().equals(Set.of("model","relation","person")))throw ModelSchema.bad("请选择关联模型、关系字段和人员字段");String source=ModelWorkspaceSchema.identifier(config.get("model"));if(source.equals(id))throw ModelSchema.bad("关联参与人请选择其他模型");var sourceModel=s.model(source,false);var schema=s.parse(sourceModel.get("schema_json"));personField(schema,config.get("person"));var f=ModelSchema.fields(schema).stream().filter(x->Objects.equals(x.get("key"),config.get("relation"))).findFirst().orElseThrow(ModelService::missing);if(!"reference".equals(f.get("type"))||!"MODEL".equals(ModelSchema.config(f).get("source"))||!id.equals(ModelSchema.config(f).get("target")))throw ModelSchema.bad("关联字段必须指向当前模型");}
  else if(!config.isEmpty())throw ModelSchema.bad("此范围无需附加配置");
  String resource="scope:"+UUID.randomUUID();resource(resource,m.get("name")+" · "+in.operation()+" · "+in.scope(),s.permission(id,"read"),false);
  s.db.sql("INSERT INTO model_scope_rule(resource_id,model_id,operation,scope,department_id,configuration) VALUES (:r,:m,:op,:scope,:dept,CAST(:cfg AS jsonb))").param("r",resource).param("m",id).param("op",in.operation()).param("scope",in.scope()).param("cfg",s.json.writeValueAsString(config)).param("dept",in.scope().equals("SPECIFIED")?in.departmentId():null).update();event(id,"scope");return Map.of("resourceId",resource);
 }
 @PostMapping("/{id}/fields") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('permissions:write')")
 public Map<String,Object> field(@PathVariable String id,@Valid @RequestBody Field in,Authentication auth){s.policy.lockChanges();s.require(auth.getName(),"models:read","permissions:write");var m=s.model(id,false);var f=ModelSchema.fields(s.parse(m.get("schema_json"))).stream().filter(v->v.get("key").equals(in.field())).findFirst().orElseThrow(ModelService::missing);
  var existing=s.db.sql("SELECT * FROM model_field_policy WHERE model_id=:m AND field_key=:f").param("m",id).param("f",in.field()).query().listOfRows();if(!existing.isEmpty())return existing.getFirst();
  String read="field:"+UUID.randomUUID()+":read",write=read.replace(":read",":write");resource(read,m.get("name")+" · "+f.get("label")+" · 可见",s.permission(id,"read"),true);resource(write,m.get("name")+" · "+f.get("label")+" · 可编辑",read,true);
  s.db.sql("INSERT INTO model_field_policy VALUES (:m,:f,:r,:w)").param("m",id).param("f",in.field()).param("r",read).param("w",write).update();event(id,"field");return Map.of("read_resource",read,"write_resource",write);
 }
 void personField(Map<String,Object> schema,Object key){if(ModelSchema.fields(schema).stream().noneMatch(f->Objects.equals(f.get("key"),key)&&"person".equals(f.get("type"))))throw ModelSchema.bad("请选择有效人员字段");}
 void event(String id,String type){s.audit.record(op("config","数据权限","model:security","登记模型数据与字段授权资源","model",id),"模型权限",List.of(),Map.of("type",type,"scopeGrantsDefaultDeny",true));}
}
