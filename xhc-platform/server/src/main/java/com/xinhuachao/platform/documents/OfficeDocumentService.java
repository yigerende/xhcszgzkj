package com.xinhuachao.platform.documents;

import java.util.*;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.models.ConnectorService;
import com.xinhuachao.platform.collaboration.CollaborationSupport;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

@Service public class OfficeDocumentService {
 final DocumentService ds;final CollaborationSupport s;final ConnectorService crypto;final Set<String> origins;
 final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).followRedirects(HttpClient.Redirect.NEVER).build();
 public OfficeDocumentService(DocumentService ds,ConnectorService crypto,@Value("${XHC_OFFICE_ALLOWED_ORIGINS:http://127.0.0.1:18180,http://127.0.0.1:18080}") String origins){this.ds=ds;s=ds.s;this.crypto=crypto;this.origins=new HashSet<>(Arrays.asList(origins.split(",")));}
 Map<String,Object> config(){return s.db.sql("SELECT * FROM document_office_config WHERE id=1").query().singleRow();}
 Map<String,Object> safeConfig(){var c=new LinkedHashMap<>(config());c.put("hasSecret",c.remove("secret_cipher")!=null);return c;}
 String base(Object raw){String value=s.text(raw,300,false).replaceAll("/+$","");try{URI u=URI.create(value);if(!Set.of("http","https").contains(u.getScheme())||u.getHost()==null||u.getRawUserInfo()!=null||u.getRawQuery()!=null||u.getRawFragment()!=null||!u.getPath().isEmpty()||!origins.contains(value))throw bad("服务地址必须是运维已登记的独立 HTTP(S) 来源");return value;}catch(IllegalArgumentException e){throw bad("服务地址无效");}}
 String secret(Map<String,Object> c){String key=crypto.decrypt((String)c.get("secret_cipher"));if(!Boolean.TRUE.equals(c.get("enabled"))||key==null||key.length()<32)throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"ONLYOFFICE 尚未启用，请在文档管理配置编辑服务");return key;}
 String hash(String raw){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(raw.getBytes(StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}}
 String token(){byte[] bytes=new byte[32];new SecureRandom().nextBytes(bytes);return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);}
 String sign(Object payload,String key){String header=Base64.getUrlEncoder().withoutPadding().encodeToString("{\"alg\":\"HS256\",\"typ\":\"JWT\"}".getBytes(StandardCharsets.UTF_8));String body=Base64.getUrlEncoder().withoutPadding().encodeToString(s.json.writeValueAsString(payload).getBytes(StandardCharsets.UTF_8));return header+"."+body+"."+Base64.getUrlEncoder().withoutPadding().encodeToString(mac(header+"."+body,key));}
 byte[] mac(String body,String key){try{var mac=Mac.getInstance("HmacSHA256");mac.init(new SecretKeySpec(key.getBytes(StandardCharsets.UTF_8),"HmacSHA256"));return mac.doFinal(body.getBytes(StandardCharsets.US_ASCII));}catch(Exception ex){throw new IllegalStateException(ex);}}
 Map<String,Object> verify(String token,String key){try{if(token==null||token.length()>1000000)throw missing();String[] p=token.replaceFirst("^Bearer ","").split("\\.");if(p.length!=3)throw missing();var header=s.parse(new String(Base64.getUrlDecoder().decode(p[0]),StandardCharsets.UTF_8));if(!"HS256".equals(header.get("alg"))||!MessageDigest.isEqual(mac(p[0]+"."+p[1],key),Base64.getUrlDecoder().decode(p[2])))throw missing();var body=s.parse(new String(Base64.getUrlDecoder().decode(p[1]),StandardCharsets.UTF_8));if(body.get("exp") instanceof Number n&&n.longValue()<Instant.now().getEpochSecond())throw missing();return body;}catch(Exception e){throw new ResponseStatusException(HttpStatus.FORBIDDEN,"文档服务签名无效");}}
 Map<String,Object> member(UUID session,String ticket){if(ticket==null||ticket.length()>100)throw missing();var m=s.db.sql("SELECT m.*,ss.document_id,ss.editor_key,ss.base_revision,ss.current_revision,ss.config_version,ss.closed,ss.expires_at FROM document_office_member m JOIN document_office_session ss ON ss.id=m.session_id WHERE m.token_hash=:token AND ss.id=:id AND ss.expires_at>now()").param("token",hash(ticket)).param("id",session).query().listOfRows().stream().findFirst().orElseThrow(()->missing());authorize(m);return m;}
 void authorize(Map<String,Object> m){String actor=(String)m.get("actor");boolean edit=Boolean.TRUE.equals(m.get("can_edit"));var c=config();secret(c);if(integer(c,"version")!=integer(m,"config_version")||(edit&&Boolean.TRUE.equals(m.get("closed"))))throw missing();
  if(s.db.sql("SELECT count(*) FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled AND u.auth_version=:v").param("u",actor).param("v",m.get("auth_version")).query(Integer.class).single()!=1)throw missing();
  var d=ds.row((UUID)m.get("document_id"),actor,edit,false);if(Boolean.TRUE.equals(d.get("archived")))throw missing();ds.allowedRevision(d,actor,integer(m,"base_revision"));if(edit&&integer(d,"current_revision")!=integer(m,"current_revision"))throw stale();
 }
 void allEditors(UUID session){for(var m:s.db.sql("SELECT m.*,ss.document_id,ss.base_revision,ss.current_revision,ss.config_version,ss.closed FROM document_office_member m JOIN document_office_session ss ON ss.id=m.session_id WHERE ss.id=:id AND m.can_edit").param("id",session).query().listOfRows())authorize(m);}
 Map<String,Object> session(UUID id,String actor,boolean mobile){
  s.write(actor,"documents:read",false);var d=ds.row(id,actor,false,true);if(Boolean.TRUE.equals(d.get("archived")))throw missing();var c=config();String key=secret(c);boolean edit=ds.editor(d,actor)&&!mobile;int revision=ds.allowedRevision(d,actor,null);var r=ds.revision(id,revision);String name=(String)r.get("file_name"),ext=name.substring(name.lastIndexOf('.')+1).toLowerCase(Locale.ROOT);if(!Set.of("docx","xlsx","pptx").contains(ext))throw bad("Office 在线编辑支持 DOCX、XLSX、PPTX");
  if(edit)s.db.sql("UPDATE document_office_session SET closed=true WHERE document_id=:id AND NOT closed AND (expires_at<=now() OR current_revision<>:r OR config_version<>:c)").param("id",id).param("r",revision).param("c",c.get("version")).update();
  var open=edit?s.db.sql("SELECT * FROM document_office_session WHERE document_id=:id AND NOT closed").param("id",id).query().listOfRows():List.<Map<String,Object>>of();UUID session;String editorKey;
  if(open.isEmpty()){session=UUID.randomUUID();editorKey="xhc_"+session.toString().replace("-","");s.db.sql("INSERT INTO document_office_session(id,document_id,editor_key,base_revision,current_revision,config_version,closed,service_url,service_secret_cipher) VALUES(:id,:d,:key,:r,:r,:c,:closed,:url,:secret)").param("id",session).param("d",id).param("key",editorKey).param("r",revision).param("c",c.get("version")).param("closed",!edit).param("url",c.get("internal_url")).param("secret",c.get("secret_cipher")).update();}
  else{session=(UUID)open.getFirst().get("id");editorKey=(String)open.getFirst().get("editor_key");allEditors(session);}
  String ticket=token();long authVersion=s.db.sql("SELECT auth_version FROM app_user WHERE username=:u").param("u",actor).query(Long.class).single();s.db.sql("INSERT INTO document_office_member(token_hash,session_id,actor,auth_version,can_edit) VALUES(:token,:id,:u,:v,:e)").param("token",hash(ticket)).param("id",session).param("u",actor).param("v",authVersion).param("e",edit).update();
  String bridge=c.get("callback_base")+"/api/documents/office-bridge/"+session;var document=Map.of("fileType",ext,"key",editorKey,"title",name,"url",bridge+"/file?ticket="+ticket,"permissions",Map.of("edit",edit,"download",ds.downloader(d,actor),"print",false,"comment",edit&&s.policy.permissions(actor).contains("documents:comment"),"review",false,"copy",true));
  var editorConfig=Map.of("mode",edit?"edit":"view","lang","zh-CN","callbackUrl",bridge+"/callback?ticket="+ticket,"user",Map.of("id",actor,"name",s.db.sql("SELECT display_name FROM app_user WHERE username=:u").param("u",actor).query(String.class).single()),"customization",Map.of("forcesave",true,"autosave",true,"compactHeader",true,"hideRightMenu",true,"plugins",false,"macros",false,"help",false));
  var result=new LinkedHashMap<String,Object>();result.put("document",document);result.put("documentType",ext.equals("xlsx")?"cell":ext.equals("pptx")?"slide":"word");result.put("editorConfig",editorConfig);result.put("type",mobile?"mobile":"desktop");result.put("width","100%");result.put("height","100%");result.put("token",sign(result,key));ds.event(id,actor,"office-open",revision);
  return Map.of("config",result,"scriptUrl",c.get("public_url")+"/web-apps/apps/api/documents/api.js","sessionId",session,"canEdit",edit,"document",ds.detail(id,actor,null),"mobileNote",mobile?"当前部署的移动端以在线查看为主；完整 Office 编辑请使用电脑":"");
 }
 Map<String,Object> command(String command,String editorKey){var c=config();return command(command,editorKey,c.get("internal_url").toString(),secret(c));}
 Map<String,Object> command(String command,String editorKey,String url,String key){return command(command,editorKey,url,key,null);}
 Map<String,Object> command(String command,String editorKey,String url,String key,String saveRequest){var payload=new LinkedHashMap<String,Object>();payload.put("c",command);payload.put("key",editorKey);if(saveRequest!=null)payload.put("userdata",saveRequest);payload.put("token",sign(payload,key));try{var request=HttpRequest.newBuilder(URI.create(url+"/command")).timeout(Duration.ofSeconds(8)).header("Content-Type","application/json").POST(HttpRequest.BodyPublishers.ofString(s.json.writeValueAsString(payload))).build();var response=http.send(request,HttpResponse.BodyHandlers.ofString());if(response.statusCode()!=200)throw new IllegalStateException();return s.parse(response.body());}catch(Exception e){throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"文档服务暂不可用，请保留编辑页面后重试");}}
}
