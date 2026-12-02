package com.xinhuachao.platform.platform;
import java.util.*;
import java.nio.charset.StandardCharsets;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.*;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.http.*;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.crm.CrmController;
import com.xinhuachao.platform.crm.CrmService;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Bounded export jobs. Download recomputes with current row/field grants and requires identical content. */
@RestController @RequestMapping("/api/exports")
public class BusinessExportController {
 final JdbcClient db;final AccessPolicy policy;final ObjectMapper json;final ModelQueryService models;final ModelWorkspaceService workspaces;final CrmController crm;final CrmService crmService;final AuditService audit;final TransactionTemplate tx,snapshot;
 public BusinessExportController(JdbcClient db,AccessPolicy policy,ObjectMapper json,ModelQueryService models,ModelWorkspaceService workspaces,CrmController crm,CrmService crmService,AuditService audit,PlatformTransactionManager tm){this.db=db;this.policy=policy;this.json=json;this.models=models;this.workspaces=workspaces;this.crm=crm;this.crmService=crmService;this.audit=audit;tx=new TransactionTemplate(tm);tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);snapshot=new TransactionTemplate(tm);snapshot.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);snapshot.setIsolationLevel(TransactionDefinition.ISOLATION_REPEATABLE_READ);snapshot.setTimeout(120);}
 public record Spec(String source,String id,String view,String q,String filters,String status,String tab,String level,Boolean archived,Integer page,Integer pageSize){}
 public record Start(UUID requestId,Spec specification){}
 void validate(Spec s){if(s==null||s.source()==null||!Set.of("CRM","MODEL","WORKSPACE").contains(s.source())||s.id()==null||!s.id().matches("[a-z][a-z0-9_]{1,63}")||str(s.q()).length()>100||str(s.filters()).length()>4000||str(s.view()).length()>40||str(s.status()).length()>40||str(s.tab()).length()>40||str(s.level()).length()>80)throw bad("导出条件无效");if(s.page()!=null)Pages.validate(s.page(),s.pageSize()==null?10:s.pageSize());}
 static String str(String s){return s==null?"":s;}static String fallback(String s,String value){return s==null||s.isBlank()?value:s;}
 void require(Spec s,String actor){var grants=policy.permissions(actor);if(s.source().equals("CRM"))crmService.allow(s.id(),actor,"export");else if(!grants.containsAll(Set.of("records:read","records:export","model:"+s.id()+":read")))throw new org.springframework.web.server.ResponseStatusException(HttpStatus.FORBIDDEN);}
 Map<String,Object> page(Spec s,Authentication a,int page,int size){require(s,a.getName());return switch(s.source()){
  case "CRM"->cast(crm.list(s.id(),str(s.q()),str(s.status()),fallback(s.tab(),"all"),null,page,size,Boolean.TRUE.equals(s.archived()),str(s.level()),a));
  case "WORKSPACE"->workspaces.records(s.id(),str(s.view()),a.getName(),str(s.q()),fallback(s.filters(),"{}"),page,size);
  default->models.query(s.id(),a.getName(),str(s.q()),fallback(s.filters(),"{}"),page,size,Boolean.TRUE.equals(s.archived()),false);
 };}
 String csv(Spec s,Authentication a,Map<String,Object> data,int page,int size){
  if(s.source().equals("CRM"))return crm.export(s.id(),str(s.q()),str(s.status()),fallback(s.tab(),"all"),page,size,str(s.level()),Boolean.TRUE.equals(s.archived()),a).getBody();
  var columns=(List<?>)data.get("columns");var out=new StringBuilder("\ufeff编号,标题,审批状态");for(Object raw:columns)out.append(',').append(ModelQueryService.cell(cast(raw).get("label")));out.append("\r\n");
  for(Object raw:(List<?>)data.get("items")){var r=cast(raw);out.append(ModelQueryService.cell(r.get("number"))).append(',').append(ModelQueryService.cell(r.get("title"))).append(',').append(ModelQueryService.cell(r.get("approval_status")));for(Object c:columns){var f=cast(c);out.append(',').append(ModelQueryService.cell(cast(r.get("data")).get(f.getOrDefault("field",f.get("key")))));}out.append("\r\n");}return out.toString();
 }
 Map<String,Object> own(UUID id,String actor){return db.sql("SELECT id,actor,request_id,specification::text AS spec,status,processed,total,error,created_at,finished_at FROM business_export_job WHERE id=:id AND actor=:actor").param("id",id).param("actor",actor).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);}
 Spec spec(Map<String,Object> row){return json.readValue(row.get("spec").toString(),Spec.class);}
 @PostMapping @PreAuthorize("isAuthenticated()") public Object start(@RequestBody Start input,Authentication auth){validate(input.specification());if(input.requestId()==null)throw bad("缺少请求标识");return tx.execute(t->{policy.lockUse();policy.lockCommand("export:"+auth.getName());require(input.specification(),auth.getName());String value=json.writeValueAsString(input.specification());var old=db.sql("SELECT id,specification::text AS specification FROM business_export_job WHERE actor=:a AND request_id=:r").param("a",auth.getName()).param("r",input.requestId()).query().listOfRows();if(!old.isEmpty()){if(!json.readValue(old.getFirst().get("specification").toString(),Spec.class).equals(input.specification()))throw ModelService.stale();return own((UUID)old.getFirst().get("id"),auth.getName());}
  page(input.specification(),auth,1,10);if(db.sql("SELECT count(*) FROM business_export_job WHERE actor=:a AND status IN ('PENDING','RUNNING')").param("a",auth.getName()).query(Long.class).single()>=3)throw bad("最多同时准备三个导出任务");UUID id=UUID.randomUUID();db.sql("INSERT INTO business_export_job(id,actor,request_id,specification) VALUES(:id,:a,:r,CAST(:s AS jsonb))").param("id",id).param("a",auth.getName()).param("r",input.requestId()).param("s",value).update();audit.record(AuditCatalog.op("business","业务导出","export:create","创建授权数据导出","export",id.toString()),"数据导出",List.of(),Map.of("source",input.specification().source(),"valuesOmitted",true));return own(id,auth.getName());});}
 @GetMapping @PreAuthorize("isAuthenticated()") public Object list(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){return Pages.query(db,"id,status,processed,total,error,created_at,finished_at,specification->>'source' AS source","FROM business_export_job WHERE actor=:a AND created_at>now()-interval '7 days'","created_at DESC,id",Map.of("a",auth.getName()),page,pageSize);}
 @GetMapping("/{id}") @PreAuthorize("isAuthenticated()") public Object get(@PathVariable UUID id,Authentication auth){return own(id,auth.getName());}
 @PostMapping("/{id}/cancel") @PreAuthorize("isAuthenticated()") public Object cancel(@PathVariable UUID id,Authentication auth){return tx.execute(t->{policy.lockUse();own(id,auth.getName());db.sql("UPDATE business_export_job SET status='CANCELLED',result=NULL,finished_at=now() WHERE id=:id AND status IN ('PENDING','RUNNING','READY')").param("id",id).update();audit.record(AuditCatalog.op("business","业务导出","export:cancel","取消导出","export",id.toString()),"数据导出",List.of(),Map.of());return own(id,auth.getName());});}
 byte[] render(Spec s,Authentication auth,UUID job){return snapshot.execute(t->{policy.lockUse();require(s,auth.getName());int size=s.page()!=null?(s.pageSize()==null?10:s.pageSize()):1000,first=s.page()==null?1:s.page();StringBuilder output=new StringBuilder();long total=-1,done=0;var ids=new HashSet<Object>();
  for(int page=first;;page++){if(job!=null&&Boolean.TRUE.equals(tx.execute(x->!db.sql("SELECT status FROM business_export_job WHERE id=:id").param("id",job).query(String.class).single().equals("RUNNING"))))throw bad("导出已取消");var result=page(s,auth,page,size);if(total<0)total=((Number)result.get("total")).longValue();if(s.page()==null&&total>50000)throw bad("筛选结果超过五万条，请按期间分批导出");var items=(List<?>)result.get("items");for(Object r:items)if(!ids.add(cast(r).get("id")))throw bad("导出数据发生变化，请重新生成");String part=csv(s,auth,result,page,size);output.append(page==first?part:part.substring(part.indexOf("\r\n")+2));done+=items.size();if(output.length()>16000000)throw bad("导出内容超过安全大小，请缩小范围");if(job!=null){long count=done,all=s.page()!=null?items.size():total;tx.executeWithoutResult(x->db.sql("UPDATE business_export_job SET processed=:p,total=:t WHERE id=:id AND status='RUNNING'").param("p",count).param("t",all).param("id",job).update());}if(s.page()!=null||items.size()<size||done>=total)break;
  }return output.toString().getBytes(StandardCharsets.UTF_8);});}
 @GetMapping("/{id}/download") @org.springframework.transaction.annotation.Transactional @PreAuthorize("isAuthenticated()") public ResponseEntity<byte[]> download(@PathVariable UUID id,Authentication auth){policy.lockUse();var row=own(id,auth.getName());if(!row.get("status").equals("READY"))throw bad("文件尚未准备好或已过期");byte[] current=render(spec(row),auth,null);byte[] prepared=db.sql("SELECT result FROM business_export_job WHERE id=:id AND actor=:a AND status='READY' AND created_at>now()-interval '24 hours'").param("id",id).param("a",auth.getName()).query(byte[].class).optional().orElseThrow(()->bad("导出已取消或过期"));if(!java.security.MessageDigest.isEqual(current,prepared))throw bad("数据或权限已变化，请按当前条件重新生成导出");audit.record(AuditCatalog.op("business","业务导出","export:download","下载已核对导出","export",id.toString()),"数据导出",List.of(),Map.of("valuesOmitted",true));return ResponseEntity.ok().header("Cache-Control","no-store").header("Content-Disposition","attachment; filename=export.csv").contentType(new MediaType("text","csv",StandardCharsets.UTF_8)).body(current);}
 @Scheduled(fixedDelay=3000) public void work(){
  db.sql("UPDATE business_export_job SET status='EXPIRED',result=NULL WHERE created_at<now()-interval '24 hours' AND status IN ('PENDING','RUNNING','READY')").update();db.sql("UPDATE business_export_job SET status='FAILED',error='准备超时或服务重启，请重新导出',result=NULL WHERE status='RUNNING' AND created_at<now()-interval '10 minutes'").update();
  var job=tx.execute(t->{var rows=db.sql("SELECT id,actor,specification::text AS spec FROM business_export_job WHERE status='PENDING' ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED").query().listOfRows();if(rows.isEmpty())return null;var row=rows.getFirst();db.sql("UPDATE business_export_job SET status='RUNNING' WHERE id=:id").param("id",row.get("id")).update();return row;});if(job==null)return;
  String actor=job.get("actor").toString();UUID id=(UUID)job.get("id");var previous=SecurityContextHolder.getContext();
  try(var context=AuditContext.system("system:export",actor)){var a=new UsernamePasswordAuthenticationToken(actor,null,policy.permissions(actor).stream().map(SimpleGrantedAuthority::new).toList());var sc=SecurityContextHolder.createEmptyContext();sc.setAuthentication(a);SecurityContextHolder.setContext(sc);byte[] bytes=render(spec(job),a,id);tx.executeWithoutResult(t->{if(db.sql("UPDATE business_export_job SET result=:r,status='READY',finished_at=now() WHERE id=:id AND status='RUNNING'").param("r",bytes).param("id",id).update()>0)audit.record(AuditCatalog.op("business","业务导出","export:ready","导出文件准备完成","export",id.toString()),"数据导出",List.of(),Map.of("valuesOmitted",true));});
  }catch(Exception e){db.sql("UPDATE business_export_job SET status='FAILED',error='导出条件、权限或数据已变化，请核对后重试',result=NULL,finished_at=now() WHERE id=:id AND status='RUNNING'").param("id",id).update();}finally{SecurityContextHolder.setContext(previous);}
 }
}
