package com.xinhuachao.platform.platform;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.bad;
@RestController public class ConfigurationUsage {
 final JdbcClient db;final AccessPolicy policy;
 public ConfigurationUsage(JdbcClient db,AccessPolicy policy){this.db=db;this.policy=policy;}
 @GetMapping("/api/admin/models/{id}/usage") @PreAuthorize("hasAuthority('models:read')")
 public Object usage(@PathVariable String id,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){
  if(!id.matches("[a-z][a-z0-9_]{1,39}"))throw bad("模型标识无效");var grants=policy.permissions(auth.getName());var queries=new ArrayList<String>();
  if(grants.contains("models:read"))queries.add("SELECT '台账' AS kind,id,name,version,published_version,'列表、视图、按钮与统计' AS scope,'/ledgers?model='||id AS path FROM business_model WHERE deleted_at IS NULL AND id=:id");
  if(grants.contains("models:read"))queries.add("SELECT '关联建模' AS kind,m.id,m.name,m.version,m.published_version,'引用当前模型的字段或取数配置' AS scope,'/models?model='||m.id AS path FROM business_model m WHERE m.deleted_at IS NULL AND m.id<>:id AND (EXISTS(SELECT 1 FROM jsonb_array_elements(m.schema->'fields') f WHERE f->'config'->>'target'=:id AND f->'config'->>'source'='MODEL') OR EXISTS(SELECT 1 FROM jsonb_array_elements(coalesce(m.schema->'recordSources','[]'::jsonb)) source WHERE source->>'modelId'=:id))");
  if(grants.contains("flows:read"))queries.add("SELECT '流程' AS kind,w.id,w.name,w.version,w.published_version,'当前草稿或活动版' AS scope,'/workflows?flow='||w.id AS path FROM workflow_design w WHERE w.deleted_at IS NULL AND (w.definition->>'modelId'=:id OR EXISTS(SELECT 1 FROM workflow_current_release r WHERE r.workflow_id=w.id AND r.version=w.published_version AND r.definition->>'modelId'=:id))");
  if(grants.contains("portals:manage"))queries.add("SELECT '门户' AS kind,p.id::text,p.name,p.version,p.published_version,'当前草稿或活动版' AS scope,'/portals?edit='||p.id::text AS path FROM portal_template p WHERE p.deleted_at IS NULL AND (strpos(p.draft::text,:quoted)>0 OR EXISTS(SELECT 1 FROM portal_release r WHERE r.template_id=p.id AND r.version=p.published_version AND strpos(r.configuration::text,:quoted)>0))");
  if(grants.contains("permissions:read"))queries.add("SELECT '菜单' AS kind,id,name,version,NULL::integer AS published_version,'当前配置' AS scope,'/navigation' AS path FROM access_resource WHERE deleted_at IS NULL AND (page_key='model:'||:id OR strpos(page_key,'model-view:'||:id||':')=1)");
  if(queries.isEmpty())return Pages.result(List.of(),0,page,pageSize);
  return Pages.query(db,"*","FROM ("+String.join(" UNION ALL ",queries)+") usage","kind,name,id",Map.of("id",id,"quoted","\""+id+"\""),page,pageSize);
 }
}
