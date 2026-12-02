package com.xinhuachao.platform.integration;

import java.util.*;
import java.security.*;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import jakarta.servlet.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.authentication.session.ChangeSessionIdAuthenticationStrategy;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import com.xinhuachao.platform.identity.*;
import com.xinhuachao.platform.audit.*;

@RestController @RequestMapping("/api/auth/feishu") public class FeishuLoginController {
 private final FeishuService s;private final StringRedisTemplate redis;private final UserDetailsService users;private final MobileApplicationService applications;private final MenuController menus;
 public FeishuLoginController(FeishuService s,StringRedisTemplate redis,UserDetailsService users,MobileApplicationService applications,MenuController menus){this.s=s;this.redis=redis;this.users=users;this.applications=applications;this.menus=menus;}
 @GetMapping("/status") public Map<String,Object> status(){var settings=s.settings();boolean enabled=false;if(Boolean.TRUE.equals(settings.get("login_enabled"))&&settings.get("login_app_id")!=null){try{var app=s.ready((UUID)settings.get("login_app_id"));enabled=Boolean.TRUE.equals(app.get("sso_enabled"))&&!s.addresses.url("api","/").isBlank();}catch(ResponseStatusException ignored){}}return Map.of("enabled",enabled);}
 @GetMapping("/login") public void login(@RequestParam(defaultValue="pc") String surface,@RequestParam(defaultValue="/") String next,HttpServletRequest request,HttpServletResponse response)throws java.io.IOException {var settings=s.settings();if(!Boolean.TRUE.equals(settings.get("login_enabled"))||settings.get("login_app_id")==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"飞书登录尚未启用");begin((UUID)settings.get("login_app_id"),surface,next,request,response);}
 @GetMapping("/entry/{id}") public void entry(@PathVariable UUID id,@RequestParam(defaultValue="mobile") String surface,HttpServletRequest request,HttpServletResponse response)throws java.io.IOException {var app=s.ready(id);String next="/";if(app.get("mobile_application_id")!=null){String module=(String)app.get("mobile_application_id");if(surface.equals("mobile"))next="/modules/"+module;else{var record=s.db.sql("SELECT a.portal_id,m.path FROM mobile_application a LEFT JOIN access_resource m ON m.id=a.target_menu_id WHERE a.id=:id AND a.enabled AND a.deleted_at IS NULL").param("id",module).query().listOfRows().stream().findFirst().orElseThrow(()->FeishuService.bad("目标应用不可用"));next=record.get("portal_id")!=null?"/?portal="+record.get("portal_id"):Objects.toString(record.get("path"),"/");}}
  begin(id,surface,next,request,response);
 }
 private void begin(UUID id,String surface,String next,HttpServletRequest request,HttpServletResponse response)throws java.io.IOException {
  if(!Set.of("pc","mobile").contains(surface))throw FeishuService.bad("访问终端无效");safeNext(next);var app=s.ready(id);if(!Boolean.TRUE.equals(app.get("sso_enabled")))throw new ResponseStatusException(HttpStatus.CONFLICT,"该应用尚未启用免登");s.addresses.requireSharedHost();
  String sid=request.getSession(true).getId();Long attempts=redis.opsForValue().increment("xhc:feishu:login-rate:"+FeishuService.hash(sid));if(attempts!=null&&attempts==1)redis.expire("xhc:feishu:login-rate:"+FeishuService.hash(sid),Duration.ofMinutes(1));if(attempts!=null&&attempts>10)throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"操作频繁，请稍后重试");
  String state=random(),verifier=random(),callback=s.addresses.required("api","/api/auth/feishu/callback");
  var payload=new LinkedHashMap<String,Object>();payload.put("app",id.toString());payload.put("version",app.get("version"));payload.put("session",FeishuService.hash(sid));payload.put("surface",surface);payload.put("next",next);payload.put("verifier",verifier);payload.put("callback",callback);payload.put("addressesVersion",s.addresses.settings().get("version"));
  redis.opsForValue().set("xhc:feishu:state:"+FeishuService.hash(state),s.json.writeValueAsString(payload),Duration.ofMinutes(5));
  String challenge=Base64.getUrlEncoder().withoutPadding().encodeToString(HexFormat.of().parseHex(FeishuService.hash(verifier)));
  String url="https://accounts.feishu.cn/open-apis/authen/v1/authorize?client_id="+enc(app.get("app_id"))+"&response_type=code&redirect_uri="+enc(callback)+"&state="+enc(state)+"&code_challenge="+enc(challenge)+"&code_challenge_method=S256";
  response.setHeader("Cache-Control","no-store");response.setHeader("Referrer-Policy","no-referrer");response.sendRedirect(url);
 }
 @SuppressWarnings("unchecked") @GetMapping("/callback") public void callback(@RequestParam(required=false) String code,@RequestParam(required=false) String state,@RequestParam(required=false) String error,HttpServletRequest request,HttpServletResponse response)throws java.io.IOException {
  // Consume once, even when denied, expired or returned to the wrong browser.
  if(state==null||!state.matches("[A-Za-z0-9_-]{43}"))throw denied("授权状态无效，请重新打开应用");String raw=redis.opsForValue().getAndDelete("xhc:feishu:state:"+FeishuService.hash(state));if(raw==null)throw denied("授权已过期或已使用，请重新打开应用");var saved=s.json.readValue(raw,Map.class);
  if(request.getSession(false)==null||!MessageDigest.isEqual(Objects.toString(saved.get("session"),"").getBytes(StandardCharsets.UTF_8),FeishuService.hash(request.getSession(false).getId()).getBytes(StandardCharsets.UTF_8)))throw denied("授权浏览器不匹配，请重新发起登录");
  if(error!=null||code==null||code.length()>2048)throw denied("飞书授权未完成，请重新打开应用");
  UUID appId=UUID.fromString((String)saved.get("app"));var app=s.ready(appId);if(!app.get("version").equals(saved.get("version"))||!Boolean.TRUE.equals(app.get("sso_enabled"))||!s.addresses.settings().get("version").equals(saved.get("addressesVersion")))throw denied("应用配置已变化，请重新登录");
  var user=s.client.login(app,code,(String)saved.get("callback"),(String)saved.get("verifier"));if(!Objects.equals(app.get("tenant_key"),user.get("tenant_key")))throw denied("该飞书账号不属于配置的企业");String external=Objects.toString(user.get("user_id"),"");if(external.isEmpty())throw denied("飞书未返回人员 user_id，请检查应用通讯录权限");
  var mapping=s.db.sql("SELECT * FROM feishu_identity_mapping WHERE tenant_key=:t AND kind='USER' AND external_id=:u AND enabled AND confirmed").param("t",app.get("tenant_key")).param("u",external).query().listOfRows().stream().findFirst().orElseThrow(()->denied("飞书人员尚未关联本系统员工，请联系人事或管理员"));
  org.springframework.security.core.userdetails.UserDetails principal;try{principal=users.loadUserByUsername((String)mapping.get("local_id"));}catch(org.springframework.security.core.userdetails.UsernameNotFoundException ex){throw denied("本系统账号不可用");}if(!principal.isEnabled())throw denied("本系统账号已停用");if(principal instanceof org.springframework.security.core.CredentialsContainer cc)cc.eraseCredentials();
  var auth=UsernamePasswordAuthenticationToken.authenticated(principal,null,principal.getAuthorities());String next=(String)saved.get("next");safeNext(next);String path=next.split("\\?",2)[0];var grants=s.policy.permissions(auth.getName());var available=s.policy.menus(grants);
  if(app.get("mobile_application_id") instanceof String module){var allowed=applications.require(module,auth.getName(),grants,available);if(next.startsWith("/?portal=")&&!Objects.equals(next.substring(9),Objects.toString(allowed.get("portalId"),"")))throw denied("当前账号没有目标门户权限");}
  if("mobile".equals(saved.get("surface")) && next.equals("/")){
   next=MobileApplicationService.homePath(applications.available(auth.getName(),grants,available),available,auth.getAuthorities().stream().anyMatch(a->a.getAuthority().equals("ROLE_ADMIN")));
  }else if(path.startsWith("/modules/")){
   applications.require(path.substring(9),auth.getName(),grants,available);
  }else{
   menus.resolve(path,auth,available);
  }
  // Recheck configuration after the external exchange, before creating the local session.
  var current=s.ready(appId);var currentMapping=s.mapping((UUID)mapping.get("id"));if(!current.get("version").equals(app.get("version"))||!currentMapping.get("version").equals(mapping.get("version"))||!Boolean.TRUE.equals(currentMapping.get("enabled"))||!Boolean.TRUE.equals(currentMapping.get("confirmed"))||!s.addresses.settings().get("version").equals(saved.get("addressesVersion")))throw denied("身份配置已变化，请重新登录");
  s.audit.identify(AuditContext.current(),auth);AuditContext.detail("provider","feishu");AuditContext.detail("applicationId",appId.toString());
  // Persist login evidence before releasing a new authenticated session.
  s.audit.independent(AuditContext.current(),"RESULT","SUCCESS",200);
  new ChangeSessionIdAuthenticationStrategy().onAuthentication(auth,request,response);new HttpSessionCsrfTokenRepository().saveToken(null,request,response);
  var context=SecurityContextHolder.createEmptyContext();context.setAuthentication(auth);SecurityContextHolder.setContext(context);new HttpSessionSecurityContextRepository().saveContext(context,request,response);
  request.getSession().setAttribute("XHC_FEISHU",Map.of("app",appId.toString(),"appVersion",app.get("version"),"mapping",mapping.get("id").toString(),"mappingVersion",mapping.get("version")));
  response.setHeader("Cache-Control","no-store");response.setHeader("Referrer-Policy","no-referrer");response.sendRedirect(s.addresses.required((String)saved.get("surface"),next));
 }
 static void safeNext(String path){if(path==null||path.length()>1000||!path.startsWith("/")||path.startsWith("//")||path.contains("\\")||path.contains("%")||path.contains("#")||path.contains(":")||path.codePoints().anyMatch(c->c<32)||path.startsWith("/api/")||path.startsWith("/manage/"))throw FeishuService.bad("回跳地址无效");}
 private static String random(){byte[] bytes=new byte[32];new SecureRandom().nextBytes(bytes);return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);}
 private static String enc(Object v){return URLEncoder.encode(v.toString(),StandardCharsets.UTF_8);}
 private static ResponseStatusException denied(String text){AuditContext.reason("FEISHU_LOGIN_DENIED");return new ResponseStatusException(HttpStatus.UNAUTHORIZED,text);}
}
