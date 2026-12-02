package com.xinhuachao.platform.workflow;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController @RequestMapping("/api/admin/flow-designs")
@PreAuthorize("hasAuthority('flows:read')")
public class FlowModelUpdateController {
 private final FlowService s;private final FlowRevisionController revisions;
 public FlowModelUpdateController(FlowService s,FlowRevisionController revisions){this.s=s;this.revisions=revisions;}
 public record Update(@Min(1) int version,@Min(1) int targetVersion,@Min(0) int workflowVersion){}
 private record Plan(Map<String,Object> row,Map<String,Object> definition,Map<String,Object> target,List<Map<String,Object>> changes,List<Map<String,Object>> nodeImpacts,List<String> blockers){}
 @GetMapping("/{id}/model-updates")
 public Map<String,Object> options(@PathVariable String id){
  var d=s.models.parse(s.design(id,false).get("definition_json"));s.models.model((String)d.get("modelId"),false);
  var versions=s.db.sql("SELECT version,name,published_at FROM model_release WHERE model_id=:id ORDER BY version DESC").param("id",d.get("modelId")).query().listOfRows();
  return Map.of("modelId",d.get("modelId"),"currentVersion",d.get("modelVersion"),"versions",versions);
 }
 private Plan plan(String id,Update in,boolean lock){
  var row=s.design(id,lock);if(integer(row,"version")!=in.version())throw stale();
  var d=s.models.parse(row.get("definition_json"));
  if(integer(row,"published_version")>0){var current=s.db.sql("SELECT name,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",in.workflowVersion()).query().listOfRows().stream().findFirst().orElseThrow(com.xinhuachao.platform.models.ModelService::missing);row=new LinkedHashMap<>(row);row.put("name",current.get("name"));row.put("definition_json",current.get("definition_json"));d=s.models.parse(current.get("definition_json"));}
  String model=(String)d.get("modelId");s.models.model(model,false);
  if(in.targetVersion()<=integer(d,"modelVersion"))throw ModelSchema.bad("请选择高于当前绑定版本的已发布建模版本");
  var old=s.models.parse(s.models.release(model,integer(d,"modelVersion")).get("schema_json"));
  var target=s.models.release(model,in.targetVersion());var schema=s.models.parse(target.get("schema_json"));
  var candidate=FlowModelUpdate.candidate(d,schema,in.targetVersion());var blockers=new ArrayList<String>();var impacts=new ArrayList<Map<String,Object>>();
  for(var node:FlowService.configuredNodes(d)){
   var binding=node.get("formView") instanceof Map<?,?> raw?map(raw):Map.<String,Object>of();String mode=(String)binding.getOrDefault("mode","INHERIT");
   impacts.add(Map.of("name",node.get("name"),"mode",mode,"effect",mode.equals("INHERIT")?"PC / 手机继承目标建模表单":mode.equals("CUSTOM")?"保留本节点 PC / 手机独立配置":"保留公共模板绑定，需先处理版本兼容"));
   if(mode.equals("TEMPLATE"))blockers.add("节点“"+node.get("name")+"”绑定了旧建模版本的公共模板。请在节点表单工作台将模板应用为独立配置，或恢复继承后再同步。");
  }
  if(!d.containsKey("application"))impacts.add(Map.of("name","发起申请","mode","INHERIT","effect","继承目标建模表单"));
  if(!d.containsKey("archive"))impacts.add(Map.of("name","流程归档","mode","INHERIT","effect","继承目标建模表单"));
  if(blockers.isEmpty())try{s.validate(candidate,false);}catch(ResponseStatusException ex){if(ex.getStatusCode().value()>=500)throw ex;blockers.add("目标版本配置校验未通过："+ex.getReason());}
  if(integer(row,"published_version")>0){
   if(in.workflowVersion()<1)throw ModelSchema.bad("请选择正在编辑的流程版本");
   var current=s.db.sql("SELECT definition::text FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",in.workflowVersion()).query(String.class).optional().orElseThrow(com.xinhuachao.platform.models.ModelService::missing);
   int running=s.db.sql("SELECT count(*) FROM workflow_run WHERE workflow_id=:id AND workflow_version=:v AND deleted_at IS NULL AND status IN ('PENDING','RETURNED')").param("id",id).param("v",in.workflowVersion()).query(Integer.class).single();
   if(running>0&&!FlowModelUpdate.sameDataContract(s.schema(s.models.parse(current)),schema))blockers.add("当前流程版本有运行中的单据，目标建模改变了字段结构或数据规则。请先创建新流程版本，再更新建模。");
  }
  return new Plan(row,candidate,target,FlowModelUpdate.changes(old,schema),impacts,blockers);
 }
 @PostMapping("/{id}/model-update-preview") @Transactional(readOnly=true)
 @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write')")
 public Map<String,Object> preview(@PathVariable String id,@Valid @RequestBody Update in,Authentication auth){
  s.policy.lockUse();s.models.require(auth.getName(),"flows:read","flows:write");var p=plan(id,in,false);var d=s.models.parse(p.row().get("definition_json"));
  return Map.of("version",in.version(),"modelId",d.get("modelId"),"modelName",p.target().get("name"),"fromVersion",d.get("modelVersion"),"targetVersion",in.targetVersion(),"changes",p.changes(),"nodes",p.nodeImpacts(),"blockers",p.blockers(),"compatible",p.blockers().isEmpty());
 }
 @PostMapping("/{id}/model-update") @Transactional
 @PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write')")
 public Map<String,Object> apply(@PathVariable String id,@Valid @RequestBody Update in,Authentication auth){
  s.policy.lockChanges();s.models.require(auth.getName(),"flows:read","flows:write");var p=plan(id,in,true);
  if(!p.blockers().isEmpty())throw ModelSchema.bad(String.join("；",p.blockers()));
  int from=integer(s.models.parse(p.row().get("definition_json")),"modelVersion");
  if(integer(p.row(),"published_version")>0){
   var updated=revisions.updateCurrent(id,new FlowRevisionController.Current(in.version(),in.workflowVersion(),integer(p.row(),"published_version"),(String)p.row().get("name"),p.definition()),auth);
   s.audit.record(op("config","流程管理","flow:model-update","同步建模并应用当前流程版本","workflow",id),"同步建模版本",List.of(),Map.of("fromModelVersion",from,"toModelVersion",in.targetVersion(),"workflowVersion",in.workflowVersion()));return updated;
  }
  s.db.sql("UPDATE workflow_design SET definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=:id")
   .param("d",s.json.writeValueAsString(p.definition())).param("u",auth.getName()).param("id",id).update();
  s.audit.record(op("config","流程管理","flow:model-update","同步建模到流程草稿","workflow",id),"同步建模版本",List.of(),Map.of("modelId",p.definition().get("modelId"),"fromModelVersion",from,"toModelVersion",in.targetVersion(),"draftVersion",in.version()+1,"draftOnly",true));
  return s.config(s.design(id,false));
 }
}
