package com.xinhuachao.platform.documents;

import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import com.xinhuachao.platform.collaboration.CollaborationSupport;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/documents") @PreAuthorize("hasAuthority('documents:read')")
public class NativeDocumentController {
 final DocumentService ds;final CollaborationSupport s;final TransactionTemplate tx;
 final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build();
 final Semaphore transforms=new Semaphore(4);final String transformUrl,transformKey;
 public NativeDocumentController(DocumentService ds,PlatformTransactionManager tm,@Value("${XHC_DOCUMENT_TRANSFORM_URL:http://127.0.0.1:18181}") String url,@Value("${XHC_DOCUMENT_TRANSFORM_SECRET:}") String key){this.ds=ds;s=ds.s;tx=new TransactionTemplate(tm);transformUrl=url;transformKey=key;}

 @PostMapping("/native") @Transactional @PreAuthorize("hasAuthority('documents:write')")
 public Map<String,Object> create(@RequestBody Map<String,Object> b,Authentication auth){
  String actor=auth.getName();s.write(actor,"documents:write",false);s.require(actor,"documents:read");UUID request=ds.uuid(b.get("requestId"));s.policy.lockCommand("document:"+actor+":"+request);String hash=ds.fingerprint(b);
  var prior=s.db.sql("SELECT id,fingerprint FROM enterprise_document WHERE owner=:u AND request_id=:r").param("u",actor).param("r",request).query().listOfRows();
  if(!prior.isEmpty()){if(!hash.equals(prior.getFirst().get("fingerprint")))throw stale();return ds.detail((UUID)prior.getFirst().get("id"),actor,null);}
  UUID id=UUID.randomUUID(),category=ds.uuid(b.get("categoryId"));ds.category(category);String title=s.text(b.get("title"),150,false);
  var content=Map.of("type","doc","content",List.of(Map.of("type","paragraph")));String json=s.json.writeValueAsString(content);UUID file=ds.storeFile(actor,title+".xhc.json","native",json.getBytes(StandardCharsets.UTF_8));
  var input=new HashMap<>(b);input.put("fileId",file.toString());var metadata=ds.metadata(input,actor,null);String scope=s.json.writeValueAsString(ds.privateScope(actor));
  s.db.sql("INSERT INTO enterprise_document(id,category_id,owner,audience,editors,downloaders,request_id,fingerprint,editor_kind) VALUES(:id,:c,:u,CAST(:scope AS jsonb),CAST(:scope AS jsonb),CAST(:scope AS jsonb),:r,:hash,'NATIVE')").param("id",id).param("c",category).param("u",actor).param("scope",scope).param("r",request).param("hash",hash).update();
  ds.insertRevision(id,1,metadata,actor);s.db.sql("INSERT INTO document_native_state(document_id,epoch,content) VALUES(:id,:epoch,CAST(:content AS jsonb))").param("id",id).param("epoch",UUID.randomUUID()).param("content",json).update();ds.event(id,actor,"create",1);return ds.detail(id,actor,null);
 }
 Map<String,Object> nativeRow(UUID id){return s.db.sql("SELECT *,content::text AS content_json FROM document_native_state WHERE document_id=:id").param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->bad("不是原生云文档"));}
 void active(Map<String,Object> d){if(Boolean.TRUE.equals(d.get("archived")))throw missing();if(!"NATIVE".equals(d.get("editor_kind")))throw bad("不是原生云文档");}
 @GetMapping("/{id}/native") public Map<String,Object> state(@PathVariable UUID id,@RequestParam(required=false) Integer revision,Authentication auth){
  var d=ds.row(id,auth.getName(),false,false);active(d);int v=ds.allowedRevision(d,auth.getName(),revision);boolean edit=ds.editor(d,auth.getName())&&revision==null;var out=new LinkedHashMap<>(ds.detail(id,auth.getName(),revision));
  if(edit){var state=nativeRow(id);out.put("epoch",state.get("epoch"));out.put("stepVersion",state.get("step_version"));out.put("content",s.parse(state.get("content_json")));}
  else {var r=ds.revision(id,v);out.put("content",s.parse(s.db.sql("SELECT convert_from(content,'UTF8') FROM business_file WHERE id=:f").param("f",r.get("file_id")).query(String.class).single()));out.put("canEdit",false);}
  return out;
 }
 @GetMapping("/{id}/native/steps") public Map<String,Object> steps(@PathVariable UUID id,@RequestParam UUID epoch,@RequestParam int since,Authentication auth){
  var d=ds.row(id,auth.getName(),true,false);active(d);var state=nativeRow(id);if(!epoch.equals(state.get("epoch"))||since<0||since>integer(state,"step_version"))throw stale();
  int limit=integer(state,"step_version");String where=" FROM document_native_steps WHERE document_id=:id AND epoch=:epoch AND from_version>=:v AND to_version<=:limit";
  var bounds=s.db.sql("SELECT count(*) AS batches,coalesce(sum(octet_length(steps::text)),0) AS bytes,coalesce(sum(jsonb_array_length(steps)),0) AS total_steps FROM (SELECT steps"+where+" ORDER BY from_version LIMIT 1001) bounded").param("id",id).param("epoch",epoch).param("v",since).param("limit",limit).query().singleRow();
  if(((Number)bounds.get("batches")).longValue()>1000||((Number)bounds.get("bytes")).longValue()>2000000||((Number)bounds.get("total_steps")).longValue()>2000)throw new org.springframework.web.server.ResponseStatusException(HttpStatus.CONFLICT,"离线期间修改较多，请复制未保存内容后重新打开");
  var rows=s.db.sql("SELECT from_version,to_version,steps::text AS steps_json,client_id"+where+" ORDER BY from_version LIMIT 1000").param("id",id).param("epoch",epoch).param("v",since).param("limit",limit).query().listOfRows();
  var steps=new ArrayList<Object>();var clients=new ArrayList<String>();int expected=since;
  for(var r:rows){if(integer(r,"from_version")!=expected)throw stale();var list=s.json.readValue(r.get("steps_json").toString(),List.class);steps.addAll(list);for(Object ignored:list)clients.add(r.get("client_id").toString());expected=integer(r,"to_version");}
  if(expected!=limit)throw stale();
  var people=s.db.sql("SELECT p.actor,u.display_name,max(p.seen_at) AS seen_at FROM document_presence p JOIN app_user u ON u.username=p.actor WHERE p.document_id=:id AND p.seen_at>now()-interval '20 seconds' AND u.enabled GROUP BY p.actor,u.display_name ORDER BY u.display_name LIMIT 50").param("id",id).query().listOfRows();
  return Map.of("steps",steps,"clientIds",clients,"stepVersion",expected,"revision",d.get("current_revision"),"version",d.get("version"),"people",people);
 }
 @PostMapping("/{id}/native/steps") @PreAuthorize("hasAuthority('documents:write')")
 public Map<String,Object> update(@PathVariable UUID id,@RequestBody Map<String,Object> b,Authentication auth){
  String actor=auth.getName();var d=ds.row(id,actor,true,false);active(d);UUID epoch=ds.uuid(b.get("epoch")),request=ds.uuid(b.get("requestId"));String client=s.text(b.get("clientId"),80,false);int from=s.number(b.get("stepVersion"),0,Integer.MAX_VALUE-200);var steps=CollaborationSupport.list(b.get("steps"),200);if(steps.isEmpty())throw bad("没有待保存变更");
  String hash=ds.fingerprint(b);var prior=s.db.sql("SELECT fingerprint FROM document_native_steps WHERE document_id=:id AND actor=:u AND request_id=:r").param("id",id).param("u",actor).param("r",request).query(String.class).optional();
  if(prior.isPresent()){if(!hash.equals(prior.get()))throw stale();return steps(id,epoch,from,auth);}
  if(s.db.sql("SELECT count(*) FROM document_presence WHERE document_id=:id AND client_id=:client AND actor=:u").param("id",id).param("client",client).param("u",actor).query(Integer.class).single()!=1)throw bad("请重新连接协作文档");
  if(s.db.sql("SELECT count(*) FROM document_native_steps WHERE document_id=:id AND client_id=:client AND actor<>:u").param("id",id).param("client",client).param("u",actor).query(Integer.class).single()>0)throw bad("协作客户端已被其他人员占用");
  var state=nativeRow(id);if(!epoch.equals(state.get("epoch"))||from!=integer(state,"step_version"))throw stale();
  Map<String,Object> content=transform(id,s.parse(state.get("content_json")),steps);String json=s.json.writeValueAsString(content);
  tx.executeWithoutResult(t->{s.write(actor,"documents:write",false);var current=ds.row(id,actor,true,true);active(current);var committed=s.db.sql("SELECT fingerprint FROM document_native_steps WHERE document_id=:id AND actor=:u AND request_id=:r").param("id",id).param("u",actor).param("r",request).query(String.class).optional();if(committed.isPresent()){if(!hash.equals(committed.get()))throw stale();return;}var latest=nativeRow(id);if(!epoch.equals(latest.get("epoch"))||from!=integer(latest,"step_version"))throw stale();
   validateAssets(id,content);int revision=integer(current,"current_revision")+1;var old=ds.revision(id,integer(current,"current_revision"));UUID file=ds.storeFile(actor,old.get("title")+".xhc.json","native",json.getBytes(StandardCharsets.UTF_8));
   ds.insertRevision(id,revision,Map.of("title",old.get("title"),"description",old.get("description"),"tags",old.get("tags_json"),"file",file,"note","协作自动保存"),actor);
   s.db.sql("INSERT INTO document_native_steps(document_id,epoch,from_version,to_version,steps,client_id,actor,request_id,fingerprint,revision) VALUES(:id,:e,:v,:next,CAST(:steps AS jsonb),:client,:u,:request,:hash,:r)").param("id",id).param("e",epoch).param("v",from).param("next",from+steps.size()).param("steps",s.json.writeValueAsString(steps)).param("client",client).param("u",actor).param("request",request).param("hash",hash).param("r",revision).update();
   s.db.sql("UPDATE document_native_state SET content=CAST(:content AS jsonb),step_version=:next,updated_at=now() WHERE document_id=:id").param("content",json).param("next",from+steps.size()).param("id",id).update();
   s.db.sql("UPDATE enterprise_document SET current_revision=:r,version=version+1,updated_at=now() WHERE id=:id").param("r",revision).param("id",id).update();ds.event(id,actor,"collaborative-save",revision);
  });return steps(id,epoch,from,auth);
 }
 Map<String,Object> transform(UUID id,Map<String,Object> content,List<?> steps){
  if(transformKey.length()<32)throw new org.springframework.web.server.ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"文档计算服务尚未配置");
  if(!transforms.tryAcquire())throw new org.springframework.web.server.ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"文档保存繁忙，稍后自动重试");
  try{String payload=s.json.writeValueAsString(Map.of("id",id,"content",content,"steps",steps));if(payload.length()>1800000)throw bad("文档内容过大");var request=HttpRequest.newBuilder(URI.create(transformUrl+"/transform")).timeout(Duration.ofSeconds(4)).header("Content-Type","application/json").header("X-Transform-Key",transformKey).POST(HttpRequest.BodyPublishers.ofString(payload)).build();
   var response=http.send(request,HttpResponse.BodyHandlers.ofString());if(response.statusCode()!=200)throw bad("文档结构或操作无效，请同步后重试");return CollaborationSupport.map(s.parse(response.body()).get("content"));
  }catch(org.springframework.web.server.ResponseStatusException e){throw e;}catch(Exception e){throw new org.springframework.web.server.ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"文档保存服务暂不可用，未保存内容仍在编辑器中");}finally{transforms.release();}
 }
 void validateAssets(UUID id,Map<String,Object> node){if("image".equals(node.get("type"))){String src=Objects.toString(CollaborationSupport.map(node.get("attrs")).get("src"),"");UUID file=ds.uuid(src.substring(src.lastIndexOf('/')+1));if(s.db.sql("SELECT count(*) FROM document_asset WHERE document_id=:id AND file_id=:f").param("id",id).param("f",file).query(Integer.class).single()!=1)throw bad("图片不属于当前文档");}for(Object child:CollaborationSupport.list(node.getOrDefault("content",List.of()),12000))validateAssets(id,CollaborationSupport.map(child));}
 @PutMapping("/{id}/presence") @Transactional @PreAuthorize("hasAuthority('documents:write')") public Map<String,Object> presence(@PathVariable UUID id,@RequestBody Map<String,Object> b,Authentication auth){
  s.write(auth.getName(),"documents:write",false);var d=ds.row(id,auth.getName(),true,true);if(Boolean.TRUE.equals(d.get("archived")))throw missing();String client=s.text(b.get("clientId"),80,false);
  s.db.sql("DELETE FROM document_presence WHERE document_id=:id AND seen_at<now()-interval '1 day'").param("id",id).update();
  if(Boolean.TRUE.equals(b.get("leave")))s.db.sql("DELETE FROM document_presence WHERE document_id=:id AND client_id=:c AND actor=:u").param("id",id).param("c",client).param("u",auth.getName()).update();
  else if(s.db.sql("INSERT INTO document_presence(document_id,client_id,actor) VALUES(:id,:c,:u) ON CONFLICT(document_id,client_id) DO UPDATE SET seen_at=now() WHERE document_presence.actor=EXCLUDED.actor").param("id",id).param("c",client).param("u",auth.getName()).update()!=1)throw bad("协作客户端已被其他人员占用");
  s.event("文档中心","document:presence",id,Map.of("leave",Boolean.TRUE.equals(b.get("leave"))));return Map.of("ok",true);
 }
 @PostMapping("/{id}/assets") @Transactional @PreAuthorize("hasAuthority('documents:write')") public Map<String,Object> asset(@PathVariable UUID id,@RequestParam("file") MultipartFile file,Authentication auth)throws Exception{
  s.write(auth.getName(),"documents:write",false);var d=ds.row(id,auth.getName(),true,true);active(d);if(file.getSize()<1||file.getSize()>5242880)throw bad("图片不得超过 5 MB");String name=Objects.toString(file.getOriginalFilename(),"");if(name.length()>180||name.contains("/")||name.contains("\\"))throw bad("图片名称无效");byte[] bytes=file.getBytes();String type=DocumentPreview.type(name,bytes);if(!Set.of("png","jpeg").contains(type))throw bad("只支持 PNG、JPEG 图片");
  s.policy.lockCommand("document-upload:"+auth.getName());if(s.db.sql("SELECT count(*) FROM business_file WHERE owner=:u AND created_at>now()-interval '1 day' AND origin='UPLOAD'").param("u",auth.getName()).query(Integer.class).single()>=200)throw bad("今日上传数量已达上限");
  UUID fid=ds.storeFile(auth.getName(),name,type,bytes);s.db.sql("INSERT INTO document_asset(document_id,file_id) VALUES(:id,:f)").param("id",id).param("f",fid).update();ds.event(id,auth.getName(),"image-upload",integer(d,"current_revision"));return Map.of("url","/api/documents/"+id+"/assets/"+fid);
 }
 @GetMapping("/{id}/assets/{file}") public ResponseEntity<byte[]> image(@PathVariable UUID id,@PathVariable UUID file,Authentication auth){
  var d=ds.row(id,auth.getName(),false,false);active(d);int v=ds.allowedRevision(d,auth.getName(),null);boolean editor=ds.editor(d,auth.getName());var f=s.db.sql("SELECT f.name,f.content,f.media_type FROM document_asset a JOIN business_file f ON f.id=a.file_id WHERE a.document_id=:id AND a.file_id=:f").param("id",id).param("f",file).query().listOfRows().stream().findFirst().orElseThrow(()->missing());
  if(!editor){String reference="/api/documents/"+id+"/assets/"+file;if(s.db.sql("SELECT count(*) FROM document_revision r JOIN business_file f ON f.id=r.file_id WHERE r.document_id=:id AND EXISTS(SELECT 1 FROM document_publication p WHERE p.document_id=r.document_id AND p.revision=r.revision) AND position(:ref in convert_from(f.content,'UTF8'))>0").param("id",id).param("ref",reference).query(Integer.class).single()==0)throw missing();}
  return ResponseEntity.ok().header("Cache-Control","no-store").header("X-Content-Type-Options","nosniff").contentType(MediaType.parseMediaType("image/"+f.get("media_type"))).body((byte[])f.get("content"));
 }
}
