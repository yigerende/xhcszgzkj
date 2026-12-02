package com.xinhuachao.platform.crm;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.security.core.Authentication;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.workflow.FlowRunController;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.crm.CrmService.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** CRM domain approvals use the existing configurable workflow engine and an immutable business snapshot. */
@Service public class CrmApprovalService {
 final com.xinhuachao.platform.platform.EngineCategoryService categories;final FormTrace trace;final CrmService s;final FlowRunController flows;
 public CrmApprovalService(FormTrace trace,CrmService s,FlowRunController flows,com.xinhuachao.platform.platform.EngineCategoryService categories){this.trace=trace;this.categories=categories;this.s=s;this.flows=flows;}
 @Transactional public Object initialize(String actor){
  s.policy.lockChanges();s.require(actor,"crm:manage","models:write","models:publish");
  var fs=new ArrayList<Map<String,Object>>();for(var spec:List.of(new String[]{"title","业务名称","text"},new String[]{"kind","业务类型","text"},new String[]{"customer","客户名称","text"},new String[]{"amount","申请金额","money"},new String[]{"currency","币种","text"},new String[]{"summary","业务说明","textarea"}))fs.add(Map.of("key",spec[0],"label",spec[1],"type",spec[2],"required",spec[0].equals("title"),"width",1,"options",List.of()));
  var schema=ModelSchema.validate(Map.of("titleField","title","columns",2,"fields",fs));String js=s.json.writeValueAsString(schema);
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM business_model WHERE id='crm_approval')").query(Boolean.class).single()){
   var existing=s.db.sql("SELECT schema::text FROM model_release WHERE model_id='crm_approval' AND version=1").query(String.class).optional();
   if(existing.isEmpty()||!schema.equals(s.parse(existing.get())))throw conflict("crm_approval 标识已被不同模型占用，请先核对系统模型");
   return upgradeSnapshot(actor);
  }

  s.db.sql("INSERT INTO business_model(id,name,description,schema,published_version,updated_by,category_id) VALUES ('crm_approval','CRM 业务审批快照','由 CRM 生成不可修改的审批数据；流程节点字段请配置为查看',CAST(:schema AS jsonb),1,:u,:category)").param("schema",js).param("u",actor).param("category",categories.crmCategory(actor)).update();
  s.db.sql("INSERT INTO model_release(model_id,version,name,description,schema,published_by) SELECT id,1,name,description,schema,:u FROM business_model WHERE id='crm_approval'").param("u",actor).update();
  for(String op:List.of("read","create","edit","delete")){String resource="model:crm_approval:"+op;s.db.sql("INSERT INTO access_resource(id,name,kind) VALUES (:id,:name,'FUNCTION')").param("id",resource).param("name","CRM 审批快照："+op).update();if(op.equals("read")||op.equals("create")||op.equals("edit"))for(String role:List.of("ADMIN","EMPLOYEE"))s.db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES (:id,'ROLE',:role)").param("id",resource).param("role",role).update();}
  s.db.sql("INSERT INTO model_field_policy(model_id,field_key,read_resource,write_resource) VALUES ('crm_approval','amount','crm:financial:read','crm:financial:write')").update();
  s.audit.record(op("config","CRM","crm:approval-model","初始化 CRM 审批快照模型","model","crm_approval"),"CRM 审批快照",List.of(),Map.of("version",1));return upgradeSnapshot(actor);
 }
 private Map<String,Object> upgradeSnapshot(String actor){
  var current=s.db.sql("SELECT version,published_version,schema::text AS schema_json FROM business_model WHERE id='crm_approval' FOR UPDATE").query().singleRow();int published=integer(current,"published_version");
  if(published>=2)return Map.of("id","crm_approval","created",false,"version",published);
  var released=s.parse(s.db.sql("SELECT schema::text FROM model_release WHERE model_id='crm_approval' AND version=:v").param("v",published).query(String.class).single());
  if(!released.equals(s.parse(current.get("schema_json"))))throw conflict("审批模型有未发布编辑，请先保存发布，系统不会覆盖");
  var schema=CrmSnapshotMapping.schema(s.catalog);String json=s.json.writeValueAsString(schema);
  s.db.sql("UPDATE business_model SET schema=CAST(:schema AS jsonb),published_version=2,version=version+1,updated_by=:u,updated_at=now() WHERE id='crm_approval'").param("schema",json).param("u",actor).update();
  s.db.sql("INSERT INTO model_release(model_id,version,name,description,schema,published_by) SELECT id,2,name,description,schema,:u FROM business_model WHERE id='crm_approval'").param("u",actor).update();
  for(String kind:CrmSnapshotMapping.KINDS)for(var field:s.fields(kind)){String permission=s.catalog.fieldPermission(field,"read");if(permission==null)continue;String key=field.get("key").toString();if(key.equals("title"))key="invoice_title";
   s.db.sql("INSERT INTO model_field_policy(model_id,field_key,read_resource,write_resource) VALUES ('crm_approval',:f,:r,:w) ON CONFLICT(model_id,field_key) DO NOTHING").param("f",key).param("r",permission).param("w",s.catalog.fieldPermission(field,"write")).update();
  }
  s.audit.record(op("config","CRM","crm:approval-model","升级完整交易审批快照","model","crm_approval"),"CRM 审批快照",List.of(),Map.of("version",2));return Map.of("id","crm_approval","version",2,"created",true);
 }
 public Map<String,Object> validateWorkflow(String id){
  var rows=s.db.sql("SELECT r.*,r.definition::text AS definition_json FROM workflow_current_release r JOIN workflow_design d ON d.id=r.workflow_id AND d.published_version=r.version AND d.deleted_at IS NULL WHERE r.workflow_id=:id AND r.definition->>'modelId'='crm_approval' AND (r.definition->>'modelVersion')::int>=2").param("id",id).query().listOfRows();if(rows.isEmpty())throw bad("请选择绑定完整 CRM 审批快照 V2 或更新版本的流程；历史运行不受影响");return rows.getFirst();
 }
 public Map<String,Object> snapshotOptions(String kind){
  if(!CrmSnapshotMapping.KINDS.contains(kind))throw bad("审批对象无效");var schemas=s.db.sql("SELECT r.schema::text FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.id='crm_approval' AND m.published_version>=2").query(String.class).list();if(schemas.isEmpty())throw conflict("请先初始化或升级完整审批模型");var schema=s.parse(schemas.getFirst());return Map.of("sources",s.fields(kind).stream().map(CrmSnapshotMapping::projected).toList(),"targets",ModelSchema.fields(schema),"mappings",CrmSnapshotMapping.mappings(s,kind,schema));
 }
 public void validateConfiguration(Map<String,Object> data){
  var configured=ModelSchema.cast(data.getOrDefault("snapshotMappings",Map.of()));if(!CrmSnapshotMapping.KINDS.containsAll(configured.keySet()))throw bad("快照映射对象无效");
  for(var e:ModelSchema.cast(data.get("workflows")).entrySet())if(!Objects.toString(e.getValue(),"").isBlank()){
   var release=validateWorkflow(e.getValue().toString());var definition=s.parse(release.get("definition_json"));var schema=s.parse(s.db.sql("SELECT schema::text FROM model_release WHERE model_id='crm_approval' AND version=:v").param("v",definition.get("modelVersion")).query(String.class).single());
   var mapping=new LinkedHashMap<>(CrmSnapshotMapping.mappings(s,e.getKey(),schema));if(configured.containsKey(e.getKey()))mapping.putAll(ModelSchema.cast(configured.get(e.getKey())));CrmSnapshotMapping.validateMappings(s,e.getKey(),mapping,schema);
  }
 }
 @Transactional public Map<String,Object> submit(String kind,UUID id,int version,UUID request,String comment,Authentication auth){
  String actor=auth.getName();s.policy.lockUse();s.allow(kind,actor,"edit");s.require(actor,"workflow:start","workflow:read","records:read","records:write","model:crm_approval:read","model:crm_approval:create");
  if(!List.of("quotes","samples","contracts","orders","invoices","registrations").contains(kind))throw bad("此对象不支持交易审批");
  String fp=s.fingerprint(List.of(id,version));UUID replay=s.replay(actor,request,"approval-submit",fp);if(replay!=null)return s.detail(kind,id,actor);
  var r=s.record(kind,id,actor,true,true);if(integer(r,"version")!=version)throw stale();s.unlocked(r);if(!Set.of("草稿","待申请","待审核","已拒绝","已终止").contains(r.get("status")))throw conflict("当前业务状态不能提交审批");
  String flow=Objects.toString(ModelSchema.cast(s.config("trade").get("workflows")).get(kind),"");if(flow.isBlank())throw conflict("管理员尚未配置此业务审批流程，请先在 CRM 管理中绑定");var release=validateWorkflow(flow);s.require(actor,"flow:"+flow+":start");
  var data=s.parse(r.get("data_json"));UUID mr=UUID.randomUUID(),approval=UUID.randomUUID();var snapshot=new LinkedHashMap<String,Object>();snapshot.put("title",r.get("name"));snapshot.put("kind",s.catalog.get(kind).get("name"));snapshot.put("customer",r.get("customer_id")==null?"":s.record("customers",(UUID)r.get("customer_id"),actor,false,false).get("name"));snapshot.put("amount",data.get("amount"));snapshot.put("currency",data.get("currency"));
  // The form projection and complete source revision are stored together in this transaction.
  snapshot.put("summary","业务编号：CRM-"+r.get("number")+"\n"+Objects.toString(data.get("payment_terms"),"")+"\n"+Objects.toString(data.get("delivery_terms"),"")+"\n"+Objects.toString(data.get("technical_need"),"")+"\n"+Objects.toString(data.get("requirement"),""));
  if(kind.equals("quotes")&&data.get("items") instanceof List<?> items){var threshold=decimal(s.config("trade").get("discountThreshold"),2);if(items.stream().anyMatch(x->decimal(ModelSchema.cast(x).get("discount"),2).compareTo(threshold)>0))snapshot.put("summary",snapshot.get("summary")+"\n折扣超过重点复核阈值，请核对报价明细。");}
  var definition=s.parse(release.get("definition_json"));int modelVersion=((Number)definition.get("modelVersion")).intValue();var schema=s.parse(s.db.sql("SELECT schema::text FROM model_release WHERE model_id='crm_approval' AND version=:v").param("v",modelVersion).query(String.class).single());
  var mapping=CrmSnapshotMapping.mappings(s,kind,schema);CrmSnapshotMapping.validateMappings(s,kind,mapping,schema);var projected=CrmSnapshotMapping.project(s,kind,r,actor);for(var e:mapping.entrySet())snapshot.put(e.getKey(),projected.get(e.getValue()));
  snapshot.put("source_number","CRM-"+r.get("number"));snapshot.put("source_version",version);snapshot.put("source_owner",r.get("owner"));snapshot.put("source_status",r.get("status"));snapshot=new LinkedHashMap<>(ModelSchema.data(schema,snapshot,false));
  var frozen=new LinkedHashMap<String,Object>();for(String key:List.of("id","kind","number","name","version","owner","owner_org","customer_id","security_level","status"))frozen.put(key,r.get(key));frozen.put("data",data);frozen.put("projection",projected);
  try(var traceScope=trace.open(mr,null,actor,"napplication","CRM 业务申请",null,"CREATE",schema,Map.of())){s.db.sql("INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key) VALUES (:id,'crm_approval',:sv,:u,(SELECT org_id FROM app_user WHERE username=:u),CAST(:data AS jsonb),:request)").param("id",mr).param("sv",modelVersion).param("u",actor).param("data",s.json.writeValueAsString(snapshot)).param("request",request).update();}
  for(var f:ModelSchema.fields(schema))if("attachment".equals(f.get("type"))&&snapshot.get(f.get("key")) instanceof List<?> files)for(var file:files)s.db.sql("INSERT INTO record_file(record_id,file_id,field_key) VALUES (:r,:f,:key)").param("r",mr).param("f",uuid(ModelSchema.cast(file).get("id"))).param("key",f.get("key")).update();
  s.db.sql("INSERT INTO crm_approval(id,record_id,record_version,model_record_id,applicant,source_snapshot,source_fingerprint) VALUES (:id,:record,:v,:mr,:u,CAST(:source AS jsonb),:hash)").param("id",approval).param("record",id).param("v",version).param("mr",mr).param("u",actor).param("source",s.json.writeValueAsString(frozen)).param("hash",s.fingerprint(frozen)).update();
  var run=flows.startConfigured(new FlowRunController.LedgerFlowStart(flow,integer(release,"version"),mr,1,request,integer(release,"revision"),comment),actor);UUID runId=uuid(run.get("id"));
  s.db.sql("UPDATE crm_approval SET run_id=:run WHERE id=:id").param("run",runId).param("id",approval).update();s.db.sql("UPDATE crm_record SET status='待审批',version=version+1,updated_at=now() WHERE id=:id").param("id",id).update();s.remember(actor,request,"approval-submit",fp,id);s.event("approval-submit",id,version,version+1,Map.of("runId",runId.toString(),"snapshotId",mr.toString()));new CrmWorkflowBridge(s.db,s.audit).completed(runId,Objects.toString(run.get("status")));return s.detail(kind,id,actor);
 }
 @Transactional public Map<String,Object> result(String kind,UUID id,int version,String actor){
  s.policy.lockUse();s.allow(kind,actor,"edit");var r=s.record(kind,id,actor,true,true);if(integer(r,"version")!=version)throw stale();var rows=s.db.sql("SELECT a.*,w.status FROM crm_approval a JOIN workflow_run w ON w.id=a.run_id WHERE a.record_id=:id ORDER BY a.created_at DESC LIMIT 1").param("id",id).query().listOfRows();if(rows.isEmpty())throw conflict("没有关联审批");var a=rows.getFirst();String status=(String)a.get("status");if(!Set.of("APPROVED","REJECTED","TERMINATED").contains(status))throw conflict("审批尚未终结，请在流程中心处理");String next=status.equals("APPROVED")?"已通过":status.equals("TERMINATED")?"已终止":"已拒绝";if(next.equals(r.get("status")))return s.detail(kind,id,actor);if(!"待审批".equals(r.get("status")))throw conflict("业务状态与审批状态不一致");s.db.sql("UPDATE crm_record SET status=:s,version=version+1,updated_at=now() WHERE id=:id").param("s",next).param("id",id).update();s.event("approval-result",id,version,version+1,Map.of("runId",a.get("run_id").toString(),"result",status));return s.detail(kind,id,actor);
 }
}
