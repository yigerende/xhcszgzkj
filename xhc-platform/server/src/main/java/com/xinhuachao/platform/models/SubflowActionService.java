package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.ObjectProvider;
import com.xinhuachao.platform.workflow.FlowRunController;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** Launches a separate instance in the enclosing transaction, without waiting for its approval. */
@Service public class SubflowActionService {
 final ModelService s;final ActionBundleService bundles;final ObjectProvider<FlowRunController> flows;
 public SubflowActionService(ModelService s,ActionBundleService bundles,ObjectProvider<FlowRunController> flows){this.s=s;this.bundles=bundles;this.flows=flows;}
 Map<String,Object> target(Map<String,Object> d){
  if(!(d.get("targetWorkflow") instanceof String id)||!id.matches("[a-z][a-z0-9_]{1,39}")||!(d.get("workflowVersion") instanceof Number version)||version.intValue()<1||version.doubleValue()!=version.intValue()||!(d.get("workflowRevision") instanceof Number revision)||revision.intValue()<0||revision.doubleValue()!=revision.intValue())throw bad("请选择子流程及确切发布版本");
  return s.db.sql("SELECT v.*,v.definition::text AS definition_json FROM workflow_snapshot v JOIN workflow_design d ON d.id=v.workflow_id AND d.deleted_at IS NULL WHERE v.workflow_id=:id AND v.version=:v AND v.revision=:r").param("id",id).param("v",version.intValue()).param("r",revision.intValue()).query().listOfRows().stream().findFirst().orElseThrow(()->bad("子流程版本不存在"));
 }
 public void validate(Map<String,Object> d){
  if(!"HOOK".equals(d.get("placement")))throw bad("子流程仅允许由流程节点自动触发");
  if(!(d.get("fields") instanceof Map<?,?>))throw bad("请配置子流程字段映射");
  var target=s.parse(target(d).get("definition_json"));if(!Objects.equals(target.get("modelId"),d.get("targetModel"))||!Objects.equals(target.get("modelVersion"),d.get("targetVersion")))throw bad("子流程与目标表单版本不一致");
  for(String key:List.of("parentView","childView","siblingView"))if(d.containsKey(key)&&!(d.get(key) instanceof Boolean))throw bad("子流程查看开关无效");
  if(target.get("application") instanceof Map<?,?> app&&app.get("fields") instanceof Map<?,?> rights)for(String key:cast(d.get("fields")).keySet())if(!Set.of("EDIT","REQUIRED").contains(rights.get(key)))throw bad("子流程映射只能填写申请节点可编辑的字段");
 }
 public Map<String,Object> execute(Map<String,Object> d,Map<String,Object> source,String actor,Map<String,Object> rights,UUID execution,String action,int version){
  validate(d);s.require(actor,"workflow:read","workflow:start","flow:"+d.get("targetWorkflow")+":start");
  var parent=s.db.sql("SELECT id,workflow_id FROM workflow_run WHERE record_id=:id AND deleted_at IS NULL").param("id",source.get("id")).query().listOfRows().stream().findFirst().orElseThrow(()->bad("子流程必须从流程实例触发"));
  UUID root=(UUID)parent.get("id");var visited=new HashSet<UUID>();String target=(String)d.get("targetWorkflow");
  for(int depth=0;;depth++){
   if(depth>=8||!visited.add(root))throw bad("子流程嵌套最多 8 层，不允许循环触发");
   String flow=s.db.sql("SELECT workflow_id FROM workflow_run WHERE id=:id").param("id",root).query(String.class).single();if(target.equals(flow))throw bad("子流程不能循环发起当前流程或祖先流程");
   var ancestors=s.db.sql("SELECT parent_run_id FROM workflow_subflow WHERE child_record_id=(SELECT record_id FROM workflow_run WHERE id=:id)").param("id",root).query(UUID.class).list();if(ancestors.isEmpty())break;root=ancestors.getFirst();
  }
  if(s.db.sql("SELECT count(*) FROM workflow_subflow WHERE parent_run_id=:id").param("id",parent.get("id")).query(Integer.class).single()>=120)throw bad("同一主流程最多自动发起 120 个子流程");
  var fields=new LinkedHashMap<String,Object>();cast(d.get("fields")).forEach((k,v)->{var m=new LinkedHashMap<>(cast(v));m.remove("ifEmpty");fields.put(k,m);});
  var result=bundles.execute(Map.of("steps",List.of(Map.of("id","child","targetModel",d.get("targetModel"),"targetVersion",d.get("targetVersion"),"fields",fields))),source,actor,true,rights,execution,action);
  UUID record=UUID.fromString((String)cast(cast(result.get("created")).get("child")).get("id"));var context=s.trace.context();
  s.db.sql("INSERT INTO workflow_subflow(id,parent_run_id,child_record_id,action_id,action_version,node_id,phase,actor,parent_view,child_view,sibling_view) VALUES (:id,:parent,:record,:action,:version,:node,:phase,:actor,:pv,:cv,:sv)").param("id",execution).param("parent",parent.get("id")).param("record",record).param("action",action).param("version",version).param("node",context.getOrDefault("nodeId","napplication")).param("phase",context.getOrDefault("phase","AFTER")).param("actor",actor).param("pv",Boolean.TRUE.equals(d.get("parentView"))).param("cv",Boolean.TRUE.equals(d.get("childView"))).param("sv",Boolean.TRUE.equals(d.get("siblingView"))).update();
  int recordVersion=s.db.sql("SELECT version FROM model_record WHERE id=:id").param("id",record).query(Integer.class).single();
  var started=flows.getObject().startConfigured(new FlowRunController.LedgerFlowStart(target,((Number)d.get("workflowVersion")).intValue(),record,recordVersion,execution,((Number)d.get("workflowRevision")).intValue(),"由主流程节点自动发起"),actor);
  UUID child=UUID.fromString(started.get("id").toString());s.db.sql("UPDATE workflow_subflow SET child_run_id=:run WHERE id=:id").param("run",child).param("id",execution).update();
  s.audit.record(op("business","流程引擎","flow:subflow-start","自动发起独立子流程","workflow-run",child.toString()),"子流程发起",List.of(),Map.of("parentRunId",parent.get("id").toString(),"actionId",action,"valuesOmitted",true));
  return Map.of("childRunId",child.toString(),"createdRecordId",record.toString(),"parentRunId",parent.get("id").toString(),"mode","INDEPENDENT");
 }
}
