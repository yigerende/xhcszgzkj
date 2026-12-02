package com.xinhuachao.platform.platform;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.models.ModelService;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

/** All mutations run inside the caller transaction and the existing exclusive configuration lock. */
@Service public class EngineCategoryService {
 final JdbcClient db; final AccessPolicy policy; final ModelService models; final AuditService audit;
 public EngineCategoryService(JdbcClient db,AccessPolicy policy,ModelService models,AuditService audit){this.db=db;this.policy=policy;this.models=models;this.audit=audit;}
 public String table(String kind){return switch(kind){case "models"->"business_model";case "flows"->"workflow_design";case "portals"->"portal_template";case "documents"->"enterprise_document";default->throw bad("分类类型无效");};}
 void require(String kind,String actor,boolean write){table(kind);if(kind.equals("documents")){models.require(actor,"documents:manage");return;}if(kind.equals("portals")){models.require(actor,"portals:manage");return;}models.require(actor,kind+":read");if(write)models.require(actor,kind+":write");}
 public Map<String,Object> category(String kind,UUID id){table(kind);if(id==null)throw bad("请先创建并选择分类");return db.sql("SELECT * FROM engine_category WHERE id=:id AND kind=:kind AND deleted_at IS NULL").param("id",id).param("kind",kind).query().listOfRows().stream().findFirst().orElseThrow(()->bad("分类不存在、已删除或类型不匹配，请重新选择"));}
 void validateParent(String kind,UUID id,UUID parent) {
  if(parent==null)return;category(kind,parent);
  if(id!=null && db.sql("WITH RECURSIVE ancestors AS (SELECT id,parent_id FROM engine_category WHERE id=:parent UNION SELECT c.id,c.parent_id FROM engine_category c JOIN ancestors a ON c.id=a.parent_id) SELECT EXISTS(SELECT 1 FROM ancestors WHERE id=:id)").param("parent",parent).param("id",id).query(Boolean.class).single())throw bad("不能将分类放入自身或自己的下级");
 }
 void uniqueName(String kind,String name,UUID except){if(name.trim().isEmpty())throw bad("请填写分类名称");if(db.sql("SELECT EXISTS(SELECT 1 FROM engine_category WHERE kind=:kind AND lower(btrim(name))=lower(:name) AND deleted_at IS NULL AND (:except='' OR id<>CAST(NULLIF(:except,'') AS uuid)))").param("kind",kind).param("name",name.trim()).param("except",except==null?"":except.toString()).query(Boolean.class).single())throw new ResponseStatusException(HttpStatus.CONFLICT,"此分类名称已存在，请更换名称");}
 void event(String kind,String action,String id,String name,List<AuditService.Change> changes,Map<String,Object> details){audit.record(op("config",kind.equals("documents")?"文档分类":kind.equals("models")?"建模分类":kind.equals("portals")?"门户分类":"流程分类","category:"+action, switch(action){case "create"->"新建分类";case "update"->"修改分类";case "delete"->"删除空分类";default->"调整所属分类";},"engine-category",id),name,changes,details);}
 Map<String,Object> create(String kind,String name,String description,int sort,String actor){return create(kind,name,description,sort,null,actor);}
 public Map<String,Object> create(String kind,String name,String description,int sort,UUID parent,String actor){validateParent(kind,null,parent);uniqueName(kind,name,null);UUID id=UUID.randomUUID();db.sql("INSERT INTO engine_category(id,kind,name,description,sort_order,parent_id,updated_by) VALUES (:id,:kind,:name,:description,:sort,:parent,:actor)").param("id",id).param("kind",kind).param("name",name.trim()).param("description",description.trim()).param("sort",sort).param("parent",parent).param("actor",actor).update();event(kind,"create",id.toString(),name.trim(),List.of(change("name","分类名称",null,name.trim()),change("parentId","上级分类",null,parent)),Map.of("kind",kind,"version",1));return category(kind,id);}
 /** Module initialization also registers a real category before creating its system model. */
 public UUID crmCategory(String actor){var ids=db.sql("SELECT id FROM engine_category WHERE kind='models' AND name='CRM 系统模型' AND deleted_at IS NULL").query(UUID.class).list();return ids.isEmpty()?(UUID)create("models","CRM 系统模型","CRM 自动生成的审批快照模型",10,actor).get("id"):ids.getFirst();}
 Map<String,Object> assign(String kind,String id,UUID categoryId,int version,String actor){require(kind,actor,true);if(kind.equals("documents"))throw bad("请在文档详情中调整所属分类");var category=category(kind,categoryId);String table=table(kind);Object key=id;if(kind.equals("portals")){try{key=UUID.fromString(id);}catch(IllegalArgumentException ex){throw bad("门户标识无效");}}var old=db.sql("SELECT id,name,version,category_id FROM "+table+" WHERE id=:id"+(!kind.equals("documents")?" AND deleted_at IS NULL":"")+" FOR UPDATE").param("id",key).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);if(ModelService.integer(old,"version")!=version)throw ModelService.stale();if(!old.get("category_id").equals(categoryId)){db.sql("UPDATE "+table+" SET category_id=:category,version=version+1,updated_by=:actor,updated_at=now() WHERE id=:id").param("category",categoryId).param("actor",actor).param("id",key).update();event(kind,"assign",id,(String)old.get("name"),List.of(change("categoryId","所属分类",old.get("category_id"),categoryId)),Map.of("kind",kind,"version",version+1,"releasesUnchanged",true));old.put("category_id",categoryId);old.put("version",version+1);}else event(kind,"assign",id,(String)old.get("name"),List.of(),Map.of("kind",kind,"unchanged",true));old.put("category_name",category.get("name"));return old;}
 static ResponseStatusException occupied(){return new ResponseStatusException(HttpStatus.CONFLICT,"分类下仍有内容，请先调整归属后再删除");}
}
