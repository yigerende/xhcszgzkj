package com.xinhuachao.platform.models;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.audit.AuditCatalog.op;

@RestController public class MapAddressController {
 private final ModelService s;private final MapAddressService maps;private final ConnectorService secrets;
 public MapAddressController(ModelService s,MapAddressService maps,ConnectorService secrets){this.s=s;this.maps=maps;this.secrets=secrets;}
 public record Save(@Min(1) int version,boolean enabled,@Min(1) @Max(50) int qps,@Size(max=128) String key,boolean clearKey){}
 public record Coordinates(@NotNull Double latitude,@NotNull Double longitude){}
 @GetMapping("/api/admin/maps") @PreAuthorize("hasAuthority('maps:read')") public Map<String,Object> settings(){return maps.safe(maps.settings(false));}
 @PutMapping("/api/admin/maps") @Transactional @PreAuthorize("hasAuthority('maps:write')") public Map<String,Object> save(@Valid @RequestBody Save in,Authentication auth){
  s.policy.lockChanges();s.require(auth.getName(),"maps:read","maps:write");var old=maps.settings(true);if(ModelService.integer(old,"version")!=in.version())throw ModelService.stale();
  if(in.key()!=null&&!in.key().matches("[A-Za-z0-9_-]{16,128}")||in.clearKey()&&in.key()!=null)throw ModelSchema.bad("请输入有效高德 Web 服务 Key；清除时不能同时填写新 Key");
  Object secret=in.clearKey()?null:in.key()==null?old.get("secret_cipher"):secrets.encrypt(in.key());
  if(in.enabled()&&secret==null)throw ModelSchema.bad("请先填写高德 Web 服务 Key 再启用地址解析");
  s.db.sql("UPDATE map_address_settings SET enabled=:e,secret_cipher=:k,qps=:q,version=version+1,updated_by=:u,updated_at=now() WHERE id=true").param("e",in.enabled()).param("k",secret).param("q",in.qps()).param("u",auth.getName()).update();
  s.audit.record(op("config","地图服务","map:save","维护高德地址解析配置","map-settings","amap"),"高德地址解析",List.of(),Map.of("enabled",in.enabled(),"qps",in.qps(),"version",in.version()+1,"keyChanged",in.key()!=null||in.clearKey(),"keyOmitted",true));
  return maps.safe(maps.settings(false));
 }
 @PostMapping("/api/admin/maps/test") @PreAuthorize("hasAuthority('maps:write')") public Map<String,Object> test(Authentication auth){return maps.resolve(39.9087,116.3975,auth.getName(),true);}
 @PostMapping("/api/location/reverse") @PreAuthorize("hasAuthority('location:resolve')") public Map<String,Object> reverse(@Valid @RequestBody Coordinates in,Authentication auth){return maps.resolve(in.latitude(),in.longitude(),auth.getName(),false);}
}
