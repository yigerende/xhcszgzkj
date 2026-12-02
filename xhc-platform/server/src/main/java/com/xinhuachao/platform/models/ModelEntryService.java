package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Configured source-to-model entry points, using the existing reference and workspace authorization. */
@Service public class ModelEntryService {
 final ModelService s;final ModelAccessService access;final ModelWorkspaceService workspaces;final ModelReferenceService references;final CrmRecordSources crm;
 public ModelEntryService(ModelService s,ModelAccessService access,ModelWorkspaceService workspaces,ModelReferenceService references,CrmRecordSources crm){this.s=s;this.access=access;this.workspaces=workspaces;this.references=references;this.crm=crm;}
 public Map<String,Object> entries(String source,String target,UUID id,String actor){
  var config=Map.<String,Object>of("source",source,"target",target);references.normalize(config,Map.of("id",id.toString()),null,actor);
  var granted=s.policy.permissions(actor);var menus=s.policy.menuResources();var result=new ArrayList<Map<String,Object>>();
  var eligible=menus.stream().filter(m->granted.contains(m.id())&&m.pageKey()!=null&&(m.pageKey().startsWith("model:")||m.pageKey().startsWith("model-view:"))).map(m->m.pageKey().split(":")[1]).filter(m->granted.contains("model:"+m+":read")).distinct().toList();if(eligible.isEmpty())return Map.of("items",result);
  for(var row:s.db.sql("SELECT m.id,r.name,r.schema::text AS schema_json FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.id IN (:eligible) AND m.deleted_at IS NULL AND jsonb_exists(r.schema->'workspace','entryReference') ORDER BY r.name,m.id").param("eligible",eligible).query().listOfRows()){
   String model=(String)row.get("id");if(!granted.contains("model:"+model+":read"))continue;
   var schema=s.parse(row.get("schema_json"));var w=ModelWorkspaceSchema.config(schema);String key=(String)w.get("entryReference");var field=RecordSources.field(schema,key);if(!config.equals(config(field))||"HIDDEN".equals(access.fields(model,actor).get(key)))continue;
   var views=(List<?>)w.getOrDefault("views",List.of());if(views.isEmpty())continue;String view=(String)cast(views.getFirst()).get("id");
   try{workspaces.view(model,view,actor);}catch(ResponseStatusException e){if(e.getStatusCode().value()==403)continue;throw e;}
   var menu=menus.stream().filter(m->granted.contains(m.id())&&m.pageKey()!=null&&Set.of("model:"+model,"model-view:"+model+":"+view).contains(m.pageKey())).findFirst();if(menu.isEmpty())continue;
   boolean canCreate=((List<?>)schema.getOrDefault("constraints",List.of())).stream().map(ModelSchema::cast).noneMatch(c->"CREATION_ACTION".equals(c.get("type")))&&granted.containsAll(Set.of("records:write","model:"+model+":create"))&&!"READ".equals(access.fields(model,actor).get(key));
   result.add(Map.of("model",model,"name",row.get("name"),"view",view,"field",key,"canCreate",canCreate,"path",menu.get().path(),"icon",cast(w.getOrDefault("appearance",Map.of())).getOrDefault("icon","ledger")));
  }return Map.of("items",result);
 }
 public Map<String,Object> initial(String model,String view,String field,UUID id,String actor){
  workspaces.view(model,view,actor);s.require(actor,"records:write","model:"+model+":create");var schema=workspaces.currentSchema(model);var w=ModelWorkspaceSchema.config(schema);
  if(!Objects.equals(w.get("entryReference"),field)||!"EDIT".equals(access.fields(model,actor).getOrDefault(field,"EDIT")))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"此关联入口未配置或不可填写");
  if(((List<?>)schema.getOrDefault("constraints",List.of())).stream().map(ModelSchema::cast).anyMatch(c->"CREATION_ACTION".equals(c.get("type"))))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"此台账须通过指定动作建立");
  var f=RecordSources.field(schema,field);var initial=new LinkedHashMap<String,Object>();initial.put(field,references.normalize(config(f),Map.of("id",id.toString()),null,actor));
  var mappings=cast(w.getOrDefault("entryMappings",Map.of()));var readable=new LinkedHashMap<String,Object>();String parent=config(f).get("target").toString();
  if("MODEL".equals(config(f).get("source"))){var record=access.record(parent,id,actor,false,false);readable.putAll(access.visible(parent,actor,s.parse(record.get("data_json"))));}
  else if("CRM".equals(config(f).get("source"))&&!mappings.isEmpty()){
   var rows=crm.query(Map.of("modelId",parent,"version",1,"conditions",List.of(Map.of("field","record_id","op","EQ","value",id.toString())),"mappings",mappings.values().stream().distinct().map(key->Map.of("field",key,"op","VALUE")).toList()),Map.of(),actor);
   if(rows.isEmpty())throw new ResponseStatusException(HttpStatus.NOT_FOUND,"来源记录不可用");readable.putAll(cast(rows.getFirst().get("data")));
  }
  var rights=access.fields(model,actor);
  for(var mapping:mappings.entrySet()){String targetKey=mapping.getKey(),sourceKey=mapping.getValue().toString();if(!readable.containsKey(sourceKey)||!"EDIT".equals(rights.getOrDefault(targetKey,"EDIT")))continue;var targetField=RecordSources.field(schema,targetKey);if(targetField.containsKey("calculation")||RecordSources.outputs(schema).contains(targetKey))continue;initial.put(targetKey,readable.get(sourceKey));}
  return Map.of("data",initial);
 }
}
