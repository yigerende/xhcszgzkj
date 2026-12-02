package com.xinhuachao.platform.integration;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;
@RestController public class IntegrationReadinessController {
 final JdbcClient db;final AccessPolicy policy;
 public IntegrationReadinessController(JdbcClient db,AccessPolicy policy){this.db=db;this.policy=policy;}
 @GetMapping("/api/admin/integrations/readiness") @PreAuthorize("hasAuthority('connectors:read') or hasAuthority('feishu:read')")
 public Object readiness(Authentication auth){
  var grants=policy.permissions(auth.getName());var out=new LinkedHashMap<String,Object>();
  if(grants.contains("feishu:read")){
   out.put("feishu",db.sql("SELECT count(*) AS configured,count(*) FILTER(WHERE enabled) AS enabled,count(*) FILTER(WHERE secret_cipher IS NOT NULL AND app_id<>'' AND tenant_key<>'') AS credentials FROM feishu_application WHERE deleted_at IS NULL").query().singleRow());
   out.put("feishuJobs",db.sql("SELECT count(*) FILTER(WHERE status IN ('PENDING','RUNNING','RETRY')) AS pending,count(*) FILTER(WHERE status IN ('BLOCKED','UNKNOWN','FAILED')) AS exceptions,max(finished_at) FILTER(WHERE status='SUCCESS') AS last_success FROM feishu_sync_job").query().singleRow());
  }
  if(grants.contains("connectors:read")){
   out.put("connectors",db.sql("SELECT count(*) AS configured,count(*) FILTER(WHERE enabled AND published_version IS NOT NULL) AS enabled FROM integration_connector").query().singleRow());
   out.put("connectorJobs",db.sql("SELECT count(*) FILTER(WHERE status IN ('PENDING','RUNNING','RETRY')) AS pending,count(*) FILTER(WHERE status IN ('FAILED','UNKNOWN','BLOCKED')) AS exceptions,max(finished_at) FILTER(WHERE status='SUCCESS') AS last_success FROM integration_job").query().singleRow());
  }
  out.put("addresses",db.sql("SELECT api_url<>' ' AND api_url LIKE 'https://%' AS api,pc_url LIKE 'https://%' AS pc,mobile_url LIKE 'https://%' AS mobile FROM system_address_settings WHERE id").query().singleRow());
  out.put("note","配置就绪不代表远端联调通过；成功时间只取真实执行回执。结果未知的任务须先核对，再决定是否重试。");return out;
 }
}
