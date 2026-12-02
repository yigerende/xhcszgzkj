package com.xinhuachao.platform.identity;

import java.time.OffsetDateTime;
import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import com.xinhuachao.platform.crm.CrmService;
import com.xinhuachao.platform.models.ModelQueryService;
import com.xinhuachao.platform.models.ModelWorkspaceService;

@RestController
@RequestMapping("/api/mobile-applications/{id}")
public class MobileDeskHistoryController {
 private final JdbcClient db;
 private final AccessPolicy policy;
 private final MobileApplicationService apps;
 private final ModelQueryService models;
 private final ModelWorkspaceService views;
 private final CrmService crm;
 public MobileDeskHistoryController(JdbcClient db,AccessPolicy policy,MobileApplicationService apps,ModelQueryService models,ModelWorkspaceService views,CrmService crm){
  this.db=db;this.policy=policy;this.apps=apps;this.models=models;this.views=views;this.crm=crm;
 }
 private record Source(String kind,String key,String view,AccessPolicy.Resource menu){}
 private Source source(AccessPolicy.Resource menu){
  String path=Objects.toString(menu.path(),"");
  var parts=path.split("/");
  if(parts.length==3 && parts[1].equals("ledger"))return new Source("model",parts[2],"",menu);
  if(parts.length==4 && parts[1].equals("model-view"))return new Source("model",parts[2],parts[3],menu);
  if(parts.length==3 && parts[1].equals("crm") && !Set.of("analytics","overview","pool").contains(parts[2]))return new Source("crm",parts[2],"",menu);
  return null;
 }
 private static List<String> keys(List<Source> sources,String kind){
  var keys=sources.stream().filter(s->s.kind.equals(kind)).map(Source::key).distinct().toList();
  return keys.isEmpty()?List.of(""):keys;
 }
 @GetMapping("/business-history")
 @Transactional(readOnly=true)
 public Map<String,Object> history(@PathVariable String id,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="") String cursor,Authentication auth){
  if(q.length()>100)throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
  String actor=auth.getName();var grants=policy.permissions(actor);var menus=policy.menus(grants);
  var app=apps.require(id,actor,grants,menus);
  var sources=menus.stream().filter(m->MobileApplicationService.visible(menus,m)&&MobileApplicationService.descendant(menus,m.id(),(String)app.get("menuId"))).map(this::source).filter(Objects::nonNull).toList();
  var params=new HashMap<String,Object>();params.put("u",actor);params.put("models",keys(sources,"model"));params.put("crm",keys(sources,"crm"));
  String before="";
  if(!cursor.isEmpty()){
   try{var parts=cursor.split("~",3);params.put("time",OffsetDateTime.parse(parts[0]));params.put("last",UUID.fromString(parts[1]));params.put("kind",parts[2]);}
   catch(RuntimeException e){throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"记录游标无效");}
   before=" WHERE (changed,id,kind)<(:time,:last,:kind)";
  }
  // Group authorized projections by source. Only personally created or processed records are candidates.
  var rows=db.sql("""
    WITH acted AS (
      SELECT object_type,resource_id,max(created_at) AS at FROM audit_event
      WHERE actor=:u AND stage='BUSINESS' AND outcome='SUCCESS' AND object_type IN ('model-record','crm-record')
      GROUP BY object_type,resource_id
    ), personal AS (
      SELECT r.id,'model' AS kind,r.model_id AS source,greatest(r.created_at,a.at) AS changed FROM model_record r
      LEFT JOIN acted a ON a.object_type='model-record' AND a.resource_id=r.id::text
      WHERE r.model_id IN (:models) AND NOT r.archived AND (r.owner=:u OR a.at IS NOT NULL)
      AND NOT EXISTS(SELECT 1 FROM workflow_form_draft d WHERE d.record_id=r.id)
      UNION ALL
      SELECT r.id,'crm',r.kind,greatest(r.created_at,a.at) FROM crm_record r
      LEFT JOIN acted a ON a.object_type='crm-record' AND a.resource_id=r.id::text
      WHERE r.kind IN (:crm) AND NOT r.archived AND (r.created_by=:u OR a.at IS NOT NULL)
    ) SELECT id,kind,source,changed FROM personal
    """+before+" ORDER BY changed DESC,id DESC,kind DESC LIMIT 31").params(params).query().listOfRows();
  var batch=rows.subList(0,Math.min(30,rows.size()));var visible=new HashMap<String,Map<String,Object>>();
  for(var s:sources){
   var ids=batch.stream().filter(r->s.kind.equals(r.get("kind"))&&s.key.equals(r.get("source"))&&!visible.containsKey(s.kind+r.get("id"))).map(r->(UUID)r.get("id")).toList();
   if(ids.isEmpty())continue;
   String clause="r.id IN (:personalIds)";Map<String,Object> args=Map.of("personalIds",ids);
   try{
    var projection=s.kind.equals("crm")?crm.list(s.key,actor,q,"","all",null,1,50,false,"",clause,args):
      s.view.isEmpty()?models.query(s.key,actor,q,"{}",1,50,false,false,clause,args):views.records(s.key,s.view,actor,q,"{}",1,50,clause,args);
    for(Object item:(List<?>)projection.get("items")){
     var row=(Map<?,?>)item;var out=new LinkedHashMap<String,Object>();
     out.put("id",row.get("id"));out.put("name",Objects.toString(row.get("title"),Objects.toString(row.get("name"),s.menu.name())));out.put("number",row.get("number"));out.put("status",Objects.requireNonNullElse(Objects.toString(row.get("status"),Objects.toString(row.get("approval_status"),"")),""));out.put("path",s.menu.path());out.put("sourceName",s.menu.name());visible.put(s.kind+row.get("id"),out);
    }
   }catch(ResponseStatusException e){if(!Set.of(400,403,404).contains(e.getStatusCode().value()))throw e;}
  }
  var result=new ArrayList<Map<String,Object>>();
  for(var row:batch){var item=visible.get(row.get("kind").toString()+row.get("id"));if(item!=null){item.put("updated_at",row.get("changed"));result.add(item);}}
  var last=batch.isEmpty()?Map.of():batch.getLast();String next="";
  if(rows.size()>batch.size())next=((java.sql.Timestamp)last.get("changed")).toInstant()+"~"+last.get("id")+"~"+last.get("kind");
  return Map.of("items",result,"cursor",next);
 }
}
