package com.xinhuachao.platform.documents;
import java.util.*;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.core.io.ClassPathResource;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/documents/office") @PreAuthorize("hasAuthority('documents:read')")
public class OfficeDocumentController {
 final OfficeDocumentService office;final DocumentService ds;final TransactionTemplate tx;
 public OfficeDocumentController(OfficeDocumentService office,PlatformTransactionManager tm){this.office=office;ds=office.ds;tx=new TransactionTemplate(tm);}
 @GetMapping("/config") @PreAuthorize("hasAuthority('documents:configure')") public Map<String,Object> config(){return office.safeConfig();}
 @PutMapping("/config") @Transactional @PreAuthorize("hasAuthority('documents:configure')") public Map<String,Object> saveConfig(@RequestBody Map<String,Object> b,Authentication auth){
  var s=ds.s;s.write(auth.getName(),"documents:configure",true);var old=office.config();s.version(old,s.number(b.get("version"),1,Integer.MAX_VALUE));String publicUrl=office.base(b.get("public_url")),internal=office.base(b.get("internal_url")),callback=office.base(b.get("callback_base"));
  String secret=b.get("secret")==null?null:s.text(b.get("secret"),1000,false);if(secret!=null&&secret.length()<32)throw bad("JWT 密钥至少 32 个字符");Object cipher=secret==null?old.get("secret_cipher"):office.crypto.encrypt(secret);if(Boolean.TRUE.equals(b.get("enabled"))&&cipher==null)throw bad("启用前请配置 JWT 密钥");
  s.db.sql("UPDATE document_office_config SET public_url=:p,internal_url=:i,callback_base=:c,secret_cipher=:secret,enabled=:e,version=version+1,updated_by=:u,updated_at=now() WHERE id=1").param("p",publicUrl).param("i",internal).param("c",callback).param("secret",cipher).param("e",Boolean.TRUE.equals(b.get("enabled"))).param("u",auth.getName()).update();s.db.sql("UPDATE document_office_session SET closed=true WHERE NOT closed").update();s.event("文档中心","document:office-config","office",Map.of("secretChanged",secret!=null,"version",integer(old,"version")+1));return office.safeConfig();
 }
 @PostMapping("/test") @PreAuthorize("hasAuthority('documents:configure')") public Map<String,Object> test(Authentication auth){
  var c=office.config();office.secret(c);boolean ready=false;try{var r=office.http.send(HttpRequest.newBuilder(URI.create(c.get("internal_url")+"/healthcheck")).timeout(Duration.ofSeconds(5)).GET().build(),HttpResponse.BodyHandlers.ofString());ready=r.statusCode()==200&&r.body().strip().equals("true");}catch(Exception ignored){}
  boolean ok=ready;tx.executeWithoutResult(t->{ds.s.write(auth.getName(),"documents:configure",false);ds.s.event("文档中心","document:office-test","office",Map.of("ready",ok));});return Map.of("ready",ready,"message",ready?"编辑服务健康检查通过，保存回调需通过实际文档验证":"无法连接编辑服务，请检查地址与服务状态");
 }
 @GetMapping("/status") public Map<String,Object> status(){var c=office.config();return Map.of("configured",Boolean.TRUE.equals(c.get("enabled"))&&c.get("secret_cipher")!=null);}
 @PostMapping("/{id}/session") @Transactional public Map<String,Object> session(@PathVariable UUID id,@RequestBody Map<String,Object> b,Authentication auth){return office.session(id,auth.getName(),Boolean.TRUE.equals(b.get("mobile")));}
 @GetMapping("/{id}/session/{session}") public Map<String,Object> sessionStatus(@PathVariable UUID id,@PathVariable UUID session,@RequestParam(required=false) UUID saveRequest,Authentication auth){
  ds.row(id,auth.getName(),false,false);var rows=ds.s.db.sql("SELECT m.*,ss.document_id,ss.editor_key,ss.base_revision,ss.current_revision,ss.config_version,ss.closed FROM document_office_member m JOIN document_office_session ss ON ss.id=m.session_id WHERE ss.id=:s AND ss.document_id=:d AND m.actor=:u AND ss.expires_at>now() ORDER BY m.created_at DESC LIMIT 1").param("s",session).param("d",id).param("u",auth.getName()).query().listOfRows();if(rows.isEmpty())throw missing();office.authorize(rows.getFirst());var out=new LinkedHashMap<>(ds.detail(id,auth.getName(),null));out.put("saveConfirmed",saveRequest!=null&&ds.s.db.sql("SELECT count(*) FROM document_office_save WHERE session_id=:id AND request_id=:r").param("id",session).param("r",saveRequest).query(Integer.class).single()>0);return out;
 }
 @PostMapping("/{id}/force-save") @PreAuthorize("hasAuthority('documents:write')") public Map<String,Object> forceSave(@PathVariable UUID id,Authentication auth){
  var d=ds.row(id,auth.getName(),true,false);if(Boolean.TRUE.equals(d.get("archived")))throw missing();var row=ds.s.db.sql("SELECT id,editor_key FROM document_office_session WHERE document_id=:id AND NOT closed AND expires_at>now()").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->missing());office.allEditors((UUID)row.get("id"));String request=UUID.randomUUID().toString();var config=office.config();var result=office.command("forcesave",row.get("editor_key").toString(),config.get("internal_url").toString(),office.secret(config),request);int code=result.get("error") instanceof Number n?n.intValue():-1;
  tx.executeWithoutResult(t->{ds.s.write(auth.getName(),"documents:write",false);ds.row(id,auth.getName(),true,false);ds.s.event("文档中心","document:office-force-save",id,Map.of("code",code));});return Map.of("requestId",request,"accepted",code==0,"unchanged",code==4,"message",code==0?"保存请求已发送，等待编辑服务回传文件":code==4?"没有需要保存的新修改":"编辑服务未接受保存，请稍后重试");
 }
 @PostMapping("/create") @Transactional @PreAuthorize("hasAuthority('documents:write')") public Map<String,Object> create(@RequestBody Map<String,Object> b,Authentication auth)throws Exception{
  var s=ds.s;String actor=auth.getName();s.write(actor,"documents:write",false);s.require(actor,"documents:read");String type=s.text(b.get("type"),10,false);if(!Set.of("docx","xlsx","pptx").contains(type))throw bad("Office 文档类型无效");UUID request=ds.uuid(b.get("requestId"));s.policy.lockCommand("document:"+actor+":"+request);String hash=ds.fingerprint(b);var prior=s.db.sql("SELECT id,fingerprint FROM enterprise_document WHERE owner=:u AND request_id=:r").param("u",actor).param("r",request).query().listOfRows();if(!prior.isEmpty()){if(!hash.equals(prior.getFirst().get("fingerprint")))throw stale();return ds.detail((UUID)prior.getFirst().get("id"),actor,null);}
  UUID category=ds.uuid(b.get("categoryId"));ds.category(category);String title=s.text(b.get("title"),150,false);byte[] bytes;try(var in=new ClassPathResource("documents/blank."+type).getInputStream()){bytes=in.readAllBytes();}UUID file=ds.storeFile(actor,title+"."+type,type,bytes),id=UUID.randomUUID();var input=new HashMap<>(b);input.put("fileId",file.toString());var metadata=ds.metadata(input,actor,null);String scope=s.json.writeValueAsString(ds.privateScope(actor));s.db.sql("INSERT INTO enterprise_document(id,category_id,owner,audience,editors,downloaders,request_id,fingerprint) VALUES(:id,:c,:u,CAST(:scope AS jsonb),CAST(:scope AS jsonb),CAST(:scope AS jsonb),:r,:hash)").param("id",id).param("c",category).param("u",actor).param("scope",scope).param("r",request).param("hash",hash).update();ds.insertRevision(id,1,metadata,actor);ds.event(id,actor,"create",1);return ds.detail(id,actor,null);
 }
}
