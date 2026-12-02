package com.xinhuachao.platform.models;
import java.util.*;
import java.security.MessageDigest;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.*;
import org.springframework.web.multipart.MultipartFile;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController public class BusinessFileController {
 final com.xinhuachao.platform.workflow.FlowHandledService handled;final ModelService s;final ModelAccessService access;final com.xinhuachao.platform.workflow.FlowService flows;public BusinessFileController(ModelService s,ModelAccessService access,com.xinhuachao.platform.workflow.FlowService flows,com.xinhuachao.platform.workflow.FlowHandledService handled){this.handled=handled;this.s=s;this.access=access;this.flows=flows;}
 @GetMapping("/api/directory/options") @PreAuthorize("hasAuthority('directory:select')")
 public Map<String,Object> directory(@RequestParam(defaultValue="") String q){if(q.length()>100)throw ModelSchema.bad("查询过长");return Map.of("people",s.db.sql("SELECT username AS id,display_name AS label FROM app_user WHERE enabled AND (:empty OR strpos(lower(display_name),lower(:q))>0 OR strpos(lower(username),lower(:q))>0) ORDER BY display_name LIMIT 100").param("empty",q.isBlank()).param("q",q).query().listOfRows(),"departments",s.db.sql("SELECT id,name AS label FROM org_unit WHERE enabled AND (:empty OR strpos(lower(name),lower(:q))>0) ORDER BY name LIMIT 100").param("empty",q.isBlank()).param("q",q).query().listOfRows());}
 @GetMapping("/api/directory/page") @PreAuthorize("hasAuthority('directory:select')")
 public Map<String,Object> directoryPage(@RequestParam(defaultValue="person") String kind,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize){
  if(q.length()>100)throw ModelSchema.bad("查询过长");boolean person=kind.equals("person");if(!person&&!kind.equals("department"))throw ModelSchema.bad("目录类型无效");
  return com.xinhuachao.platform.common.Pages.query(s.db,person?"username AS id,display_name AS label":"id,name AS label",person?"FROM app_user WHERE enabled AND (:q='' OR strpos(lower(display_name || ' ' || username),lower(:q))>0)":"FROM org_unit WHERE enabled AND (:q='' OR strpos(lower(name),lower(:q))>0)",person?"display_name,username":"name,id",Map.of("q",q.trim()),page,pageSize);
 }
 @PostMapping("/api/files") @PreAuthorize("hasAuthority('files:upload')") @Transactional
 public Map<String,Object> upload(@RequestParam("file") MultipartFile file,Authentication auth)throws Exception{
  s.policy.lockUse();s.require(auth.getName(),"files:upload");String name=Objects.toString(file.getOriginalFilename(),"");if(name.isBlank()||name.length()>180||name.contains("/")||name.contains("\\")||name.chars().anyMatch(c->c<32)||file.getSize()<1||file.getSize()>10485760)throw ModelSchema.bad("附件名称无效或超过 10 MB");
  String ext=name.substring(name.lastIndexOf('.')+1).toLowerCase(Locale.ROOT);if(!Set.of("pdf","png","jpg","jpeg","txt","csv","xlsx","docx").contains(ext))throw ModelSchema.bad("支持 PDF、图片、文本、CSV、Word 和 Excel 文档");
  if(s.db.sql("SELECT count(*) FROM business_file WHERE owner=:u AND created_at>now()-interval '1 day' AND origin='UPLOAD'").param("u",auth.getName()).query(Integer.class).single()>=200)throw ModelSchema.bad("今日附件上传数量已达上限");
  byte[] bytes=file.getBytes();UUID id=UUID.randomUUID();String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
  s.db.sql("INSERT INTO business_file(id,owner,name,media_type,size,content,sha256) VALUES (:id,:u,:name,'application/octet-stream',:size,:content,:hash)").param("id",id).param("u",auth.getName()).param("name",name).param("size",bytes.length).param("content",bytes).param("hash",hash).update();
  s.audit.record(op("business","业务附件","file:upload","上传业务附件","file",id.toString()),"业务附件",List.of(),Map.of("bytes",bytes.length,"extension",ext));return Map.of("id",id,"label",name);
 }
 @GetMapping("/api/files/{id}") public ResponseEntity<byte[]> download(@PathVariable UUID id,@RequestParam(required=false) UUID record,@RequestParam(required=false) UUID run,@RequestParam(required=false) String taskId,@RequestParam(required=false) Long decisionId,Authentication auth){
  var rows=s.db.sql("SELECT * FROM business_file WHERE purpose='BUSINESS' AND id=:id").param("id",id).query().listOfRows();if(rows.isEmpty())throw ModelService.missing();var f=rows.getFirst();boolean allowed=f.get("owner").equals(auth.getName())&&s.policy.permissions(auth.getName()).contains("files:upload");
  if(decisionId!=null||run!=null){var detail=decisionId!=null?handled.detail(decisionId,auth.getName()):flows.detail(run,auth.getName(),taskId);var data=ModelSchema.cast(detail.get("data"));if(ModelAttachments.contains(ModelSchema.cast(detail.get("schema")),data,id.toString()))allowed=true;}
  else if(record!=null){var links=s.db.sql("SELECT r.model_id,l.field_key FROM record_file l JOIN model_record r ON r.id=l.record_id WHERE l.record_id=:r AND l.file_id=:f").param("r",record).param("f",id).query().listOfRows();if(!links.isEmpty()){var link=links.getFirst();access.record((String)link.get("model_id"),record,auth.getName(),false,false);var rights=access.fields((String)link.get("model_id"),auth.getName());allowed=links.stream().anyMatch(x->!"HIDDEN".equals(rights.get(x.get("field_key"))));}}
  if(!allowed)throw ModelService.missing();return ResponseEntity.ok().header("X-Content-Type-Options","nosniff").header("Cache-Control","no-store").header(HttpHeaders.CONTENT_DISPOSITION,ContentDisposition.attachment().filename((String)f.get("name"),java.nio.charset.StandardCharsets.UTF_8).build().toString()).contentType(MediaType.APPLICATION_OCTET_STREAM).body((byte[])f.get("content"));
 }
}
