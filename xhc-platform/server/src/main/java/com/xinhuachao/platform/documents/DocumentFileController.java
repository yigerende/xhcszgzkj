package com.xinhuachao.platform.documents;

import java.util.*;
import java.util.concurrent.Semaphore;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.*;
import org.springframework.web.multipart.MultipartFile;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.missing;

@RestController @RequestMapping("/api/documents")
public class DocumentFileController {
 final org.springframework.transaction.support.TransactionTemplate tx;final DocumentService ds;final Semaphore previewSlots=new Semaphore(2);
 public DocumentFileController(DocumentService ds,org.springframework.transaction.PlatformTransactionManager tm){this.ds=ds;this.tx=new org.springframework.transaction.support.TransactionTemplate(tm);}
 @PostMapping("/upload") @PreAuthorize("hasAuthority('documents:write')") @Transactional
 public Map<String,Object> upload(@RequestParam("file") MultipartFile file,Authentication auth)throws Exception{
  var s=ds.s;s.write(auth.getName(),"documents:write",false);s.require(auth.getName(),"documents:read");String name=Objects.toString(file.getOriginalFilename(),"");if(name.isBlank()||name.length()>180||name.contains("/")||name.contains("\\")||name.chars().anyMatch(c->c<32)||file.getSize()<1||file.getSize()>10485760)throw bad("文件名无效或超过 10 MB");
  s.policy.lockCommand("document-upload:"+auth.getName());if(s.db.sql("SELECT count(*) FROM business_file WHERE owner=:u AND created_at>now()-interval '1 day' AND origin='UPLOAD'").param("u",auth.getName()).query(Integer.class).single()>=200)throw bad("今日文件上传数量已达 200 个");
  byte[] bytes=file.getBytes();String type=DocumentPreview.type(name,bytes);UUID id=UUID.randomUUID();String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));s.db.sql("INSERT INTO business_file(id,owner,name,media_type,size,content,sha256,purpose) VALUES(:id,:u,:n,:type,:size,:bytes,:hash,'DOCUMENT')").param("id",id).param("u",auth.getName()).param("n",name).param("type",type).param("size",bytes.length).param("bytes",bytes).param("hash",hash).update();s.event("文档中心","document:upload",id,Map.of("bytes",bytes.length,"type",type));return Map.of("id",id,"name",name,"size",bytes.length,"type",type);
 }
 Map<String,Object> file(UUID id,String actor,Integer revision){var d=ds.row(id,actor,false,false);if(Boolean.TRUE.equals(d.get("archived")))throw missing();int v=ds.allowedRevision(d,actor,revision);var r=ds.revision(id,v);return ds.s.db.sql("SELECT name,content,media_type FROM business_file WHERE id=:id AND purpose='DOCUMENT'").param("id",r.get("file_id")).query().singleRow();}
 @GetMapping("/{id}/preview") @PreAuthorize("hasAuthority('documents:read')") public Map<String,Object> preview(@PathVariable UUID id,@RequestParam(required=false) Integer revision,Authentication auth){
  if(!previewSlots.tryAcquire())throw new org.springframework.web.server.ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"文档预览繁忙，请稍后重试");try{var f=file(id,auth.getName(),revision);var rendered="native".equals(f.get("media_type"))?Map.<String,Object>of("kind","native","content",ds.s.parse(new String((byte[])f.get("content"),StandardCharsets.UTF_8))):DocumentPreview.render((String)f.get("media_type"),(byte[])f.get("content"));tx.executeWithoutResult(t->{ds.s.policy.lockUse();fileAuthorization(id,auth.getName(),revision);});return rendered;}finally{previewSlots.release();}
 }
 void fileAuthorization(UUID id,String actor,Integer revision){ds.s.policy.permissions(actor);var d=ds.row(id,actor,false,false);if(Boolean.TRUE.equals(d.get("archived")))throw missing();ds.allowedRevision(d,actor,revision);}
 @GetMapping("/{id}/content") @PreAuthorize("hasAuthority('documents:read')") public ResponseEntity<byte[]> content(@PathVariable UUID id,@RequestParam(required=false) Integer revision,@RequestParam(defaultValue="false") boolean download,Authentication auth){
  var f=file(id,auth.getName(),revision);if(download&&!ds.downloader(ds.row(id,auth.getName(),false,false),auth.getName()))throw missing();String type=(String)f.get("media_type");if(!download&&!Set.of("pdf","png","jpeg").contains(type))throw bad("此格式请使用内容预览");String mime=download?"application/octet-stream":type.equals("pdf")?"application/pdf":"image/"+type;
  return ResponseEntity.ok().header("Cache-Control","no-store").header("X-Content-Type-Options","nosniff").header("Content-Security-Policy","default-src 'none'; sandbox").header(HttpHeaders.CONTENT_DISPOSITION,(download?ContentDisposition.attachment():ContentDisposition.inline()).filename((String)f.get("name"),StandardCharsets.UTF_8).build().toString()).contentType(MediaType.parseMediaType(mime)).body((byte[])f.get("content"));
 }
}
