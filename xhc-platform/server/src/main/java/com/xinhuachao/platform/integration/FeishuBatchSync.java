package com.xinhuachao.platform.integration;

import java.util.*;
import java.time.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.integration.FeishuService.*;

/** Local dry run, durable versioned plan, then bounded parent-before-child dispatch. */
@Service public class FeishuBatchSync {
 private final FeishuService s;
 public FeishuBatchSync(FeishuService s){this.s=s;}
 public Map<String,Object> policy(){return s.db.sql("SELECT * FROM feishu_sync_policy WHERE id").query().singleRow();}
 @Transactional public Map<String,Object> save(Map<String,Object> body,String actor){
  s.write(actor,"feishu:write");var old=policy();version(old,FeishuController.number(body,"version"));
  String source=text(body.get("source_root"),64),target=text(body.getOrDefault("target_root","0"),100);FeishuClient.segment(target);
  if(!source.isEmpty()&&s.db.sql("SELECT count(*) FROM org_unit WHERE id=:id AND enabled AND deleted_at IS NULL").param("id",source).query(Long.class).single()!=1)throw bad("所选组织不存在或已停用");
  s.db.sql("UPDATE feishu_sync_policy SET source_root=:r,target_root=:t,include_users=:u,create_missing=:c,auto_changes=:a,version=version+1,updated_by=:actor,updated_at=now() WHERE id")
   .param("r",source.isEmpty()?null:source).param("t",target).param("u",Boolean.TRUE.equals(body.get("include_users"))).param("c",Boolean.TRUE.equals(body.get("create_missing"))).param("a",Boolean.TRUE.equals(body.get("auto_changes"))).param("actor",actor).update();
  s.event("sync-policy-save","policy",Map.of("direction","LOCAL_TO_FEISHU"));return policy();
 }
 static List<Map<String,Object>> ordered(List<Map<String,Object>> departments,String root){
  var byId=new LinkedHashMap<String,Map<String,Object>>();for(var d:departments)byId.put(d.get("id").toString(),d);
  if(!root.isEmpty()&&!byId.containsKey(root))throw bad("同步范围的根组织已停用或不存在");
  var result=new ArrayList<Map<String,Object>>();var queue=new ArrayDeque<Map<String,Object>>();
  for(var d:departments)if(root.isEmpty()?d.get("parent_id")==null:root.equals(d.get("id")))queue.add(d);
  var seen=new HashSet<String>();while(!queue.isEmpty()){var d=queue.remove();String id=d.get("id").toString();if(!seen.add(id))throw bad("组织层级存在循环");result.add(d);for(var child:departments)if(id.equals(child.get("parent_id")))queue.add(child);}
  if(root.isEmpty()&&result.size()!=departments.size())throw bad("组织层级存在循环或上级组织已停用，请先修正组织资料");return result;
 }
 static String sourceDigest(Map<String,Object> source){return hash(new tools.jackson.databind.ObjectMapper().writeValueAsString(new TreeMap<>(source)));}
 List<Map<String,Object>> plan(Map<String,Object> p,Map<String,Object> app){
  var departments=ordered(s.db.sql("SELECT id,name,parent_id,enabled,deleted_at,version FROM org_unit WHERE enabled AND deleted_at IS NULL ORDER BY sort_order,id").query().listOfRows(),Objects.toString(p.get("source_root"),""));
  if(departments.size()>2000)throw bad("单批最多 2000 个部门，请选择分部逐批同步");
  var ids=new HashSet<String>();departments.forEach(d->ids.add(d.get("id").toString()));
  var mappings=new HashMap<String,Map<String,Object>>();if(app!=null&&!Objects.toString(app.get("tenant_key"),"").isBlank())for(var m:s.db.sql("SELECT * FROM feishu_identity_mapping WHERE tenant_key=:t").param("t",app.get("tenant_key")).query().listOfRows())mappings.put(m.get("kind")+":"+m.get("local_id"),m);
  var result=new ArrayList<Map<String,Object>>();for(var d:departments)result.add(item("DEPARTMENT",d,p,mappings,ids));
  if(Boolean.TRUE.equals(p.get("include_users"))){var users=s.db.sql("SELECT username AS id,display_name AS name,org_id AS parent_id,enabled,deleted_at,work_contact->>'mobile' AS mobile,work_contact->>'email' AS email,access_version AS version FROM app_user WHERE enabled AND deleted_at IS NULL ORDER BY username").query().listOfRows();
   for(var u:users)if(p.get("source_root")==null||ids.contains(u.get("parent_id")))result.add(item("USER",u,p,mappings,ids));}
  if(result.size()>10000)throw bad("单批最多 10000 个对象，请选择分部逐批同步");return result;
 }
 Map<String,Object> item(String kind,Map<String,Object> source,Map<String,Object> p,Map<String,Map<String,Object>> mappings,Set<String> departments){
  String id=source.get("id").toString(),key=kind+":"+id;var m=mappings.get(key);String action="CREATE",reason="将按稳定标识创建，重名或已存在的员工由飞书校验后停止并提示关联";
  if(m!=null){action="UPDATE";reason="使用已验证的关联，更新名称和组织归属";
   if(!Boolean.TRUE.equals(m.get("enabled"))||!Boolean.TRUE.equals(m.get("managed"))) {action="SKIP";reason="已有单独设置未纳管，保留原设置";}
   else if(!Boolean.TRUE.equals(m.get("confirmed"))){action="BLOCKED";reason="已有身份待验证，请先在关联设置核对";}
   else if("0".equals(m.get("external_id"))){action="SKIP";reason="已关联飞书根部门，仅作为下级部门的父级，不修改根部门";}
  }else if(!Boolean.TRUE.equals(p.get("create_missing"))){action="BLOCKED";reason="尚未关联，且当前未允许创建缺少的对象";}
  if(kind.equals("USER")&&(source.get("parent_id")==null||id.equals("admin"))){action="SKIP";reason="系统维护账号或无所属组织的账号不作为员工同步";}
  else if(kind.equals("USER")&&!departments.contains(source.get("parent_id"))){action="BLOCKED";reason="员工所属组织不可用";}
  else if(kind.equals("USER")&&action.equals("CREATE")&&Objects.toString(source.get("mobile"),"").isBlank()&&Objects.toString(source.get("email"),"").isBlank()){action="BLOCKED";reason="创建员工需要手机号码或邮箱，请先补齐员工资料";}
  if(kind.equals("DEPARTMENT")&&source.get("name").toString().contains("/")){action="BLOCKED";reason="飞书部门名称不可包含 /，请先调整名称";}
  var row=new LinkedHashMap<String,Object>();row.put("kind",kind);row.put("localId",id);row.put("name",source.get("name"));row.put("parentId",source.get("parent_id"));row.put("sourceHash",sourceDigest(source));row.put("mappingId",m==null?null:m.get("id"));row.put("mappingVersion",m==null?0:m.get("version"));row.put("externalId",m==null?"xhc_"+hash(key).substring(0,24):m.get("external_id"));row.put("parentReady",m!=null&&Boolean.TRUE.equals(m.get("enabled"))&&Boolean.TRUE.equals(m.get("confirmed")));row.put("action",action);row.put("reason",reason);row.put("parentOverride",kind.equals("DEPARTMENT")&&(source.get("parent_id")==null||!departments.contains(source.get("parent_id")))?p.get("target_root"):null);return row;
 }
 private String digest(List<Map<String,Object>> plan){return hash(s.json.writeValueAsString(plan));}
 @Transactional public Map<String,Object> preview(String actor){
  s.write(actor,"feishu:sync");var p=policy();var cfg=s.settings();var app=cfg.get("directory_app_id")==null?null:s.app((UUID)cfg.get("directory_app_id"));var items=plan(p,app);
  // A skipped parent must still have a confirmed identity, otherwise children cannot be dispatched.
  var parents=new HashMap<String,Map<String,Object>>();items.stream().filter(i->i.get("kind").equals("DEPARTMENT")).forEach(i->parents.put(i.get("localId").toString(),i));
  for(var i:items){var parent=parents.get(i.get("parentId"));if(parent!=null&&!i.get("action").equals("SKIP")&&(parent.get("action").equals("BLOCKED")||parent.get("action").equals("SKIP")&&!Boolean.TRUE.equals(parent.get("parentReady")))){i.put("action","BLOCKED");i.put("reason","上级组织尚未具备同步条件");}}
  UUID id=UUID.randomUUID();s.db.sql("INSERT INTO feishu_sync_batch(id,created_by,policy_version,settings_version,app_id,app_version,source_hash,item_count,plan) VALUES(:id,:u,:p,:s,:a,:v,:h,:n,CAST(:plan AS jsonb))")
   .param("id",id).param("u",actor).param("p",p.get("version")).param("s",cfg.get("version")).param("a",cfg.get("directory_app_id")).param("v",app==null?null:app.get("version")).param("h",digest(plan(p,app))).param("n",items.size()).param("plan",s.json.writeValueAsString(items)).update();
  s.event("batch-preview",id.toString(),Map.of("count",items.size(),"remoteContacted",false));return overview(id,actor);
 }
 Map<String,Object> batch(UUID id,String actor){var b=s.db.sql("SELECT *,created_at<now()-interval '15 minutes' AS expired FROM feishu_sync_batch WHERE id=:id AND created_by=:u").param("id",id).param("u",actor).query().listOfRows().stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));return b;}
 @SuppressWarnings("unchecked") private List<Map<String,Object>> items(Map<String,Object> b){return s.json.readValue(b.get("plan").toString(),List.class);}
 public Map<String,Object> overview(UUID id,String actor){var b=batch(id,actor);var list=items(b);var counts=new TreeMap<String,Long>();for(var i:list)counts.merge(i.get("action").toString(),1L,Long::sum);boolean ready=false;try{if(b.get("app_id")!=null){s.ready((UUID)b.get("app_id"));ready=Boolean.TRUE.equals(s.settings().get("sync_enabled"));}}catch(ResponseStatusException ignored){}
  var out=new LinkedHashMap<String,Object>();out.put("id",id);out.put("status",b.get("status"));out.put("total",list.size());out.put("counts",counts);out.put("remoteVerified",false);out.put("canExecute",ready&&!counts.containsKey("BLOCKED")&&counts.getOrDefault("CREATE",0L)+counts.getOrDefault("UPDATE",0L)>0&&b.get("status").equals("PREVIEW"));
  out.put("message",ready?"本次为本地模拟。执行时飞书校验唯一性和权限；冲突停止对应对象，不按姓名自动关联员工。":"本地模拟已完成；请配置通讯录应用并启用同步后执行。尚未访问飞书。");return out;
 }
 public Map<String,Object> page(UUID id,String actor,int page,int size,String action){batch(id,actor);if(!Set.of("ALL","CREATE","UPDATE","SKIP","BLOCKED").contains(action))throw bad("筛选条件无效");return Pages.query(s.db,"item->>'kind' AS kind,item->>'localId' AS \"localId\",item->>'name' AS name,item->>'action' AS action,item->>'reason' AS reason,item->>'externalId' AS \"externalId\"","FROM feishu_sync_batch b CROSS JOIN LATERAL jsonb_array_elements(b.plan) WITH ORDINALITY AS r(item,n) WHERE b.id=:id AND (:action='ALL' OR item->>'action'=:action)","r.n",Map.of("id",id,"action",action),page,size);}
 @Transactional public Map<String,Object> execute(UUID id,String actor){
  s.write(actor,"feishu:sync");var b=batch(id,actor);if(b.get("status").equals("QUEUED"))return Map.of("id",id,"queued",true,"reused",true);
  if(Boolean.TRUE.equals(b.get("expired")))throw bad("模拟结果已超过15分钟，请重新模拟");
  var p=policy();var cfg=s.settings();if(!Boolean.TRUE.equals(cfg.get("sync_enabled"))||cfg.get("directory_app_id")==null)throw bad("请先配置通讯录应用并启用组织同步");var app=s.ready((UUID)cfg.get("directory_app_id"));
  if(!Objects.equals(p.get("version"),b.get("policy_version"))||!Objects.equals(cfg.get("version"),b.get("settings_version"))||!Objects.equals(app.get("id"),b.get("app_id"))||!Objects.equals(app.get("version"),b.get("app_version"))||!digest(plan(p,app)).equals(b.get("source_hash")))throw new ResponseStatusException(HttpStatus.CONFLICT,"配置或组织资料已变更，请重新模拟同步");
  var items=items(b);if(items.stream().anyMatch(i->i.get("action").equals("BLOCKED")))throw bad("请先处理模拟结果中的阻塞项，再重新模拟");
  var jobs=new HashMap<String,UUID>();int count=0;
  for(var item:items){if(item.get("action").equals("SKIP"))continue;UUID mapping=item.get("mappingId")==null?UUID.randomUUID():UUID.fromString(item.get("mappingId").toString());
   if(item.get("action").equals("CREATE")){s.db.sql("INSERT INTO feishu_identity_mapping(id,tenant_key,kind,local_id,external_id,managed,create_remote,updated_by,parent_external_id) VALUES(:id,:t,:k,:l,:e,true,true,:u,:p)").param("id",mapping).param("t",app.get("tenant_key")).param("k",item.get("kind")).param("l",item.get("localId")).param("e",item.get("externalId")).param("u",actor).param("p",item.get("parentOverride")).update();}
   else {if(s.db.sql("SELECT count(*) FROM feishu_sync_job WHERE mapping_id=:m AND status IN ('PENDING','RUNNING','RETRY','UNKNOWN')").param("m",mapping).query(Long.class).single()>0)throw bad("部分对象已有执行中或结果未知的任务，请先在同步记录核对");
    // Explicitly recorded root placement affects only objects included in this batch.
    s.db.sql("UPDATE feishu_identity_mapping SET parent_external_id=:p,version=version+1 WHERE id=:id").param("p",item.get("parentOverride")).param("id",mapping).update();}
   UUID job=UUID.randomUUID();s.db.sql("INSERT INTO feishu_sync_job(id,mapping_id,app_id,batch_id,depends_on,expected_source_hash,expected_mapping_version,created_by) VALUES(:id,:m,:a,:b,:d,:h,:mv,:u)").param("id",job).param("m",mapping).param("a",app.get("id")).param("b",id).param("d",jobs.get(item.get("parentId"))).param("h",item.get("sourceHash")).param("mv",item.get("action").equals("CREATE")?1:((Number)item.get("mappingVersion")).intValue()+1).param("u",actor).update();if(item.get("kind").equals("DEPARTMENT"))jobs.put(item.get("localId").toString(),job);count++;
  }
  if(count==0)throw bad("没有需要同步的对象");s.db.sql("UPDATE feishu_sync_batch SET status='QUEUED',executed_at=now() WHERE id=:id").param("id",id).update();s.event("batch-enqueue",id.toString(),Map.of("count",count,"direction","LOCAL_TO_FEISHU"));return Map.of("id",id,"queued",true,"count",count);
 }
}
