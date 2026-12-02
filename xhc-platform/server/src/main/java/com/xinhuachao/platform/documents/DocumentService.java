package com.xinhuachao.platform.documents;

import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.stereotype.Service;
import com.xinhuachao.platform.collaboration.CollaborationSupport;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.audienceSql;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

@Service
public class DocumentService {
 public final CollaborationSupport s;
 public DocumentService(CollaborationSupport s){this.s=s;}
 public String editorSql(){return audienceSql("d.editors",":u");}
 public String readSql(){return audienceSql("d.audience",":u");}
 public String visibleSql(){return readSql()+" AND (d.published_revision IS NOT NULL OR "+editorSql()+")";}
 public Map<String,Object> row(UUID id,String actor,boolean edit,boolean lock){
  s.require(actor,"documents:read");boolean writable=s.policy.permissions(actor).contains("documents:write");if(edit)s.require(actor,"documents:write");
  return s.db.sql("SELECT d.*,d.audience::text AS audience_json,d.editors::text AS editors_json,d.downloaders::text AS downloaders_json FROM enterprise_document d WHERE d.id=:id AND "+readSql()+" AND "+(edit?editorSql():"(d.published_revision IS NOT NULL OR ("+writable+" AND "+editorSql()+"))")+(lock?" FOR UPDATE":"")).param("u",actor).param("id",id).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);
 }
 public boolean editor(Map<String,Object> d,String actor){return s.policy.permissions(actor).contains("documents:write")&&s.matches(d.get("editors_json"),actor);}
 public boolean downloader(Map<String,Object> d,String actor){return !Boolean.TRUE.equals(d.get("archived"))&&s.policy.permissions(actor).contains("documents:download")&&s.matches(d.get("downloaders_json"),actor);}
 public Map<String,Object> revision(UUID id,int revision){return s.db.sql("SELECT r.*,r.tags::text AS tags_json,f.name AS file_name,f.size,f.sha256 FROM document_revision r JOIN business_file f ON f.id=r.file_id WHERE r.document_id=:id AND r.revision=:v").param("id",id).param("v",revision).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);}
 public int allowedRevision(Map<String,Object> d,String actor,Integer requested){
  boolean edit=editor(d,actor);if(Boolean.TRUE.equals(d.get("archived"))&&!edit)throw missing();
  int v=requested==null?integer(d,edit?"current_revision":"published_revision"):requested;
  if(!edit&&s.db.sql("SELECT count(*) FROM document_publication WHERE document_id=:id AND revision=:v").param("id",d.get("id")).param("v",v).query(Integer.class).single()!=1)throw missing();
  return v;
 }
 public Map<String,Object> detail(UUID id,String actor,Integer revision){var d=row(id,actor,false,false);int v=allowedRevision(d,actor,revision);var r=revision(id,v);var out=new LinkedHashMap<String,Object>();for(String k:List.of("id","editor_kind","category_id","owner","version","published_revision","archived","created_at","updated_at"))out.put(k,d.get(k));
  boolean edit=editor(d,actor);out.put("current_revision",edit?d.get("current_revision"):d.get("published_revision"));for(String k:List.of("revision","title","description","file_id","file_name","size","sha256","note","actor"))out.put(k,r.get(k));out.put("tags",s.json.readValue(r.get("tags_json").toString(),List.class));out.put("canEdit",edit);out.put("canDownload",downloader(d,actor));out.put("canPublish",edit&&s.policy.permissions(actor).contains("documents:publish"));out.put("canShare",edit&&s.policy.permissions(actor).contains("documents:share"));
  if(edit)for(String k:List.of("audience","editors","downloaders"))out.put(k,s.json.readValue(d.get(k+"_json").toString(),List.class));return out;
 }
 public UUID uuid(Object raw){try{return UUID.fromString(String.valueOf(raw));}catch(Exception e){throw bad("对象标识无效");}}
 public void category(UUID id){if(s.db.sql("SELECT count(*) FROM engine_category WHERE kind='documents' AND id=:id AND deleted_at IS NULL").param("id",id).query(Integer.class).single()!=1)throw bad("请先建立并选择文档分类");}
 public Map<String,Object> metadata(Map<String,Object> body,String actor,UUID doc){
  var p=new HashMap<String,Object>();p.put("title",s.text(body.get("title"),150,false));p.put("description",s.text(body.getOrDefault("description",""),2000,true));p.put("note",s.text(body.getOrDefault("note",""),300,true));
  var tags=new LinkedHashSet<String>();for(Object t:CollaborationSupport.list(body.getOrDefault("tags",List.of()),12))tags.add(s.text(t,30,false));p.put("tags",s.json.writeValueAsString(tags));UUID file=uuid(body.get("fileId"));
  if(s.db.sql("SELECT count(*) FROM business_file f WHERE f.id=:f AND f.purpose='DOCUMENT' AND ((f.owner=:u AND NOT EXISTS(SELECT 1 FROM document_revision used WHERE used.file_id=f.id)) OR EXISTS(SELECT 1 FROM document_revision r WHERE r.document_id=:doc AND r.file_id=f.id))").param("f",file).param("u",actor).param("doc",doc).query(Integer.class).single()!=1)throw bad("文件不存在或无权使用，请上传文档原件");p.put("file",file);return p;
 }
 public void insertRevision(UUID id,int revision,Map<String,Object> p,String actor){s.db.sql("INSERT INTO document_revision(document_id,revision,title,description,tags,file_id,note,actor) VALUES(:id,:v,:title,:description,CAST(:tags AS jsonb),:file,:note,:u)").params(p).param("id",id).param("v",revision).param("u",actor).update();}
 public void event(UUID id,String actor,String action,int revision){s.db.sql("INSERT INTO document_event(document_id,revision,action,actor) VALUES(:id,:v,:a,:u)").param("id",id).param("v",revision).param("a",action).param("u",actor).update();s.event("文档中心","document:"+action,id,Map.of("revision",revision,"contentOmitted",true));}
 public List<Map<String,Object>> privateScope(String actor){return List.of(Map.of("type","USER","id",actor,"descendants",false,"minLevel",0,"maxLevel",100));}
 public String fingerprint(Object body){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.json.writeValueAsString(body).getBytes(StandardCharsets.UTF_8)));}catch(Exception ex){throw new IllegalStateException(ex);}}
 public UUID storeFile(String actor,String name,String type,byte[] bytes){
  try{UUID id=UUID.randomUUID();String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));s.db.sql("INSERT INTO business_file(id,owner,name,media_type,size,content,sha256,purpose,origin) VALUES(:id,:u,:n,:t,:size,:bytes,:hash,'DOCUMENT',:origin)").param("id",id).param("u",actor).param("n",name).param("t",type).param("origin",Set.of("native","docx","xlsx","pptx").contains(type)?"EDITOR":"UPLOAD").param("size",bytes.length).param("bytes",bytes).param("hash",hash).update();return id;}catch(java.security.NoSuchAlgorithmException ex){throw new IllegalStateException(ex);}
 }
 public void resetNative(UUID id,Object file){String content=s.db.sql("SELECT convert_from(content,'UTF8') FROM business_file WHERE id=:f AND media_type='native'").param("f",file).query(String.class).optional().orElseThrow(()->bad("云文档不可替换为其他文件类型"));s.db.sql("UPDATE document_native_state SET epoch=:e,step_version=0,content=CAST(:c AS jsonb),updated_at=now() WHERE document_id=:id").param("e",UUID.randomUUID()).param("c",content).param("id",id).update();}
 public void closeOffice(UUID id){s.db.sql("UPDATE document_office_session SET closed=true WHERE document_id=:id AND NOT closed").param("id",id).update();}

}
