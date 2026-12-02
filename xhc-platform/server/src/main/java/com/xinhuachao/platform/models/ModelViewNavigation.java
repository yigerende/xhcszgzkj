package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Live, audited model navigation. Does not republish forms, actions or running workflows. */
@Service public class ModelViewNavigation {
 final ModelService s;final LedgerConfiguration ledger;final ModelFlowEntry entry;
 public ModelViewNavigation(ModelService s,LedgerConfiguration ledger,ModelFlowEntry entry){this.s=s;this.ledger=ledger;this.entry=entry;}
 public static String permission(String model,String view){return "model-view:"+model+":"+view+":read";}
 public Map<String,Object> get(String model){
  var m=s.model(model,false);var rows=s.db.sql("SELECT version,configuration::text AS config FROM model_view_navigation WHERE model_id=:m").param("m",model).query().listOfRows();
  if(!rows.isEmpty())return Map.of("version",rows.getFirst().get("version"),"configuration",s.parse(rows.getFirst().get("config")));
  var schema=ModelService.integer(m,"published_version")>0?s.parse(s.release(model,ModelService.integer(m,"published_version")).get("schema_json")):s.parse(m.get("schema_json"));var w=ModelWorkspaceSchema.config(schema);var a=cast(w.getOrDefault("appearance",Map.of()));
  return Map.of("version",0,"configuration",Map.of("mode","MENU","showTabs",a.getOrDefault("showViewTabs",true),"showCounts",a.getOrDefault("showCounts",true),"views",w.getOrDefault("views",List.of())));
 }
 public Map<String,Object> apply(String model,Map<String,Object> schema){
  schema=entry.apply(model,ledger.current(model,schema));
  var rows=s.db.sql("SELECT configuration::text AS config FROM model_view_navigation WHERE model_id=:m").param("m",model).query(String.class).list();if(rows.isEmpty())return schema;
  var cfg=s.parse(rows.getFirst());var out=new LinkedHashMap<>(schema);var w=new LinkedHashMap<>(ModelWorkspaceSchema.config(schema));var a=new LinkedHashMap<>(cast(w.getOrDefault("appearance",Map.of())));
  a.put("showViewTabs",cfg.get("showTabs"));a.put("showCounts",cfg.get("showCounts"));w.put("appearance",a);w.put("navigationMode",cfg.get("mode"));w.put("views",cfg.get("views"));out.put("workspace",w);return out;
 }
 public void validate(Map<String,Object> schema,Map<String,Object> cfg){
  if(!cfg.keySet().equals(Set.of("mode","showTabs","showCounts","views"))||!Set.of("MENU","MODEL").contains(cfg.get("mode"))||!(cfg.get("showTabs") instanceof Boolean)||!(cfg.get("showCounts") instanceof Boolean))throw bad("页签配置无效");
  if(ModelWorkspaceSchema.list(cfg.get("views"),12).isEmpty())throw bad("至少保留一个视图");
  if("MODEL".equals(cfg.get("mode"))&&((List<?>)cfg.get("views")).stream().map(ModelSchema::cast).noneMatch(v->"main".equals(v.get("id"))&&!Boolean.FALSE.equals(v.get("enabled"))))throw bad("请保留启用的默认 main 页签，可调整其名称和顺序");
  var copy=new LinkedHashMap<>(schema);var w=new LinkedHashMap<>(ModelWorkspaceSchema.config(schema));w.put("views",cfg.get("views"));copy.put("workspace",w);ModelWorkspaceSchema.validate(copy);
 }
 public void ensureResource(String model,String view,String name){
  String id=permission(model,view);
  int added=s.db.sql("INSERT INTO access_resource(id,name,kind,parent_id) VALUES (:id,:name,'FUNCTION',:parent) ON CONFLICT(id) DO NOTHING").param("id",id).param("name",name.substring(0,Math.min(100,name.length()))).param("parent",s.permission(model,"read")).update();
  if(added>0)s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE','ADMIN')").param("id",id).update();
 }
}
