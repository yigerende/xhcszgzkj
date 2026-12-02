package com.xinhuachao.platform.platform;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.models.ModelService;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.audit.AuditService.change;

@RestController @RequestMapping("/api/admin/engine-categories/{kind}") public class EngineCategoryController {
 private final EngineCategoryService s;public EngineCategoryController(EngineCategoryService s){this.s=s;}
 public record Input(@NotBlank @Size(max=80) String name,@NotNull @Size(max=300) String description,@Min(0) @Max(9999) int sortOrder,@Min(0) Integer version,UUID parentId){}
 public record Assignment(@NotNull UUID categoryId,@Min(1) int version){}
 @GetMapping public Map<String,Object> list(@PathVariable String kind,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String q,@RequestParam(required=false) UUID excludeId,@RequestParam(required=false) String parentId,Authentication auth){
  s.require(kind,auth.getName(),false);if(q.length()>100)throw bad("搜索内容过长");String table=s.table(kind);
  if(parentId!=null&&!parentId.isEmpty())try{s.category(kind,UUID.fromString(parentId));}catch(IllegalArgumentException e){throw bad("分类标识无效");}
  var params=new HashMap<String,Object>();params.put("kind",kind);params.put("q",q.trim());params.put("parent",parentId==null?"":parentId);params.put("exclude",excludeId==null?"":excludeId.toString());
  String branch=parentId==null?"":" AND c.parent_id IS NOT DISTINCT FROM CAST(NULLIF(:parent,'') AS uuid)";
  String path="(WITH RECURSIVE ancestors AS (SELECT id,parent_id,name,0 AS depth FROM engine_category WHERE id=c.id UNION ALL SELECT a.id,a.parent_id,a.name,t.depth+1 FROM engine_category a JOIN ancestors t ON a.id=t.parent_id) SELECT string_agg(name,' / ' ORDER BY depth DESC) FROM ancestors)";
  String descendants="(WITH RECURSIVE subtree AS (SELECT id FROM engine_category WHERE id=c.id UNION ALL SELECT child.id FROM engine_category child JOIN subtree t ON child.parent_id=t.id WHERE child.deleted_at IS NULL) SELECT count(*) FROM "+table+" d WHERE d.category_id IN (SELECT id FROM subtree)"+(!kind.equals("documents")?" AND d.deleted_at IS NULL":"")+")";
  return Pages.query(s.db,"c.*,"+descendants+" AS subtree_count,"+path+" AS path,(SELECT count(*) FROM engine_category child WHERE child.parent_id=c.id AND child.deleted_at IS NULL) AS child_count,(SELECT count(*) FROM "+table+" d WHERE d.category_id=c.id"+(!kind.equals("documents")?" AND d.deleted_at IS NULL":"")+") AS item_count","FROM engine_category c WHERE c.kind=:kind AND c.deleted_at IS NULL"+branch+" AND (:q='' OR strpos(lower(c.name || ' ' || c.description),lower(:q))>0) AND (:exclude='' OR c.id NOT IN (WITH RECURSIVE subtree AS (SELECT id FROM engine_category WHERE id=CAST(NULLIF(:exclude,'') AS uuid) UNION ALL SELECT child.id FROM engine_category child JOIN subtree t ON child.parent_id=t.id) SELECT id FROM subtree))","c.sort_order,c.name,c.id",params,page,pageSize);
 }
 @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String kind,@PathVariable UUID id,Authentication auth){s.require(kind,auth.getName(),false);return s.category(kind,id);}
 @PostMapping @Transactional public Map<String,Object> create(@PathVariable String kind,@Valid @RequestBody Input in,Authentication auth){s.policy.lockChanges();s.require(kind,auth.getName(),true);return s.create(kind,in.name(),in.description(),in.sortOrder(),in.parentId(),auth.getName());}
 @PutMapping("/{id}") @Transactional public Map<String,Object> update(@PathVariable String kind,@PathVariable UUID id,@Valid @RequestBody Input in,Authentication auth){
  s.policy.lockChanges();s.require(kind,auth.getName(),true);var old=s.category(kind,id);if(in.version()==null)throw bad("请提交分类版本");if(ModelService.integer(old,"version")!=in.version())throw ModelService.stale();
  s.uniqueName(kind,in.name(),id);s.validateParent(kind,id,in.parentId());
  s.db.sql("UPDATE engine_category SET name=:name,description=:description,sort_order=:sort,parent_id=:parent,version=version+1,updated_by=:actor,updated_at=now() WHERE id=:id").param("id",id).param("name",in.name().trim()).param("description",in.description().trim()).param("sort",in.sortOrder()).param("parent",in.parentId()).param("actor",auth.getName()).update();
  s.event(kind,"update",id.toString(),in.name().trim(),List.of(change("parentId","上级分类",old.get("parent_id"),in.parentId()),change("name","分类名称",old.get("name"),in.name().trim()),change("description","说明",old.get("description"),in.description().trim()),change("sortOrder","排序",old.get("sort_order"),in.sortOrder())),Map.of("kind",kind,"version",in.version()+1));return s.category(kind,id);
 }
 @DeleteMapping("/{id}") @Transactional public Map<String,Object> delete(@PathVariable String kind,@PathVariable UUID id,@RequestParam int version,Authentication auth){
  s.policy.lockChanges();s.require(kind,auth.getName(),true);var old=s.category(kind,id);if(ModelService.integer(old,"version")!=version)throw ModelService.stale();
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM engine_category WHERE parent_id=:id AND deleted_at IS NULL)").param("id",id).query(Boolean.class).single())throw bad("分类下仍有子分类，请先移动或删除子分类");
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM "+s.table(kind)+" WHERE category_id=:id"+(!kind.equals("documents")?" AND deleted_at IS NULL":"")+")").param("id",id).query(Boolean.class).single())throw EngineCategoryService.occupied();
  s.db.sql("UPDATE engine_category SET deleted_at=now(),version=version+1,updated_by=:actor,updated_at=now() WHERE id=:id").param("id",id).param("actor",auth.getName()).update();s.event(kind,"delete",id.toString(),(String)old.get("name"),List.of(change("deleted","已删除",false,true)),Map.of("kind",kind,"version",version+1));return Map.of("deleted",true);
 }
 @PutMapping("/assign/{id}") @Transactional public Map<String,Object> assign(@PathVariable String kind,@PathVariable String id,@Valid @RequestBody Assignment in,Authentication auth){s.policy.lockChanges();return s.assign(kind,id,in.categoryId(),in.version(),auth.getName());}
}
