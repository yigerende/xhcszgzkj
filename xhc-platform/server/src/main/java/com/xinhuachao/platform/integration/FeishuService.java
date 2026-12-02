package com.xinhuachao.platform.integration;

import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.identity.*;
import com.xinhuachao.platform.audit.*;
import tools.jackson.databind.ObjectMapper;

@Service public class FeishuService {
 final JdbcClient db;final AccessPolicy policy;final AuditService audit;final ObjectMapper json;final SystemAddressService addresses;final FeishuClient client;
 public FeishuService(JdbcClient db,AccessPolicy policy,AuditService audit,ObjectMapper json,SystemAddressService addresses,FeishuClient client){this.db=db;this.policy=policy;this.audit=audit;this.json=json;this.addresses=addresses;this.client=client;}
 public Map<String,Object> app(UUID id){return db.sql("SELECT * FROM feishu_application WHERE id=:id AND deleted_at IS NULL").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND,"飞书应用不存在"));}
 public Map<String,Object> ready(UUID id){var app=app(id);if(!Boolean.TRUE.equals(app.get("enabled"))||Objects.toString(app.get("app_id"),"").isBlank()||app.get("secret_cipher")==null||Objects.toString(app.get("tenant_key"),"").isBlank())throw bad("请先配置并启用飞书应用");return app;}
 public Map<String,Object> settings(){return db.sql("SELECT * FROM feishu_settings WHERE id").query().singleRow();}
 public Map<String,Object> safe(Map<String,Object> raw){var result=new LinkedHashMap<>(raw);result.put("secretConfigured",result.remove("secret_cipher")!=null);String id=raw.get("id").toString();result.put("mobileLink",addresses.url("api","/api/auth/feishu/entry/"+id+"?surface=mobile"));result.put("pcLink",addresses.url("api","/api/auth/feishu/entry/"+id+"?surface=pc"));result.put("callbackUrl",addresses.url("api","/api/auth/feishu/callback"));return result;}
 void write(String actor,String permission){policy.lockChanges();if(!policy.permissions(actor).contains(permission))throw new ResponseStatusException(HttpStatus.FORBIDDEN);}
 void event(String action,String id,Map<String,Object> metadata){audit.record(AuditCatalog.op("config","飞书集成","feishu:"+action,"维护飞书集成","feishu",id),id,List.of(),metadata);}
 static void version(Map<String,Object> row,int version){if(((Number)row.get("version")).intValue()!=version)throw new ResponseStatusException(HttpStatus.CONFLICT,"配置已变更，请刷新后重试");}
 public static ResponseStatusException bad(String message){return new ResponseStatusException(HttpStatus.BAD_REQUEST,message);}
 public static String text(Object value,int limit){String s=Objects.toString(value,"").trim();if(s.length()>limit||s.codePoints().anyMatch(c->c<32))throw bad("输入内容格式无效");return s;}
 public static String hash(String value){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));}catch(Exception ex){throw new IllegalStateException(ex);}}
 public Map<String,Object> mapping(UUID id){return db.sql("SELECT * FROM feishu_identity_mapping WHERE id=:id").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));}
 public Map<String,Object> source(Map<String,Object> mapping){String kind=(String)mapping.get("kind"),local=(String)mapping.get("local_id");return db.sql(kind.equals("USER")?"SELECT username AS id,display_name AS name,org_id AS parent_id,enabled,deleted_at,work_contact->>'mobile' AS mobile,work_contact->>'email' AS email,access_version AS version FROM app_user WHERE username=:id":"SELECT id,name,parent_id,enabled,deleted_at,version FROM org_unit WHERE id=:id").param("id",local).query().listOfRows().stream().findFirst().orElseThrow(()->bad("本地组织或人员不存在"));}
 public Map<String,Object> payload(Map<String,Object> mapping){var source=source(mapping);if(!Boolean.TRUE.equals(source.get("enabled"))||source.get("deleted_at")!=null)throw bad("源对象已停用，请人工核对飞书离职或停用策略");String kind=(String)mapping.get("kind");var body=new LinkedHashMap<String,Object>();body.put("name",source.get("name"));Object parent=source.get("parent_id");
  String parentId=Objects.toString(mapping.get("parent_external_id"),"0");if(parent!=null&&mapping.get("parent_external_id")==null){var m=db.sql("SELECT external_id FROM feishu_identity_mapping WHERE tenant_key=:t AND kind='DEPARTMENT' AND local_id=:id AND enabled AND confirmed").param("t",mapping.get("tenant_key")).param("id",parent).query(String.class).optional();if(m.isEmpty())throw bad("请先关联并同步上级部门");parentId=m.get();}
  if(kind.equals("DEPARTMENT"))body.put("parent_department_id",parentId);else{body.put("department_ids",List.of(parentId));String mobile=text(source.get("mobile"),50),email=text(source.get("email"),150);if(!mobile.isEmpty())body.put("mobile",mobile);if(!email.isEmpty())body.put("email",email);}
  return body;
 }
 public String endpoint(Map<String,Object> mapping){return "/open-apis/contact/v3/"+(mapping.get("kind").equals("USER")?"users/":"departments/")+FeishuClient.segment((String)mapping.get("external_id"))+(mapping.get("kind").equals("USER")?"?user_id_type=user_id&department_id_type=department_id":"?department_id_type=department_id");}
 public Map<String,Object> remote(Map<String,Object> app,Map<String,Object> mapping){return client.call(app,"GET",endpoint(mapping),null);}
 /** Only the fields owned by this integration leave the provider boundary. */
 public static Map<String,Object> remoteFields(Map<String,Object> remote,String kind){
  Object raw=remote.get(kind.equals("USER")?"user":"department");
  if(!(raw instanceof Map<?,?> object)||object.isEmpty()||!(object.get("name") instanceof String))throw bad("飞书未返回有效对象，请检查身份标识和通讯录权限");
  var out=new LinkedHashMap<String,Object>();
  for(String key:kind.equals("USER")?List.of("name","mobile","email","department_ids"):List.of("name","parent_department_id"))if(object.containsKey(key))out.put(key,object.get(key));
  return out;
 }
}
