package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;

@Service public class ModelFlowEntry {
 private final ModelService s;
 public ModelFlowEntry(ModelService s){this.s=s;}
 public Map<String,Object> get(String model){
  var m=s.model(model,false);var schema=s.parse(s.release(model,ModelService.integer(m,"published_version")).get("schema_json"));
  var rows=s.db.sql("SELECT version,configuration::text AS config FROM model_flow_entry WHERE model_id=:m").param("m",model).query().listOfRows();
  if(!rows.isEmpty())return Map.of("version",rows.getFirst().get("version"),"configuration",s.parse(rows.getFirst().get("config")));
  var w=ModelWorkspaceSchema.config(schema);return Map.of("version",0,"configuration",Map.of("createWorkflow",w.getOrDefault("createWorkflow",""),"workflowId",w.getOrDefault("workflowId","")));
 }
 public Map<String,Object> apply(String model,Map<String,Object> schema){
  var rows=s.db.sql("SELECT configuration::text AS config FROM model_flow_entry WHERE model_id=:m").param("m",model).query(String.class).list();if(rows.isEmpty())return schema;
  var out=new LinkedHashMap<>(schema);var w=new LinkedHashMap<>(ModelWorkspaceSchema.config(schema));w.putAll(s.parse(rows.getFirst()));out.put("workspace",w);return out;
 }
 public void validate(String model,Map<String,Object> cfg){
  if(!cfg.keySet().equals(Set.of("workflowId","createWorkflow")))throw bad("流程入口配置无效");
  for(var e:cfg.entrySet()){
   if(!(e.getValue() instanceof String id))throw bad("请选择流程");if(id.isEmpty())continue;
   ModelWorkspaceSchema.identifier(id);
   var rows=s.db.sql("SELECT r.definition->>'modelId' AS model FROM workflow_design d JOIN workflow_current_release r ON r.workflow_id=d.id AND r.version=d.published_version WHERE d.id=:id AND d.deleted_at IS NULL AND d.published_version>0").param("id",id).query().listOfRows();
   if(rows.isEmpty())throw bad("请选择已发布的有效流程");
   if(e.getKey().equals("workflowId")&&!model.equals(rows.getFirst().get("model")))throw bad("单据提交审批必须引用当前模型");
  }
 }
}
