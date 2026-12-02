package com.xinhuachao.platform.models;

import java.util.*;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import com.xinhuachao.platform.audit.AuditContext;

@Service public class MapAddressService {
 private final ModelService s;private final ConnectorService secrets;private final AmapAddressClient client;private final StringRedisTemplate redis;private final String prefix;
 private final Semaphore inFlight=new Semaphore(4);
 private final TransactionTemplate tx;
 private static final DefaultRedisScript<Long> RATE=new DefaultRedisScript<>("""
  local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end
  return n
  """,Long.class);
 public MapAddressService(ModelService s,ConnectorService secrets,AmapAddressClient client,StringRedisTemplate redis,@Value("${xhc.redis.prefix}") String prefix,PlatformTransactionManager transactions){this.s=s;this.secrets=secrets;this.client=client;this.redis=redis;this.prefix=prefix;this.tx=new TransactionTemplate(transactions);}
 private Map<String,Object> authorizedSettings(String user,String permission){return tx.execute(status->{s.policy.lockUse();s.require(user,permission);return settings(false);});}
 Map<String,Object> settings(boolean lock){return s.db.sql("SELECT * FROM map_address_settings WHERE id=true"+(lock?" FOR UPDATE":"")).query().singleRow();}
 Map<String,Object> safe(Map<String,Object> row){return Map.of("provider","AMAP","enabled",row.get("enabled"),"hasKey",row.get("secret_cipher")!=null,"qps",row.get("qps"),"version",row.get("version"),"updatedAt",row.get("updated_at"));}
 public Map<String,Object> resolve(double latitude,double longitude,String user,boolean test){
  if(!Double.isFinite(latitude)||latitude<-90||latitude>90||!Double.isFinite(longitude)||longitude<-180||longitude>180)throw ModelSchema.bad("定位坐标超出有效范围");
  String permission=test?"maps:write":"location:resolve";var config=authorizedSettings(user,permission);int version=ModelService.integer(config,"version");
  if(config.get("secret_cipher")==null)throw AmapAddressClient.unavailable("尚未配置地图服务，已保留坐标；请管理员在集成与连接中配置高德 Key");
  if(!test&&!Boolean.TRUE.equals(config.get("enabled")))throw AmapAddressClient.unavailable("地图地址解析已停用，已保留坐标");
  String cacheKey=prefix+":map:address:"+version+":"+digest(user+":"+String.format(Locale.ROOT,"%.6f:%.6f",latitude,longitude));
  String address=test?null:redis.opsForValue().get(cacheKey);boolean cached=address!=null;
  if(!cached){
   limit(prefix+":map:user:"+digest(user),60,15);
   limit(prefix+":map:global",1,ModelService.integer(config,"qps"));
   if(!inFlight.tryAcquire())throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"地址解析繁忙，已保留坐标，请稍后重试");
   try{address=client.resolve(secrets.decrypt((String)config.get("secret_cipher")),latitude,longitude);}finally{inFlight.release();}
  }
  // No business transaction or PostgreSQL connection is held across provider calls.
  var current=authorizedSettings(user,permission);
  if(ModelService.integer(current,"version")!=version||!test&&!Boolean.TRUE.equals(current.get("enabled")))throw ModelService.stale();
  if(!test&&!cached)redis.opsForValue().set(cacheKey,address,Duration.ofMinutes(5));
  if(AuditContext.current()!=null)AuditContext.current().details.putAll(Map.of("provider","AMAP","cached",cached,"configVersion",version,"coordinatesOmitted",true,"addressOmitted",true));
  return Map.of("address",address,"provider","AMAP","cached",cached,"configVersion",version);
 }
 private void limit(String key,int seconds,int maximum){Long count=redis.execute(RATE,List.of(key),String.valueOf(seconds));if(count==null||count>maximum)throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"地址解析请求较多，已保留坐标，请稍后重试");}
 private static String digest(String text){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8)));}catch(Exception ex){throw new IllegalStateException("Digest unavailable");}}
}
