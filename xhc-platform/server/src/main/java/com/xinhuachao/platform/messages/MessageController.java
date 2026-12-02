package com.xinhuachao.platform.messages;
import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.AuditService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController public class MessageController {
 final ModelAccessService modelAccess;final JdbcClient db;final AccessPolicy policy;final AuditService audit;final ModelService s;final MessageService messages;public MessageController(ModelService s,MessageService messages,JdbcClient db,AccessPolicy policy,AuditService audit,ModelAccessService modelAccess){this.modelAccess=modelAccess;this.s=s;this.messages=messages;this.db=db;this.policy=policy;this.audit=audit;}
 @GetMapping("/api/messages") @PreAuthorize("hasAuthority('messages:read')")
 public Map<String,Object> list(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="false") boolean unread,@RequestParam(defaultValue="") String category,@RequestParam(defaultValue="all") String view,@RequestParam(defaultValue="false") boolean grouped,@RequestParam(defaultValue="") String target,Authentication auth){
  com.xinhuachao.platform.common.Pages.validate(page,pageSize);if(page>10000||category.length()>60||!Set.of("all","active","snoozed").contains(view))throw ModelSchema.bad("消息查询无效");
  if(!target.isBlank())try{UUID.fromString(target);}catch(IllegalArgumentException e){throw ModelSchema.bad("业务标识无效");}
  String where=" FROM inbox_message m JOIN notification_job j ON j.id=m.id WHERE m.recipient=:u AND (:all OR m.read_at IS NULL) AND (:category='' OR j.event=:category) AND (:target='' OR j.target_id::text=:target) AND (CASE :view WHEN 'active' THEN m.snoozed_until IS NULL OR m.snoozed_until<=now() WHEN 'snoozed' THEN m.snoozed_until>now() ELSE true END)";
  var params=Map.of("u",auth.getName(),"all",!unread,"category",category,"view",view,"target",target);
  String key=grouped?"j.target_type||':'||coalesce(j.target_id::text,j.id::text)":"j.id::text";
  String source="FROM (SELECT j.id,j.event,j.title,j.body,j.target_id,j.target_type,j.created_at,m.read_at,m.snoozed_until,count(*) OVER(PARTITION BY "+key+") AS related_count,row_number() OVER(PARTITION BY "+key+" ORDER BY j.created_at DESC,j.id) AS row_index"+where+") messages WHERE row_index=1";
  return com.xinhuachao.platform.common.Pages.query(db,"*",source,"created_at DESC,id",params,page,pageSize);
 }
 public record Snooze(java.time.Instant until){}
 @PostMapping("/api/messages/{id}/snooze") @PreAuthorize("hasAuthority('messages:read')") @Transactional
 public Map<String,Object> snooze(@PathVariable UUID id,@RequestBody Snooze input,Authentication auth){
  policy.lockUse();s.require(auth.getName(),"messages:read");var now=java.time.Instant.now();if(input.until()!=null&&(input.until().isBefore(now)||input.until().isAfter(now.plusSeconds(31L*86400))))throw ModelSchema.bad("提醒时间应在未来31天内");
  if(db.sql("UPDATE inbox_message SET snoozed_until=:until WHERE id=:id AND recipient=:u").param("until",input.until()==null?null:java.sql.Timestamp.from(input.until())).param("id",id).param("u",auth.getName()).update()!=1)throw ModelService.missing();
  messages.event("snooze",id,Map.of("ownerOnly",true,"snoozed",input.until()!=null));return Map.of("updated",true);
 }
 @GetMapping("/api/messages/{id}/target") @PreAuthorize("hasAuthority('messages:read')") @Transactional(readOnly=true)
 public Map<String,Object> target(@PathVariable UUID id,Authentication auth){
  var rows=db.sql("SELECT r.id,r.model_id FROM inbox_message i JOIN notification_job j ON j.id=i.id JOIN model_record r ON r.id=j.target_id WHERE i.id=:id AND i.recipient=:u AND j.target_type='MODEL' AND NOT r.archived").param("id",id).param("u",auth.getName()).query().listOfRows();if(rows.isEmpty())throw ModelService.missing();var record=rows.getFirst();String model=record.get("model_id").toString();modelAccess.record(model,(UUID)record.get("id"),auth.getName(),false,false);var grants=policy.permissions(auth.getName());var menu=policy.menuResources().stream().filter(m->grants.contains(m.id())&&m.pageKey()!=null&&(m.pageKey().equals("model:"+model)||m.pageKey().startsWith("model-view:"+model+":"))).findFirst().orElseThrow(ModelService::missing);return Map.of("path",menu.path(),"record",record.get("id"));
 }
 @PostMapping("/api/messages/{id}/read") @PreAuthorize("hasAuthority('messages:read')") @Transactional
 public Map<String,Object> read(@PathVariable UUID id,Authentication auth){policy.lockUse();s.require(auth.getName(),"messages:read");if(db.sql("UPDATE inbox_message SET read_at=coalesce(read_at,now()) WHERE id=:id AND recipient=:u").param("id",id).param("u",auth.getName()).update()!=1)throw ModelService.missing();messages.event("read",id,Map.of("ownerOnly",true));return Map.of("read",true);}
 @PostMapping("/api/messages/read-all") @PreAuthorize("hasAuthority('messages:read')") @Transactional
 public Map<String,Object> readAll(Authentication auth){policy.lockUse();s.require(auth.getName(),"messages:read");int count=db.sql("UPDATE inbox_message SET read_at=now() WHERE recipient=:u AND read_at IS NULL").param("u",auth.getName()).update();messages.event("read-all",UUID.randomUUID(),Map.of("count",count));return Map.of("count",count);}
 @GetMapping("/api/admin/messages") @PreAuthorize("hasAuthority('messages:manage')")
 public Map<String,Object> jobs(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String status){com.xinhuachao.platform.common.Pages.validate(page,pageSize);if(page<1||page>10000||!Set.of("","SENT","FAILED","PENDING","SUPPRESSED").contains(status))throw ModelSchema.bad("查询范围无效");return Map.of("items",db.sql("SELECT id,event,recipient,title,target_type,status,attempts,error_code,created_at,sent_at FROM notification_job WHERE (:all OR status=:status) ORDER BY created_at DESC,id LIMIT :limit OFFSET :offset").param("all",status.isEmpty()).param("status",status).param("limit",pageSize).param("offset",com.xinhuachao.platform.common.Pages.offset(page,pageSize)).query().listOfRows(),"total",db.sql("SELECT count(*) FROM notification_job WHERE (:all OR status=:status)").param("all",status.isEmpty()).param("status",status).query(Long.class).single(),"rules",db.sql("SELECT * FROM notification_rule ORDER BY event").query().listOfRows());}
 public record Rule(@Min(1) int version,boolean enabled){}
 @PutMapping("/api/admin/messages/rules/{event}") @PreAuthorize("hasAuthority('messages:manage')") @Transactional
 public Map<String,Object> rule(@PathVariable String event,@Valid @RequestBody Rule input,Authentication auth){policy.lockChanges();s.require(auth.getName(),"messages:manage");if(db.sql("UPDATE notification_rule SET enabled=:enabled,version=version+1 WHERE event=:event AND version=:v").param("enabled",input.enabled()).param("event",event).param("v",input.version()).update()!=1)throw ModelService.stale();audit.record(op("config","消息中心","message:rule","调整通知规则","notification-rule",event),"站内通知规则",List.of(),Map.of("enabled",input.enabled(),"version",input.version()+1));return Map.of("updated",true);}
 @PostMapping("/api/admin/messages/{id}/retry") @PreAuthorize("hasAuthority('messages:manage')") @Transactional
 public Map<String,Object> retry(@PathVariable UUID id,Authentication auth){policy.lockChanges();s.require(auth.getName(),"messages:manage");messages.deliver(id);messages.event("retry",id,Map.of("idempotent",true));return Map.of("processed",true);}
 public record Announcement(@NotBlank @Size(max=150) String title,@NotBlank @Size(max=2000) String body,@NotEmpty @Size(max=100) List<String> recipients,@NotNull UUID requestId){}
 @PostMapping("/api/admin/messages/announce") @PreAuthorize("hasAuthority('messages:manage')") @Transactional
 public Map<String,Object> announce(@Valid @RequestBody Announcement in,Authentication auth){policy.lockChanges();s.require(auth.getName(),"messages:manage");var recipients=new HashSet<>(in.recipients());for(String u:recipients)if(db.sql("SELECT count(*) FROM app_user WHERE username=:u AND enabled").param("u",u).query(Integer.class).single()!=1)throw ModelSchema.bad("接收人员无效");var existing=db.sql("SELECT recipient FROM notification_job WHERE dedup_key LIKE :prefix").param("prefix","announce:"+auth.getName()+":"+in.requestId()+":%").query(String.class).list();if(!existing.isEmpty()&&!new HashSet<>(existing).equals(recipients))throw ModelService.stale();for(String u:recipients)messages.send("ANNOUNCEMENT",u,in.title().trim(),in.body().trim(),null,"announce:"+auth.getName()+":"+in.requestId()+":"+u);return Map.of("recipients",recipients.size());}
}
