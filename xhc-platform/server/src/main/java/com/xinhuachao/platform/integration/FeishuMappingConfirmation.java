package com.xinhuachao.platform.integration;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
/** A separate transaction revalidates the mapping after the remote read; no network while holding policy locks. */
@Service public class FeishuMappingConfirmation {
 private final FeishuService s;public FeishuMappingConfirmation(FeishuService s){this.s=s;}
 @Transactional public Map<String,Object> confirm(UUID id,int version,UUID appId,int appVersion,String actor){
  s.write(actor,"feishu:write");var m=s.mapping(id);FeishuService.version(m,version);var app=s.ready(appId);FeishuService.version(app,appVersion);
  if(!Boolean.TRUE.equals(m.get("enabled"))||!Objects.equals(m.get("tenant_key"),app.get("tenant_key")))throw FeishuService.bad("身份配置已变化，请重新验证");
  var source=s.source(m);if(!Boolean.TRUE.equals(source.get("enabled"))||source.get("deleted_at")!=null)throw FeishuService.bad("本地人员或部门已停用");
  s.db.sql("UPDATE feishu_identity_mapping SET confirmed=true,create_remote=false,version=version+1,updated_by=:u,updated_at=now() WHERE id=:id AND enabled").param("id",id).param("u",actor).update();s.event("mapping-confirm",id.toString(),Map.of("remoteVerified",true));return s.mapping(id);
 }
}
