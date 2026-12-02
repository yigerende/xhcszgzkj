package com.xinhuachao.platform.platform;
import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.stale;

/** Owner-only navigation preferences. Values never grant access or carry business rows. */
@RestController @RequestMapping("/api/preferences") @PreAuthorize("isAuthenticated()")
public class ExperiencePreferences {
 private final JdbcClient db;private final ObjectMapper json;private final AccessPolicy policy;private final AuditService audit;
 public ExperiencePreferences(JdbcClient db,ObjectMapper json,AccessPolicy policy,AuditService audit){this.db=db;this.json=json;this.policy=policy;this.audit=audit;}
 private void key(String key){if(key==null||!key.matches("(list|workflow|picker|messages|calendar):[a-zA-Z0-9_:/.-]{1,140}"))throw bad("个人设置标识无效");}
 @GetMapping @Transactional(readOnly=true) public Map<String,Object> get(@RequestParam String key,Authentication auth){
  key(key);var rows=db.sql("SELECT version,value::text AS configuration FROM user_experience_preference WHERE actor=:actor AND preference_key=:key").param("actor",auth.getName()).param("key",key).query().listOfRows();
  if(rows.isEmpty())return Map.of("version",0,"value",Map.of());var row=rows.getFirst();return Map.of("version",row.get("version"),"value",json.readValue((String)row.get("configuration"),Map.class));
 }
 public record Save(String key,int version,Map<String,Object> value){}
 @PutMapping @Transactional public Map<String,Object> save(@RequestBody Save in,Authentication auth){
  key(in.key());if(in.version()<0||in.value()==null||!Set.of("views","columns","density","favorites","recent","snoozed").containsAll(in.value().keySet()))throw bad("个人设置格式无效");
  var encoded=json.writeValueAsString(in.value());if(encoded.length()>16000)throw bad("个人设置过大，请移除不再使用的视图");validate(in.value(),0);
  policy.lockUse();policy.lockCommand("preference:"+auth.getName()+":"+in.key());var old=get(in.key(),auth);if(((Number)old.get("version")).intValue()!=in.version())throw stale();
  db.sql("INSERT INTO user_experience_preference(actor,preference_key,value) VALUES (:actor,:key,CAST(:value AS jsonb)) ON CONFLICT(actor,preference_key) DO UPDATE SET value=EXCLUDED.value,version=user_experience_preference.version+1,updated_at=now()")
   .param("actor",auth.getName()).param("key",in.key()).param("value",encoded).update();
  audit.record(AuditCatalog.op("business","个人设置","experience:save","保存个人视图与使用偏好","experience-preference",in.key()),"个人使用偏好",List.of(),Map.of("version",in.version()+1,"valuesOmitted",true));
  return get(in.key(),auth);
 }
 private void validate(Object value,int depth){if(depth>7)throw bad("个人设置层级过深");if(value instanceof Map<?,?> m){if(m.size()>80)throw bad("个人设置项目过多");for(var e:m.entrySet()){if(!(e.getKey() instanceof String k)||k.length()>160)throw bad("个人设置字段无效");validate(e.getValue(),depth+1);}}else if(value instanceof List<?> list){if(list.size()>50)throw bad("最多保存 50 个个人偏好项");list.forEach(v->validate(v,depth+1));}else if(value instanceof String s&&s.length()>500)throw bad("个人设置内容过长");}
}
