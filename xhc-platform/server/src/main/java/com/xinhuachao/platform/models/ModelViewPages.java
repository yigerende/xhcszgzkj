package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.identity.PortalPages;
import com.xinhuachao.platform.identity.ManagementPages;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Page tabs reference the existing page registry. They never grant target access. */
@Service public class ModelViewPages {
 final ModelService s; final ModelViewNavigation navigation;
 public ModelViewPages(ModelService s,ModelViewNavigation navigation){this.s=s;this.navigation=navigation;}
 public static void validateContent(Map<String,Object> view){
  if(!"PAGE".equals(view.get("type"))){if(view.containsKey("content"))throw bad("只有页面页签可配置显示页面");return;}
  if(!(view.get("content") instanceof Map<?,?>))throw bad("请选择页签显示页面");
  var c=cast(view.get("content"));
  if(!c.keySet().equals(Set.of("pageKey","openMode"))||!(c.get("pageKey") instanceof String key)||key.length()>160||!key.matches("[a-z][a-z0-9_:-]*")||!Set.of("INLINE","NEW_WINDOW").contains(Objects.toString(c.get("openMode"),"")))throw bad("页签页面配置无效");
 }
 public List<Map<String,Object>> catalogue(String owner){
  var out=new ArrayList<Map<String,Object>>();
  for(var p:PortalPages.ALL)if(p.path()!=null)out.add(option(p.key(),p.name(),"SYSTEM"));
  for(var p:ManagementPages.ALL)out.add(option(p.pageKey(),p.name(),"MANAGEMENT"));
  for(var row:s.db.sql("SELECT m.id,r.name,r.schema::text AS schema_json FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.deleted_at IS NULL AND m.id<>:owner ORDER BY r.name").param("owner",owner).query().listOfRows()){
   String id=row.get("id").toString();var schema=navigation.apply(id,s.parse(row.get("schema_json")));
   var views=(List<?>)ModelWorkspaceSchema.config(schema).getOrDefault("views",List.of());
   if(views.isEmpty()||local(cast(views.getFirst())))out.add(option("model:"+id,row.get("name").toString(),"MODEL"));
   for(Object raw:views){var v=cast(raw);if(local(v))out.add(option("model-view:"+id+":"+v.get("id"),row.get("name")+" · "+v.get("name"),"MODEL"));}
  }
  for(var p:s.db.sql("SELECT id,name FROM portal_template WHERE deleted_at IS NULL AND enabled AND published_version>0 ORDER BY name").query().listOfRows())out.add(option("portal:"+p.get("id"),p.get("name").toString(),"PORTAL"));
  return out;
 }
 private Map<String,Object> option(String key,String name,String kind){return Map.of("key",key,"name",name,"kind",kind);}
 private static boolean local(Map<String,Object> v){return !Boolean.FALSE.equals(v.get("enabled"))&&!"PAGE".equals(v.get("type"));}
 public void validateTargets(String owner,Map<String,Object> cfg){for(Object raw:(List<?>)cfg.get("views")){var v=cast(raw);if("PAGE".equals(v.get("type")))target(owner,cast(v.get("content")),null);}}
 public Map<String,Object> target(String owner,Map<String,Object> content,String actor){
  String key=Objects.toString(content.get("pageKey"),""),path;String viewId="";String targetModel="";
  if(key.startsWith("model:" )||key.startsWith("model-view:")){
   var parts=key.split(":");boolean explicit=key.startsWith("model-view:");if(parts.length!=(explicit?3:2))throw bad("台账页面标识无效");
   targetModel=ModelWorkspaceSchema.identifier(parts[1]);if(owner.equals(targetModel))throw bad("当前台账请使用本台账视图，不能重复嵌入自身");
   var m=s.model(targetModel,false);var schema=navigation.apply(targetModel,s.parse(s.release(targetModel,ModelService.integer(m,"published_version")).get("schema_json")));
   var views=(List<?>)ModelWorkspaceSchema.config(schema).getOrDefault("views",List.of());
   var selected=explicit?views.stream().map(ModelSchema::cast).filter(v->parts[2].equals(v.get("id"))).findFirst().orElseThrow(ModelService::missing):views.isEmpty()?Map.<String,Object>of():cast(views.getFirst());
   if(!local(selected))throw bad("目标视图已停用或包含另一个页面，请选择具体台账视图");
   viewId=Objects.toString(selected.get("id"),"");path="/ledger/"+targetModel;
   if(actor!=null){
    s.require(actor,"records:read",s.permission(targetModel,"read"));
    if("RESTRICTED".equals(selected.get("accessMode")))s.require(actor,ModelViewNavigation.permission(targetModel,viewId));
    String legacy="/model-view/"+targetModel+"/"+viewId;
    if(!hasPath(actor,path)&&hasPath(actor,legacy))path=legacy;
    var w=ModelWorkspaceSchema.config(schema);
    if(!"MODEL".equals(w.get("navigationMode"))&&explicit&&!views.isEmpty()&&!viewId.equals(cast(views.getFirst()).get("id"))&&!hasPath(actor,legacy))throw denied();
   }
  }else if(key.startsWith("portal:")){
   String id=key.substring(7);if(!id.matches("[a-f0-9-]{36}")||s.db.sql("SELECT count(*) FROM portal_template WHERE id::text=:id AND deleted_at IS NULL AND enabled AND published_version>0").param("id",id).query(Integer.class).single()!=1)throw ModelService.missing();path="/portals/"+id;
  }else if(key.startsWith("management:")){
   var p=ManagementPages.byKey(key).orElseThrow(ModelService::missing);path=p.path();if(actor!=null&&!p.granted(s.policy.permissions(actor)))throw denied();
  }else path=PortalPages.ALL.stream().filter(p->p.key().equals(key)&&p.path()!=null).findFirst().orElseThrow(ModelService::missing).path();
  if(actor!=null&&!hasPath(actor,path))throw denied();
  return Map.of("path",path,"view",viewId,"openMode",content.get("openMode"));
 }
 private boolean hasPath(String actor,String path){var grants=s.policy.permissions(actor);return s.policy.menuResources().stream().anyMatch(r->path.equals(r.path())&&grants.contains(r.id()));}
 private static ResponseStatusException denied(){return new ResponseStatusException(HttpStatus.FORBIDDEN,"没有目标页面的访问权限");}
}
