package com.xinhuachao.platform.platform;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Navigation-only registry. Searches continue to use the original authorized domain APIs. */
@RestController @PreAuthorize("isAuthenticated()")
public class SearchRegistry {
 final JdbcClient db;final ObjectMapper json;final AccessPolicy policy;final AuditService audit;
 public SearchRegistry(JdbcClient db,ObjectMapper json,AccessPolicy policy,AuditService audit){this.db=db;this.json=json;this.policy=policy;this.audit=audit;}
 Map<String,Object> config(){var r=db.sql("SELECT version,configuration::text AS value FROM platform_search_configuration WHERE id=true").query().singleRow();return Map.of("version",r.get("version"),"value",json.readValue(r.get("value").toString(),Map.class));}
 @GetMapping("/api/search/sources") public Object sources(Authentication auth){return sources(auth,false);}
 Object sources(Authentication auth,boolean all){
  var cfg=cast(config().get("value"));var disabled=(List<?>)cfg.getOrDefault("disabled",List.of());var aliases=cast(cfg.getOrDefault("aliases",Map.of()));var out=new ArrayList<Map<String,Object>>();var used=new HashSet<String>();var grants=policy.permissions(auth.getName());
  for(var menu:policy.menus(grants)){
   String key=Objects.toString(menu.pageKey(),""),kind="",endpoint="";if(menu.path()==null)continue;
   if(key.startsWith("model:")&&grants.contains("records:read")){String id=key.substring(6);if(grants.contains("model:"+id+":read")){kind="model";endpoint="/models/"+id+"/records";}}
   else if(key.startsWith("model-view:")&&grants.contains("records:read")){var bits=key.split(":");if(bits.length==3&&grants.contains("model:"+bits[1]+":read")){kind="model";endpoint="/models/"+bits[1]+"/workspaces/"+bits[2]+"/records";}}
   else if(menu.path().equals("/crm/customers")&&grants.contains("crm:customers:read")){kind="crm";endpoint="/crm/records/customers";}
   else if(key.equals("documents")&&grants.contains("documents:read")){kind="document";endpoint="/documents";}
   else if(menu.path().equals("/requests")&&grants.contains("workflow:read")){kind="flow";endpoint="/flows/inbox?mode=mine";}
   if("notices".equals(menu.pageKey()) && grants.contains("notices:read")){kind="notice";endpoint="/notices";}
   if(endpoint.isBlank()||!used.add(endpoint)||!all&&disabled.contains(key))continue;
   out.add(Map.of("id",key,"name",menu.name(),"kind",kind,"path",menu.path(),"endpoint",endpoint,"aliases",Objects.toString(aliases.get(key),"")));
  }
  if(grants.contains("browser:sys_person:use")&&(all||!disabled.contains("directory")))out.add(Map.of("id","directory","name","人员","kind","person","path","","endpoint","/browsers/sys_person/records?version=1","aliases",Objects.toString(aliases.get("directory"),"")));
  return out;
 }
 @GetMapping("/api/admin/search-settings") @PreAuthorize("hasAuthority('platform:read')") public Object settings(Authentication auth){var r=new LinkedHashMap<>(config());r.put("sources",sources(auth,true));return r;}
 public record Save(int version,Map<String,Object> value){}
 @PutMapping("/api/admin/search-settings") @PreAuthorize("hasAuthority('branding:write')") @Transactional public Object save(@RequestBody Save in,Authentication auth){
  policy.lockChanges();if(!policy.permissions(auth.getName()).containsAll(Set.of("platform:read","branding:write")))throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);
  if(in.value()==null||!Set.of("disabled","aliases").equals(in.value().keySet())||!(in.value().get("disabled") instanceof List<?> disabled)||!(in.value().get("aliases") instanceof Map<?,?> aliases)||disabled.size()>500||aliases.size()>500)throw bad("搜索配置格式无效");
  for(Object k:disabled)if(!(k instanceof String text)||text.length()>160)throw bad("搜索来源无效");
  for(var e:aliases.entrySet())if(!(e.getKey() instanceof String key)||key.length()>160||!(e.getValue() instanceof String value)||value.length()>100)throw bad("别名格式无效");
  if(db.sql("UPDATE platform_search_configuration SET configuration=CAST(:value AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=true AND version=:v").param("value",json.writeValueAsString(in.value())).param("u",auth.getName()).param("v",in.version()).update()!=1)throw com.xinhuachao.platform.models.ModelService.stale();
  audit.record(AuditCatalog.op("config","统一搜索","search:configure","维护搜索来源与别名","search","platform"),"统一搜索",List.of(),Map.of("version",in.version()+1));return settings(auth);
 }
}
