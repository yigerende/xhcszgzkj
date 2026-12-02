package com.xinhuachao.platform.integration;

import java.net.*;
import java.net.http.*;
import java.time.*;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Service;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.models.ConnectorService;

/** Fixed official endpoints. Credentials and provider response bodies never enter logs or audit. */
@Service public class FeishuClient {
 public static final class Failure extends RuntimeException {public final String code;public final boolean uncertain;public Failure(String code,boolean uncertain){super("飞书调用未完成（"+code+"）");this.code=code;this.uncertain=uncertain;}}
 private record Token(String value,Instant expires){}
 private final ObjectMapper json;private final ConnectorService secrets;
 private final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).followRedirects(HttpClient.Redirect.NEVER).build();
 private final Map<String,Token> tokens=new ConcurrentHashMap<>();
 public FeishuClient(ObjectMapper json,ConnectorService secrets){this.json=json;this.secrets=secrets;}
 @SuppressWarnings("unchecked") protected Map<String,Object> send(String method,String path,String token,Map<String,Object> body){
  if(!path.startsWith("/open-apis/")||path.contains("..")||path.contains("\\"))throw new Failure("INVALID_ENDPOINT",false);
  var builder=HttpRequest.newBuilder(URI.create("https://open.feishu.cn"+path)).timeout(Duration.ofSeconds(10)).header("Accept","application/json");
  if(token!=null)builder.header("Authorization","Bearer "+token);
  if(body==null)builder.method(method,HttpRequest.BodyPublishers.noBody());else builder.header("Content-Type","application/json").method(method,HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body)));
  try {var response=http.send(builder.build(),HttpResponse.BodyHandlers.ofInputStream());try(var input=response.body()){byte[] bytes=input.readNBytes(1_048_577);if(bytes.length>1_048_576)throw new Failure("RESPONSE_TOO_LARGE",!method.equals("GET"));Map<String,Object> data=json.readValue(bytes,Map.class);Object code=data.get("code");if(response.statusCode()!=200||code instanceof Number n&&n.intValue()!=0)throw new Failure("HTTP_"+response.statusCode()+"_"+(code instanceof Number?code:"ERROR"),response.statusCode()>=500&&!method.equals("GET"));return data;}}
  catch(Failure ex){throw ex;}catch(InterruptedException ex){Thread.currentThread().interrupt();throw new Failure("INTERRUPTED",!method.equals("GET"));}catch(Exception ex){throw new Failure("TRANSPORT",!method.equals("GET"));}
 }
 public synchronized String tenantToken(Map<String,Object> app){String key=app.get("id")+":"+app.get("version");Token old=tokens.get(key);if(old!=null&&old.expires.isAfter(Instant.now()))return old.value;
  var data=send("POST","/open-apis/auth/v3/tenant_access_token/internal",null,Map.of("app_id",app.get("app_id"),"app_secret",secrets.decrypt((String)app.get("secret_cipher"))));String token=Objects.toString(data.get("tenant_access_token"),"");if(token.isBlank())throw new Failure("NO_TENANT_TOKEN",false);long expiry=data.get("expire") instanceof Number n?n.longValue():7200;tokens.entrySet().removeIf(e->e.getValue().expires.isBefore(Instant.now()));if(tokens.size()>100)tokens.clear();tokens.put(key,new Token(token,Instant.now().plusSeconds(Math.max(30,expiry-120))));return token;
 }
 @SuppressWarnings("unchecked") public Map<String,Object> login(Map<String,Object> app,String code,String redirect,String verifier){
  var token=send("POST","/open-apis/authen/v2/oauth/token",null,Map.of("grant_type","authorization_code","client_id",app.get("app_id"),"client_secret",secrets.decrypt((String)app.get("secret_cipher")),"code",code,"redirect_uri",redirect,"code_verifier",verifier));
  Object access=token.get("access_token");if(!(access instanceof String value)||value.isEmpty())throw new Failure("NO_USER_TOKEN",false);
  var info=send("GET","/open-apis/authen/v1/user_info",value,null);if(!(info.get("data") instanceof Map<?,?> user))throw new Failure("NO_USER_INFO",false);return (Map<String,Object>)user;
 }
 @SuppressWarnings("unchecked") public Map<String,Object> call(Map<String,Object> app,String method,String path,Map<String,Object> body){var data=send(method,path,tenantToken(app),body);return data.get("data") instanceof Map<?,?> d?(Map<String,Object>)d:Map.of();}
 public static String segment(String value){if(value==null||!value.matches("[A-Za-z0-9_-]{1,100}"))throw FeishuService.bad("飞书标识格式无效，仅支持字母、数字、下划线和连字符");return value;}
}
