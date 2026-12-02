package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import static com.xinhuachao.platform.models.ModelService.*;

/** Record scope and field grants use the same live access_resource/access_rule authority. */
@Service
public class ModelAccessService {
 final ModelService s;public ModelAccessService(ModelService s){this.s=s;}
 public record Scope(String sql,Map<String,Object> params){}
 public Scope scope(String model,String user,String operation){return com.xinhuachao.platform.common.ReadRequestMemo.get("model-scope:"+model+":"+user+":"+operation,()->loadScope(model,user,operation));}
 private Scope loadScope(String model,String user,String operation){
  var grants=s.policy.permissions(user);var org=s.db.sql("SELECT org_id FROM app_user WHERE username=:u").param("u",user).query(String.class).single();
  var params=new HashMap<String,Object>();params.put("scopeUser",user);params.put("scopeOrg",org);
  var terms=new ArrayList<String>();terms.add("r.owner=:scopeUser");
  var rules=s.db.sql("SELECT *,configuration::text AS config_json FROM model_scope_rule WHERE model_id=:m AND operation=:op").param("m",model).param("op",operation).query().listOfRows();
  int i=0;for(var rule:rules){if(!grants.contains(rule.get("resource_id")))continue;
   switch((String)rule.get("scope")){
    case "ALL"->{return new Scope("true",params);}
    case "DEPARTMENT"->terms.add("r.owner_org=:scopeOrg");
    case "SUBTREE"->terms.add("r.owner_org IN (WITH RECURSIVE t AS (SELECT id FROM org_unit WHERE id=:scopeOrg AND enabled UNION ALL SELECT o.id FROM org_unit o JOIN t ON o.parent_id=t.id WHERE o.enabled) SELECT id FROM t)");
    case "PERSON_FIELD"->{var c=s.parse(rule.get("config_json"));String key="scopePerson"+operation+i++;params.put(key,c.get("field"));terms.add("r.data->:"+key+"->>'id'=:scopeUser");}
    case "RELATED_PERSON"->{var c=s.parse(rule.get("config_json"));if(!grants.contains(s.permission((String)c.get("model"),"read")))continue;String key="scopeRelated"+operation+i++;params.put(key+"Model",c.get("model"));params.put(key+"Ref",c.get("relation"));params.put(key+"Person",c.get("person"));terms.add("EXISTS(SELECT 1 FROM model_record participant WHERE participant.model_id=:"+key+"Model AND NOT participant.archived AND participant.data->:"+key+"Ref->>'id'=r.id::text AND participant.data->:"+key+"Person->>'id'=:scopeUser)");}
    case "SPECIFIED"->{String key="scopeDept"+operation+i++;params.put(key,rule.get("department_id"));terms.add("r.owner_org=:"+key);}
   }
  }return new Scope("("+String.join(" OR ",terms)+")",params);
 }
 public Map<String,Object> record(String model,UUID id,String user,boolean edit,boolean lock){
  return record(model,id,user,edit?"edit":"read",lock);
 }
 public Map<String,Object> record(String model,UUID id,String user,String operation,boolean lock){
  if(lock)s.lockRecord(id);
  boolean edit=!operation.equals("read");
  s.require(user,"records:read",s.permission(model,"read"));if(edit)s.require(user,"records:write",s.permission(model,operation));
  var read=scope(model,user,"read");var write=edit?scope(model,user,"edit"):read;
  return s.db.sql("SELECT r.*,r.data::text AS data_json FROM model_record r WHERE r.id=:id AND r.model_id=:m AND "+read.sql()+" AND "+write.sql()+(lock?" FOR UPDATE":""))
   .params(read.params()).params(write.params()).param("id",id).param("m",model).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);
 }
 public Map<String,String> fields(String model,String user){return com.xinhuachao.platform.common.ReadRequestMemo.get("model-fields:"+model+":"+user,()->loadFields(model,user));}
 private Map<String,String> loadFields(String model,String user){
  var grants=s.policy.permissions(user);var result=new HashMap<String,String>();
  for(var r:s.db.sql("SELECT * FROM model_field_policy WHERE model_id=:m").param("m",model).query().listOfRows())result.put((String)r.get("field_key"),!grants.contains(r.get("read_resource"))?"HIDDEN":grants.contains(r.get("write_resource"))?"EDIT":"READ");
  return result;
 }
 public Map<String,Object> schema(String model,String user,Map<String,Object> schema){
  var rules=fields(model,user);var out=new LinkedHashMap<>(schema);var fields=new ArrayList<Map<String,Object>>();
  for(var f:ModelSchema.fields(schema)){String mode=rules.getOrDefault(f.get("key"),"EDIT");if(mode.equals("HIDDEN"))continue;var copy=new LinkedHashMap<>(f);if(RecordSources.outputs(schema).contains(f.get("key")))copy.put("readOnly",true);if(mode.equals("READ"))copy.put("readOnly",true);fields.add(copy);}for(var f:fields)if(f.get("calculation") instanceof Map<?,?> c&&DecimalFormula.dependencies(ModelSchema.cast(c)).stream().anyMatch(k->"HIDDEN".equals(rules.get(k))))f.put("readOnly",true);out.put("fields",fields);out.remove("recordSources");if(schema.containsKey("alerts"))out.put("alerts",ModelAlerts.rules(schema).stream().filter(r->ModelAlerts.dependencies(r).stream().noneMatch(k->"HIDDEN".equals(rules.get(k)))).map(r->Map.of("id",r.get("id"),"name",r.get("name"))).toList());out.remove("serialization");
  if(schema.get("view") instanceof Map<?,?>){var view=new LinkedHashMap<>(ModelSchema.cast(schema.get("view")));view.put("columns",((List<?>)view.get("columns")).stream().filter(c->!"HIDDEN".equals(rules.get(ModelSchema.cast(c).get("field")))).toList());if(view.get("detailLinks") instanceof List<?> links)view.put("detailLinks",links.stream().filter(k->!"HIDDEN".equals(rules.get(k))).toList());view.put("filters",((List<?>)view.get("filters")).stream().filter(k->!"HIDDEN".equals(rules.get(k))).toList());if("HIDDEN".equals(rules.get(view.get("sort"))))view.put("sort","number");if(view.get("mobile") instanceof Map<?,?> mobile)view.put("mobile",MobileListPresentation.visible(ModelSchema.cast(mobile),rules));out.put("view",view);}if(schema.get("presentation") instanceof Map<?,?>)out.put("presentation",FormPresentation.clientConfig(ModelSchema.cast(schema.get("presentation")),out));return out;
 }
 public Map<String,Object> visible(String model,String user,Map<String,Object> data){var rules=fields(model,user);var result=new LinkedHashMap<>(data);rules.forEach((k,v)->{if(v.equals("HIDDEN"))result.remove(k);});return result;}
 public void validateNormalized(String model,String user,Map<String,Object> schema,Map<String,Object> data,Map<String,Object> previous){
  var changes=new LinkedHashMap<>(data);for(var f:ModelSchema.fields(schema))if(f.containsKey("calculation")||RecordSources.outputs(schema).contains(f.get("key")))changes.remove(f.get("key"));merge(model,user,changes,previous);
 }
 public Map<String,Object> merge(String model,String user,Map<String,Object> input,Map<String,Object> previous){
  var rules=fields(model,user);for(var key:input.keySet())if(!rules.getOrDefault(key,"EDIT").equals("EDIT")&&!ModelSchema.equivalent(input.get(key),previous.get(key)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"包含没有编辑权限的字段");
  var merged=new LinkedHashMap<>(previous);merged.putAll(input);return merged;
 }
}
