package com.xinhuachao.platform.collaboration;

import java.util.*;
import java.time.*;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.*;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

@Service
public class CollaborationSupport {
 public final JdbcClient db; public final AccessPolicy policy; public final AuditService audit; public final ObjectMapper json; public final ModelService models;
 public CollaborationSupport(JdbcClient db,AccessPolicy policy,AuditService audit,ObjectMapper json,ModelService models){this.db=db;this.policy=policy;this.audit=audit;this.json=json;this.models=models;}
 public void require(String user,String... grants){models.require(user,grants);}
 public void write(String user,String permission,boolean configuration){if(configuration)policy.lockChanges();else policy.lockUse();require(user,permission);}
 public void event(String module,String action,Object id,Map<String,Object> details){audit.record(AuditCatalog.op(Set.of("门户配置","公告管理").contains(module)||action.equals("flow:sla-rule")?"config":"business",module,action,"维护协同内容或配置",module,String.valueOf(id)),module,List.of(),details);}
 public Map<String,Object> parse(Object value){return models.parse(value);}
 public String text(Object value,int max,boolean optional){if(value==null&&optional)return "";if(!(value instanceof String s)||s.length()>max||(!optional&&s.isBlank()))throw bad("文本内容为空或超过长度限制");return s.trim();}
 public int number(Object raw,int min,int max){if(!(raw instanceof Number n)||n.doubleValue()!=n.intValue()||n.intValue()<min||n.intValue()>max)throw bad("数值范围无效");return n.intValue();}
 public Instant time(Object raw){try{return Instant.parse(String.valueOf(raw));}catch(Exception ex){throw bad("时间格式无效，请使用包含时区的日期时间");}}
 public Instant instant(Object raw){if(raw instanceof OffsetDateTime t)return t.toInstant();if(raw instanceof java.sql.Timestamp t)return t.toInstant();if(raw instanceof Instant i)return i;return time(raw);}
 public static Map<String,Object> map(Object value){if(!(value instanceof Map<?,?>))throw bad("配置格式无效");return ModelSchema.cast(value);}
 public static List<?> list(Object value,int max){if(!(value instanceof List<?> l)||l.size()>max)throw bad("列表配置格式或数量无效");return l;}
 public void version(Map<String,Object> row,int expected){if(((Number)row.get("version")).intValue()!=expected)throw stale();}
 public Map<String,Object> one(String table,UUID id,boolean lock){if(!Set.of("portal_template","collaboration_notice","calendar_event","workflow_delegation","notice_category").contains(table))throw new IllegalArgumentException();return db.sql("SELECT *,"+(table.equals("portal_template")?"draft::text AS draft_json,audience::text AS audience_json":table.equals("collaboration_notice")?"content::text AS content_json,attachments::text AS attachments_json,audience::text AS audience_json":"id AS object_id")+" FROM "+table+" WHERE id=:id"+(lock?" FOR UPDATE":"")).param("id",id).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);}
 public void activeUser(String user){if(user==null||db.sql("SELECT count(*) FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled").param("u",user).query(Integer.class).single()!=1)throw bad("所选人员已停用或不存在");}
 public List<Map<String,Object>> audience(Object raw){
  var result=new ArrayList<Map<String,Object>>();for(Object item:list(raw,100)){var rule=map(item);if(!Set.of("type","id","descendants","minLevel","maxLevel").containsAll(rule.keySet()))throw bad("范围规则包含未知字段");String type=text(rule.get("type"),20,false),id=text(rule.get("id"),64,false);int min=number(rule.getOrDefault("minLevel",0),0,100),max=number(rule.getOrDefault("maxLevel",100),0,100);if(min>max||!(rule.getOrDefault("descendants",false) instanceof Boolean))throw bad("安全等级或下级范围无效");String sql=switch(type){case "ALL"->"SELECT 1";case "USER"->"SELECT 1 FROM app_user WHERE username=:id AND enabled";case "ROLE"->"SELECT 1 FROM app_role WHERE code=:id AND enabled";case "POSITION"->"SELECT 1 FROM app_position WHERE id=:id AND enabled";case "DEPARTMENT","BRANCH"->"SELECT 1 FROM org_unit WHERE id=:id AND enabled";default->throw bad("范围对象类型无效");};if(db.sql(sql).param("id",id).query(Integer.class).optional().isEmpty())throw bad("范围对象已失效");result.add(Map.of("type",type,"id",type.equals("ALL")?"*":id,"minLevel",min,"maxLevel",max,"descendants",rule.getOrDefault("descendants",false)));}return result;
 }
 /** Reuses current directory membership in SQL; scope is a filter, never an authorization grant. */
 public static String audienceSql(String expression,String userExpression){return "EXISTS(SELECT 1 FROM app_user au WHERE au.username="+userExpression+" AND au.enabled AND EXISTS(SELECT 1 FROM jsonb_array_elements("+expression+") rule WHERE au.security_level BETWEEN (rule->>'minLevel')::int AND (rule->>'maxLevel')::int AND (rule->>'type'='ALL' OR (rule->>'type'='USER' AND rule->>'id'=au.username) OR (rule->>'type'='ROLE' AND EXISTS(SELECT 1 FROM user_role ur JOIN app_role ar ON ar.code=ur.role_code WHERE ur.username=au.username AND ar.enabled AND ur.role_code=rule->>'id')) OR (rule->>'type'='POSITION' AND EXISTS(SELECT 1 FROM user_position up JOIN app_position p ON p.id=up.position_id JOIN org_unit po ON po.id=p.org_id WHERE up.username=au.username AND p.enabled AND po.enabled AND p.id=rule->>'id')) OR (rule->>'type' IN ('DEPARTMENT','BRANCH') AND EXISTS(SELECT 1 FROM org_unit ro WHERE ro.id=rule->>'id' AND ro.enabled) AND (au.org_id=rule->>'id' OR (coalesce((rule->>'descendants')::boolean,false) AND au.org_id IN (WITH RECURSIVE scope_tree AS (SELECT id FROM org_unit WHERE id=rule->>'id' AND enabled UNION ALL SELECT o.id FROM org_unit o JOIN scope_tree t ON o.parent_id=t.id WHERE o.enabled) SELECT id FROM scope_tree)))))))";}
 public boolean matches(Object audience,String user){return db.sql("SELECT "+audienceSql("CAST(:scope AS jsonb)",":u")).param("scope",audience instanceof String?audience:json.writeValueAsString(audience)).param("u",user).query(Boolean.class).single();}
}
