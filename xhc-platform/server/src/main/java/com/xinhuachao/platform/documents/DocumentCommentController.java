package com.xinhuachao.platform.documents;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.*;

@RestController @RequestMapping("/api/documents/{id}/comments") @PreAuthorize("hasAuthority('documents:read')")
public class DocumentCommentController {
 final DocumentService ds;
 public DocumentCommentController(DocumentService ds){this.ds=ds;}
 @GetMapping public Map<String,Object> list(@PathVariable UUID id,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){
  var d=ds.row(id,auth.getName(),false,false);ds.allowedRevision(d,auth.getName(),null);if(Boolean.TRUE.equals(d.get("archived")))throw missing();
  return Pages.query(ds.s.db,"c.id,c.revision,c.actor,u.display_name,c.body,c.quote,c.resolved,c.version,c.created_at","FROM document_comment c JOIN app_user u ON u.username=c.actor WHERE c.document_id=:id AND NOT c.deleted AND (:editor OR EXISTS(SELECT 1 FROM document_publication p WHERE p.document_id=c.document_id AND p.revision=c.revision))","c.created_at DESC,c.id",Map.of("id",id,"editor",ds.editor(d,auth.getName())),page,pageSize);
 }
 @PostMapping @Transactional @PreAuthorize("hasAuthority('documents:comment')") public Map<String,Object> create(@PathVariable UUID id,@RequestBody Map<String,Object> b,Authentication auth){
  var s=ds.s;String actor=auth.getName();s.write(actor,"documents:comment",false);var d=ds.row(id,actor,false,true);if(Boolean.TRUE.equals(d.get("archived")))throw missing();int revision=s.number(b.get("revision"),1,Integer.MAX_VALUE);ds.allowedRevision(d,actor,revision);ds.revision(id,revision);UUID request=ds.uuid(b.get("requestId"));String text=s.text(b.get("body"),3000,false),quote=s.text(b.getOrDefault("quote",""),500,true);
  var old=s.db.sql("SELECT id,body,quote,revision FROM document_comment WHERE document_id=:id AND actor=:u AND request_id=:r").param("id",id).param("u",actor).param("r",request).query().listOfRows();if(!old.isEmpty()){var row=old.getFirst();if(!text.equals(row.get("body"))||!quote.equals(row.get("quote"))||revision!=integer(row,"revision"))throw stale();return Map.of("id",row.get("id"));}
  UUID comment=UUID.randomUUID();s.db.sql("INSERT INTO document_comment(id,document_id,revision,actor,body,quote,request_id) VALUES(:c,:id,:v,:u,:body,:quote,:r)").param("c",comment).param("id",id).param("v",revision).param("u",actor).param("body",text).param("quote",quote).param("r",request).update();ds.event(id,actor,"comment",revision);return Map.of("id",comment);
 }
 @PostMapping("/{comment}") @Transactional @PreAuthorize("hasAuthority('documents:comment')") public Map<String,Object> change(@PathVariable UUID id,@PathVariable UUID comment,@RequestBody Map<String,Object> b,Authentication auth){
  var s=ds.s;String actor=auth.getName();s.write(actor,"documents:comment",false);var d=ds.row(id,actor,false,true);if(Boolean.TRUE.equals(d.get("archived")))throw missing();var c=s.db.sql("SELECT * FROM document_comment WHERE id=:c AND document_id=:id AND NOT deleted FOR UPDATE").param("c",comment).param("id",id).query().listOfRows().stream().findFirst().orElseThrow(()->missing());ds.allowedRevision(d,actor,integer(c,"revision"));if(!actor.equals(c.get("actor"))&&!ds.editor(d,actor))throw missing();s.version(c,s.number(b.get("version"),1,Integer.MAX_VALUE));String action=s.text(b.get("action"),20,false);if(!Set.of("resolve","reopen","delete").contains(action))throw bad("评论操作无效");
  s.db.sql("UPDATE document_comment SET resolved=:resolved,deleted=:deleted,version=version+1 WHERE id=:id").param("resolved",action.equals("resolve")).param("deleted",action.equals("delete")).param("id",comment).update();ds.event(id,actor,"comment-"+action,integer(c,"revision"));return Map.of("ok",true);
 }
}
