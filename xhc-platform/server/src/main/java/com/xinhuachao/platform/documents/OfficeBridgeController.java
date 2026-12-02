package com.xinhuachao.platform.documents;
import java.util.*;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.Semaphore;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;
import org.springframework.http.MediaType;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.AuditContext;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

/** Dedicated signed machine callbacks. No browser session or broad anonymous API admission. */
@RestController @RequestMapping("/api/documents/office-bridge/{session}")
public class OfficeBridgeController {
 final OfficeDocumentService office;final DocumentService ds;final TransactionTemplate tx;final Semaphore downloads=new Semaphore(2);
 public OfficeBridgeController(OfficeDocumentService office,PlatformTransactionManager tm){this.office=office;ds=office.ds;tx=new TransactionTemplate(tm);}
 @GetMapping("/file") public ResponseEntity<byte[]> file(@PathVariable UUID session,@RequestParam String ticket){
  var m=office.member(session,ticket);var r=ds.revision((UUID)m.get("document_id"),integer(m,"base_revision"));var file=ds.s.db.sql("SELECT content FROM business_file WHERE id=:id AND purpose='DOCUMENT'").param("id",r.get("file_id")).query(byte[].class).single();
  tx.executeWithoutResult(t->{ds.s.policy.lockUse();office.member(session,ticket);});AuditContext.detail("delegatedActor",m.get("actor"));return ResponseEntity.ok().contentType(MediaType.APPLICATION_OCTET_STREAM).header("Cache-Control","no-store").header("X-Content-Type-Options","nosniff").body(file);
 }
 @PostMapping("/callback") public Map<String,Object> callback(@PathVariable UUID session,@RequestParam String ticket,@RequestHeader(value="Authorization",required=false) String authorization,@RequestBody Map<String,Object> body)throws Exception{
  var config=office.config();String key=office.secret(config);String jwt=authorization!=null?authorization:Objects.toString(body.get("token"),null);var signed=office.verify(jwt,key);if(signed.get("payload") instanceof Map<?,?>)signed=ds.s.parse(ds.s.json.writeValueAsString(signed.get("payload")));
  for(String field:List.of("key","status","url","users","filetype","forcesavetype","userdata"))if(!Objects.equals(body.get(field),signed.get(field)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"回调内容与签名不一致");
  var canonical=new TreeMap<String,Object>(body);canonical.remove("token");String callbackHash=ds.fingerprint(canonical);
  if(ds.s.db.sql("SELECT count(*) FROM document_office_callback WHERE session_id=:id AND fingerprint=:hash").param("id",session).param("hash",callbackHash).query(Integer.class).single()>0)return Map.of("error",0);
  var m=office.member(session,ticket);if(!Objects.equals(m.get("editor_key"),body.get("key")))throw missing();int status=ds.s.number(body.get("status"),1,7);UUID id=(UUID)m.get("document_id");String actor=m.get("actor").toString();
  if(!Set.of(2,6).contains(status)){String actual=actor;try(var context=AuditContext.system("system:onlyoffice",actual)){tx.executeWithoutResult(t->{ds.s.policy.lockUse();office.member(session,ticket);if(status==4&&Boolean.TRUE.equals(m.get("can_edit")))ds.s.db.sql("UPDATE document_office_session SET closed=true WHERE id=:id").param("id",session).update();ds.s.event("文档中心","document:office-status",id,Map.of("status",status));});}return Map.of("error",0);}
  if(!Boolean.TRUE.equals(m.get("can_edit")))throw missing();office.allEditors(session);
  if(!(body.get("users") instanceof List<?> users)||users.isEmpty()||users.size()>50)throw bad("保存回调缺少编辑人");actor=Objects.toString(users.getFirst(),"");String actual=actor;
  if(ds.s.db.sql("SELECT count(*) FROM document_office_member WHERE session_id=:id AND actor=:u AND can_edit").param("id",session).param("u",actor).query(Integer.class).single()==0)throw missing();
  URI url;try{url=URI.create(Objects.toString(body.get("url"),""));URI allowed=URI.create(config.get("internal_url").toString());if(!Objects.equals(url.getScheme(),allowed.getScheme())||!Objects.equals(url.getAuthority(),allowed.getAuthority())||url.getRawUserInfo()!=null||url.getRawFragment()!=null||!url.getPath().startsWith("/cache/files/")||url.getPath().contains(".."))throw bad("回传文件不在登记的文档服务内");}catch(IllegalArgumentException e){throw bad("回传文件地址无效");}
  if(!downloads.tryAcquire())throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"文档保存繁忙，请重试回调");byte[] bytes;
  try{var response=office.http.send(HttpRequest.newBuilder(url).timeout(Duration.ofSeconds(10)).GET().build(),HttpResponse.BodyHandlers.ofInputStream());try(var input=response.body()){if(response.statusCode()!=200)throw bad("编辑后的文件尚未可用");bytes=input.readNBytes(10485761);if(bytes.length<1||bytes.length>10485760)throw bad("编辑后的文件超过 10 MB");}}finally{downloads.release();}
  String name=ds.revision(id,integer(m,"base_revision")).get("file_name").toString();String type=DocumentPreview.type(name,bytes);if(!Set.of("docx","xlsx","pptx").contains(type)||body.get("filetype")!=null&&!type.equals(body.get("filetype")))throw bad("回传文件类型与原件不一致");String digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
  try(var context=AuditContext.system("system:onlyoffice",actual)){
   tx.executeWithoutResult(t->{ds.s.policy.lockUse();ds.s.policy.lockCommand("office-callback:"+session);if(ds.s.db.sql("SELECT count(*) FROM document_office_callback WHERE session_id=:id AND fingerprint=:hash").param("id",session).param("hash",callbackHash).query(Integer.class).single()>0)return;ds.s.write(actual,"documents:write",false);var current=ds.row(id,actual,true,true);office.member(session,ticket);office.allEditors(session);
    var prior=ds.s.db.sql("SELECT revision FROM document_office_save WHERE session_id=:id AND fingerprint=:hash").param("id",session).param("hash",callbackHash).query(Integer.class).optional();
    if(prior.isEmpty()){int v=integer(current,"current_revision")+1;var old=ds.revision(id,integer(current,"current_revision"));UUID file=ds.storeFile(actual,name,type,bytes);ds.insertRevision(id,v,Map.of("title",old.get("title"),"description",old.get("description"),"tags",old.get("tags_json"),"file",file,"note","Office 在线编辑保存"),actual);ds.s.db.sql("UPDATE enterprise_document SET current_revision=:v,version=version+1,updated_at=now() WHERE id=:id").param("v",v).param("id",id).update();ds.s.db.sql("UPDATE document_office_session SET current_revision=:v WHERE id=:id").param("v",v).param("id",session).update();ds.s.db.sql("INSERT INTO document_office_save(session_id,fingerprint,revision,actor,request_id) VALUES(:id,:hash,:v,:u,:request)").param("id",session).param("hash",callbackHash).param("v",v).param("u",actual).param("request",body.get("userdata")==null?null:ds.uuid(body.get("userdata"))).update();ds.event(id,actual,"office-save",v);}
    ds.s.db.sql("INSERT INTO document_office_callback(session_id,fingerprint) VALUES(:id,:hash) ON CONFLICT DO NOTHING").param("id",session).param("hash",callbackHash).update();
    if(status==2)ds.s.db.sql("UPDATE document_office_session SET closed=true WHERE id=:id").param("id",session).update();
   });
  }return Map.of("error",0);
 }
}
