package com.xinhuachao.platform.models;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import org.springframework.stereotype.Component;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

/** Browser coordinates remain WGS84; only the provider lookup uses Amap coordinates. */
@Component public class AmapAddressClient {
 private final HttpClient http;private final ObjectMapper json;
 @org.springframework.beans.factory.annotation.Autowired
 public AmapAddressClient(ObjectMapper json){this(json,HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build());}
 AmapAddressClient(ObjectMapper json,HttpClient http){this.json=json;this.http=http;}
 public String resolve(String key,double latitude,double longitude){
  String input=String.format(Locale.ROOT,"%.6f,%.6f",longitude,latitude);
  var converted=request("/v3/assistant/coordinate/convert?coordsys=gps&locations="+input,key);
  String location=converted.path("locations").asText("");
  if(!location.matches("-?\\d{1,3}(\\.\\d+)?,-?\\d{1,2}(\\.\\d+)?"))throw unavailable("地图坐标转换失败，请稍后重试");
  var result=request("/v3/geocode/regeo?extensions=base&radius=100&location="+location,key);
  String address=result.path("regeocode").path("formatted_address").asText("").trim();
  if(address.isBlank()||address.length()>300)throw unavailable("附近没有可识别地址，可补充地点说明");
  return address;
 }
 private tools.jackson.databind.JsonNode request(String path,String key){
  try{
   var request=HttpRequest.newBuilder(URI.create("https://restapi.amap.com"+path+"&output=JSON&key="+URLEncoder.encode(key,StandardCharsets.UTF_8))).timeout(Duration.ofSeconds(4)).header("Accept","application/json").GET().build();
   var response=http.send(request,HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
   if(response.statusCode()!=200||response.body().length()>65536)throw unavailable("地图服务暂时不可用，请稍后重试");
   var body=json.readTree(response.body());
   if(!"1".equals(body.path("status").asText())){
    String code=body.path("infocode").asText("");
    throw unavailable(switch(code){
     case "10001","10002","10005","10006","10007","10009","10012","10013" -> "高德 Key 或服务授权不正确，请管理员检查 Web 服务 Key 及 IP 白名单";
     case "10003","10004","10010","10014","10019","10020","10021","10044","10045" -> "高德调用额度或频率受限，请稍后重试或联系管理员";
     default -> "高德地址解析未成功，请稍后重试";
    });
   }
   return body;
  }catch(ResponseStatusException ex){throw ex;}catch(InterruptedException ex){Thread.currentThread().interrupt();throw unavailable("地址解析已中断，请重试");}
  catch(Exception ex){throw unavailable(ex instanceof HttpTimeoutException?"地址解析超时，可保留坐标后重试":"暂时无法连接地图服务，可保留坐标后重试");}
 }
 static ResponseStatusException unavailable(String message){return new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,message);}
}
