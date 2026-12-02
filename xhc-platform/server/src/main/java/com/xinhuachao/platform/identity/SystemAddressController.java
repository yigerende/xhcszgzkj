package com.xinhuachao.platform.identity;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.*;

@RestController public class SystemAddressController {
 private final SystemAddressService addresses;private final JdbcClient db;private final AccessPolicy policy;private final AuditService audit;
 public SystemAddressController(SystemAddressService addresses,JdbcClient db,AccessPolicy policy,AuditService audit){this.addresses=addresses;this.db=db;this.policy=policy;this.audit=audit;}
 @GetMapping("/api/system-addresses") public Map<String,Object> publicAddresses(){return addresses.settings();}
 @GetMapping("/api/admin/system-addresses") @PreAuthorize("hasAuthority('platform:read')") public Map<String,Object> get(){return addresses.settings();}
 @PutMapping("/api/admin/system-addresses") @Transactional @PreAuthorize("hasAuthority('addresses:write')") public Map<String,Object> save(@RequestBody Map<String,Object> body,Authentication auth){
  policy.lockChanges();if(!policy.permissions(auth.getName()).contains("addresses:write"))throw new ResponseStatusException(HttpStatus.FORBIDDEN);
  var before=addresses.settings();if(!Objects.equals(before.get("version"),body.get("version")))throw new ResponseStatusException(HttpStatus.CONFLICT,"地址配置已变更，请刷新");
  var values=new LinkedHashMap<String,Object>();for(String k:List.of("api_url","pc_url","mobile_url","admin_url","agent_pc_url","agent_mobile_url"))values.put(k,SystemAddressService.validate(Objects.toString(body.get(k),""),k.equals("api_url")));
  db.sql("UPDATE system_address_settings SET api_url=:api_url,pc_url=:pc_url,mobile_url=:mobile_url,admin_url=:admin_url,agent_pc_url=:agent_pc_url,agent_mobile_url=:agent_mobile_url,version=version+1,updated_at=now(),updated_by=:u WHERE id").params(values).param("u",auth.getName()).update();
  audit.record(AuditCatalog.op("config","基础设置","addresses:save","维护系统访问地址","settings","addresses"),"系统访问地址",values.entrySet().stream().map(e->AuditService.change(e.getKey(),e.getKey(),before.get(e.getKey()),e.getValue())).toList(),Map.of());return addresses.settings();
 }
}
