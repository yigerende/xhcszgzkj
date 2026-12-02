package com.xinhuachao.platform.messages;
import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.AuditService;
import org.springframework.stereotype.Service;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

/** In-app delivery is local to PostgreSQL and commits with the originating business operation. */
@Service public class MessageService {
 final tools.jackson.databind.ObjectMapper json;final JdbcClient db;final AccessPolicy policy;final AuditService audit;final ModelService s;public MessageService(ModelService s,JdbcClient db,AccessPolicy policy,AuditService audit,tools.jackson.databind.ObjectMapper json){this.json=json;this.s=s;this.db=db;this.policy=policy;this.audit=audit;}
 public void send(String event,String recipient,String title,String body,UUID target,String dedup){sendTarget(event,recipient,title,body,target,target==null?"ANNOUNCEMENT":"FLOW",dedup,false);}
 public void sendTarget(String event,String recipient,String title,String body,UUID target,String type,String dedup,boolean mandatory){
  if(!Set.of("ANNOUNCEMENT","FLOW","NOTICE","CALENDAR","DELEGATION","MODEL").contains(type))throw ModelSchema.bad("通知目标类型无效");
  String source=com.xinhuachao.platform.collaboration.CalendarController.hash(json.writeValueAsString(Arrays.asList(event,recipient,title,body,target,type)));
  var prior=db.sql("SELECT source_hash,event,recipient,title,body,target_id FROM notification_job WHERE dedup_key=:key").param("key",dedup).query().listOfRows();
  if(!prior.isEmpty()){var old=prior.getFirst();if(old.get("source_hash")!=null?!source.equals(old.get("source_hash")):!Objects.equals(old.get("event"),event)||!Objects.equals(old.get("recipient"),recipient)||!Objects.equals(old.get("title"),title)||!Objects.equals(old.get("body"),body)||!Objects.equals(old.get("target_id"),target))throw ModelService.stale();return;}
  var rules=db.sql("SELECT enabled,title_template,body_template FROM notification_rule WHERE event=:e").param("e",event).query().listOfRows();boolean enabled=event.equals("ANNOUNCEMENT")||!rules.isEmpty()&&Boolean.TRUE.equals(rules.getFirst().get("enabled"));
  boolean preference=db.sql("SELECT enabled FROM notification_preference WHERE username=:u AND event=:e").param("u",recipient).param("e",event).query(Boolean.class).optional().orElse(true);
  if(!mandatory&&!Set.of("TASK","RETURNED","APPROVED","REJECTED","WITHDRAWN","TRANSFER","COPY").contains(event))enabled=enabled&&preference;
  if(!rules.isEmpty()){String tt=String.valueOf(rules.getFirst().get("title_template")),bt=String.valueOf(rules.getFirst().get("body_template"));String original=title;if(!tt.isBlank())title=tt.replace("{title}",original);if(!bt.isBlank())body=bt.replace("{title}",original).replace("{body}",body);}
  if(title.length()>150)title=title.substring(0,150);if(body.length()>2000)body=body.substring(0,2000);
  UUID id=UUID.randomUUID();int inserted=db.sql("INSERT INTO notification_job(id,event,recipient,title,body,target_id,target_type,dedup_key,status,source_hash) VALUES (:id,:e,:u,:t,:b,:target,:type,:key,:status,:hash) ON CONFLICT(dedup_key) DO NOTHING").param("id",id).param("e",event).param("u",recipient).param("t",title).param("b",body).param("target",target).param("type",type).param("key",dedup).param("status",enabled?"PENDING":"SUPPRESSED").param("hash",source).update();
  if(inserted==0){if(!source.equals(db.sql("SELECT source_hash FROM notification_job WHERE dedup_key=:key").param("key",dedup).query(String.class).single()))throw ModelService.stale();return;}
  if(enabled)deliver(id);event("enqueue",id,Map.of("event",event,"enabled",enabled));
 }
 public void deliver(UUID id){
  var rows=db.sql("SELECT * FROM notification_job WHERE id=:id FOR UPDATE").param("id",id).query().listOfRows();if(rows.isEmpty())throw ModelService.missing();var job=rows.getFirst();if(!Set.of("PENDING","FAILED").contains(job.get("status")))return;
  boolean active=db.sql("SELECT enabled FROM app_user WHERE username=:u").param("u",job.get("recipient")).query(Boolean.class).single();
  if(active)db.sql("INSERT INTO inbox_message(id,recipient) VALUES (:id,:u) ON CONFLICT DO NOTHING").param("id",id).param("u",job.get("recipient")).update();
  db.sql("UPDATE notification_job SET status=:status,attempts=attempts+1,error_code=:error,sent_at=CASE WHEN :status='SENT' THEN now() ELSE NULL END WHERE id=:id").param("id",id).param("status",active?"SENT":"FAILED").param("error",active?null:"RECIPIENT_DISABLED").update();
 }
 public void event(String action,UUID id,Map<String,Object> details){audit.record(op("business","消息中心","message:"+action,"处理站内通知","message",id.toString()),"站内通知",List.of(),details);}
}
