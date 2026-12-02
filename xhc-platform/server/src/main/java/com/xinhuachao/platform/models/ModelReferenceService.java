package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import com.xinhuachao.platform.crm.CrmService;
import com.xinhuachao.platform.documents.DocumentService;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.*;
import static com.xinhuachao.platform.models.ModelService.*;

/** Authorized, typed references to existing platform records. Never copies another domain's ownership. */
@Service public class ModelReferenceService {
 final ModelService s; final ModelAccessService access; final CrmService crm; final DocumentService documents;
 public ModelReferenceService(ModelService s,ModelAccessService access,CrmService crm,DocumentService documents){this.s=s;this.access=access;this.crm=crm;this.documents=documents;}
 public static void configuration(Map<String,Object> c){
  if(!c.keySet().equals(Set.of("source","target"))||!Set.of("MODEL","CRM","DOCUMENT").contains(Objects.toString(c.get("source"),""))||!(c.get("target") instanceof String t)||!t.matches("[a-z][a-z0-9_]{1,39}"))throw bad("关联记录请选择有效来源与目标");
  if("CRM".equals(c.get("source"))&&!Set.of("customers","contacts","leads","opportunities","activities","products","quotes","samples","contracts","orders","receivables","payments","invoices","service","campaigns","partners","registrations").contains(c.get("target")))throw bad("CRM 关联目标未登记");
  if("DOCUMENT".equals(c.get("source"))&&!"documents".equals(c.get("target")))throw bad("文档关联来源无效");
 }
 public Map<String,Object> normalize(Map<String,Object> config,Object value,Object previous,String actor){
  configuration(config);var input=cast(value);
  if(previous instanceof Map<?,?> p&&Objects.equals(p.get("id"),input.get("id"))&&Objects.equals(p.get("revision"),input.get("revision"))){if(!equivalent(p,input))throw bad("已关联记录的名称快照不可篡改");return cast(previous);}
  UUID id=UUID.fromString((String)input.get("id"));String source=(String)config.get("source"),target=(String)config.get("target");
  if(source.equals("MODEL")){
   var r=access.record(target,id,actor,false,false);if(Boolean.TRUE.equals(r.get("archived")))throw missing();var schema=s.parse(s.release(target,integer(r,"schema_version")).get("schema_json"));String title=(String)schema.get("titleField");if("HIDDEN".equals(access.fields(target,actor).get(title)))throw missing();return Map.of("id",id.toString(),"label",Objects.toString(s.parse(r.get("data_json")).get(title),"未命名记录"));
  }
  if(source.equals("CRM")){var r=crm.record(target,id,actor,false,false);if(Boolean.TRUE.equals(r.get("archived"))||r.get("pool_id")!=null)throw missing();return Map.of("id",id.toString(),"label",r.get("name"));}
  s.require(actor,"documents:read");Integer revision=input.get("revision") instanceof Number n?n.intValue():null;var d=documents.detail(id,actor,revision);if(Boolean.TRUE.equals(d.get("archived")))throw missing();return Map.of("id",id.toString(),"label",d.get("title"),"revision",d.get("revision"));
 }
 public Map<String,Object> options(String source,String target,String q,int page,int size,String actor){
  configuration(Map.of("source",source,"target",target));Pages.validate(page,size);if(q.length()>100)throw bad("搜索文字过长");s.require(actor,"records:read");
  if(source.equals("CRM")){
   crm.allow(target,actor,"read");var scope=crm.scope(actor,false,"r",false);var params=new HashMap<>(scope.params());params.put("kind",target);params.put("q",q.trim());
   return Pages.query(s.db,"r.id,r.name AS label","FROM crm_record r WHERE r.kind=:kind AND NOT r.archived AND r.pool_id IS NULL AND "+scope.sql()+" AND (:q='' OR strpos(lower(r.name),lower(:q))>0)","r.number DESC,r.id",params,page,size);
  }
  if(source.equals("DOCUMENT")){
   s.require(actor,"documents:read");boolean edit=s.policy.permissions(actor).contains("documents:write");String revision="CASE WHEN "+(edit?documents.editorSql():"false")+" THEN d.current_revision ELSE d.published_revision END";
   return Pages.query(s.db,"d.id,v.title AS label,v.revision","FROM enterprise_document d JOIN document_revision v ON v.document_id=d.id AND v.revision="+revision+" WHERE NOT d.archived AND "+documents.readSql()+" AND (:q='' OR strpos(lower(v.title),lower(:q))>0)","d.updated_at DESC,d.id",Map.of("u",actor,"q",q),page,size);
  }
  s.require(actor,s.permission(target,"read"));var scope=access.scope(target,actor,"read");var rights=access.fields(target,actor);var hidden=rights.entrySet().stream().filter(e->"HIDDEN".equals(e.getValue())).map(Map.Entry::getKey).toList();var params=new HashMap<>(scope.params());params.put("model",target);params.put("q",q);params.put("hidden",hidden.isEmpty()?List.of(""):hidden);
  return Pages.query(s.db,"r.id,r.data->>(v.schema->>'titleField') AS label,r.number","FROM model_record r JOIN model_release v ON v.model_id=r.model_id AND v.version=r.schema_version WHERE r.model_id=:model AND NOT r.archived AND "+scope.sql()+" AND v.schema->>'titleField' NOT IN (:hidden) AND (:q='' OR strpos(lower(coalesce(r.data->>(v.schema->>'titleField'),'')),lower(:q))>0)","r.number DESC,r.id",params,page,size);
 }
 public void attach(UUID record,Map<String,Object> schema,Map<String,Object> data){
  s.db.sql("DELETE FROM model_record_reference WHERE record_id=:id").param("id",record).update();attachFields(record,schema,data,"");
 }
 private void attachFields(UUID record,Map<String,Object> schema,Map<String,Object> data,String prefix){
  for(var f:fields(schema)){String key=(String)f.get("key");Object value=data.get(key);if(value==null)continue;
   if("subtable".equals(f.get("type"))){int i=0;for(Object raw:(List<?>)value)attachFields(record,config(f),cast(raw),prefix+key+"."+(i++)+".");}
   if("browser".equals(f.get("type"))){var cfg=config(f);if(Boolean.TRUE.equals(cfg.get("unbound")))continue;var defs=s.db.sql("SELECT definition::text FROM model_browser_release WHERE browser_id=:b AND version=:v").param("b",cfg.get("browserId")).param("v",cfg.get("version")).query(String.class).list();if(defs.isEmpty())throw missing();var def=s.parse(defs.getFirst());String type=Objects.toString(def.get("sourceType"),"MODEL");if(!Set.of("MODEL","CRM","DOCUMENT").contains(type))continue;int n=0;for(Object raw:(List<?>)value){var ref=cast(raw);UUID target=UUID.fromString((String)ref.get("id"));s.db.sql("INSERT INTO model_record_reference(record_id,field_path,model_target,crm_target,document_target,document_revision) VALUES(:r,:f,:m,:c,:d,:v)").param("r",record).param("f",prefix+key+"."+(n++)).param("m",type.equals("MODEL")?target:null).param("c",type.equals("CRM")?target:null).param("d",type.equals("DOCUMENT")?target:null).param("v",ref.get("revision")).update();}continue;}
   if(!"reference".equals(f.get("type")))continue;var c=config(f);var ref=cast(value);UUID id=UUID.fromString((String)ref.get("id"));
   s.db.sql("INSERT INTO model_record_reference(record_id,field_path,model_target,crm_target,document_target,document_revision) VALUES(:r,:f,:m,:c,:d,:v)").param("r",record).param("f",prefix+key).param("m","MODEL".equals(c.get("source"))?id:null).param("c","CRM".equals(c.get("source"))?id:null).param("d","DOCUMENT".equals(c.get("source"))?id:null).param("v",ref.get("revision")).update();
  }
 }
}
