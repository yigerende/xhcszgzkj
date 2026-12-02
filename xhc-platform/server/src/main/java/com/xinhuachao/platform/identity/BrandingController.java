package com.xinhuachao.platform.identity;

import java.util.*;
import java.io.*;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.security.MessageDigest;
import javax.imageio.ImageIO;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.audit.*;

/** Public brand display is independent of business authorization; only authorized configuration can change it. */
@RestController
public class BrandingController {
 private final JdbcClient db;private final AccessPolicy policy;private final AuditService audit;private final ObjectMapper json;
 private final Map<String,Object> catalog;
 public BrandingController(JdbcClient db,AccessPolicy policy,AuditService audit,ObjectMapper json)throws IOException{
  this.db=db;this.policy=policy;this.audit=audit;this.json=json;
  try(var in=new ClassPathResource("branding/marks.json").getInputStream()){catalog=json.readValue(in,Map.class);}
 }
 public record Save(@Min(1) int version,@NotNull Map<String,Object> settings,
  @Size(max=400000) String assistantUpload,@Size(max=400000) String faviconUpload,
  Boolean clearAssistantImage,Boolean clearFaviconImage){}
 private Map<String,Object> row(boolean lock){return db.sql("SELECT version,definition::text AS config FROM platform_branding WHERE id=true"+(lock?" FOR UPDATE":"")).query().singleRow();}
 private Map<String,Object> config(Map<String,Object> row){return json.readValue((String)row.get("config"),Map.class);}
 private Map<String,Object> display(Map<String,Object> row){var out=new LinkedHashMap<>(config(row));out.put("version",row.get("version"));out.putIfAbsent("systemThemeSuite","current");for(String kind:java.util.List.of("assistant","favicon")){Object hash=out.remove(kind+"ImageHash");out.put(kind+"ImageUrl",hash==null?"":"/api/branding/images/"+kind+".png?v="+hash);}return out;}
 @GetMapping("/api/branding") public ResponseEntity<Map<String,Object>> display(){return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(display(row(false)));}
 @GetMapping("/api/admin/branding") @PreAuthorize("hasAuthority('platform:read')") public Map<String,Object> settings(){return display(row(false));}
 @GetMapping("/api/admin/system-theme") @PreAuthorize("hasAuthority('platform:read')")
 public Map<String,Object> systemTheme(){var r=row(false);return Map.of("version",r.get("version"),"suite",config(r).getOrDefault("systemThemeSuite","current"));}
 public record ThemeSave(@Min(1) int version,@NotNull String suite){}
 @PutMapping("/api/admin/system-theme") @PreAuthorize("hasAuthority('branding:write')") @Transactional
 public Map<String,Object> saveSystemTheme(@Valid @RequestBody ThemeSave input,Authentication auth){
  policy.lockChanges();if(!policy.permissions(auth.getName()).containsAll(Set.of("platform:read","branding:write")))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"无权维护系统主题");
  if(!Set.of("current","clarity","operations").contains(input.suite()))throw bad("请选择内置系统主题套装");
  var r=row(true);int version=((Number)r.get("version")).intValue();if(version!=input.version())throw new ResponseStatusException(HttpStatus.CONFLICT,"系统展示配置已更新，请重新加载后切换");
  var d=new LinkedHashMap<>(config(r));Object before=d.getOrDefault("systemThemeSuite","current");d.put("systemThemeSuite",input.suite());var encoded=json.writeValueAsString(d);
  db.sql("UPDATE platform_branding SET definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=true").param("d",encoded).param("u",auth.getName()).update();
  db.sql("INSERT INTO platform_branding_revision(version,definition,actor) VALUES(:v,CAST(:d AS jsonb),:u)").param("v",version+1).param("d",encoded).param("u",auth.getName()).update();
  audit.record(AuditCatalog.op("config","系统主题","system-theme:save","切换系统主题套装","branding","platform"),"系统主题",java.util.List.of(AuditService.change("systemThemeSuite","系统主题套装",before,input.suite())),Map.of("version",version+1,"scope","PC/MOBILE/ADMIN/AGENT"));
  return display(row(false));
 }
 @PutMapping("/api/admin/branding") @PreAuthorize("hasAuthority('branding:write')") @Transactional
 public Map<String,Object> save(@Valid @RequestBody Save input,Authentication auth){
  policy.lockChanges();if(!policy.permissions(auth.getName()).containsAll(Set.of("platform:read","branding:write")))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"无权维护品牌配置");
  var old=row(true);int version=((Number)old.get("version")).intValue();if(version!=input.version())throw new ResponseStatusException(HttpStatus.CONFLICT,"品牌配置已被修改，请重新加载后保存");
  var d=validate(input.settings());var previous=config(old);if(previous.containsKey("systemThemeSuite"))d.put("systemThemeSuite",previous.get("systemThemeSuite"));
  image(d,previous,"assistant",input.assistantUpload(),Boolean.TRUE.equals(input.clearAssistantImage()),auth.getName());
  image(d,previous,"favicon",input.faviconUpload(),Boolean.TRUE.equals(input.clearFaviconImage()),auth.getName());
  var encoded=json.writeValueAsString(d);
  db.sql("UPDATE platform_branding SET definition=CAST(:d AS jsonb),version=version+1,updated_by=:u,updated_at=now() WHERE id=true").param("d",encoded).param("u",auth.getName()).update();
  db.sql("INSERT INTO platform_branding_revision(version,definition,actor) VALUES(:v,CAST(:d AS jsonb),:u)").param("v",version+1).param("d",encoded).param("u",auth.getName()).update();
  var changes=new ArrayList<AuditService.Change>();
  for(String key:java.util.List.of("assistantName","assistantMark","assistantTheme","assistantMotion","faviconMark","faviconTheme","assistantImageHash","faviconImageHash"))if(!Objects.equals(previous.get(key),d.get(key)))changes.add(AuditService.change(key,key,previous.get(key),d.get(key)));
  audit.record(AuditCatalog.op("config","企业品牌","branding:save","保存助手与浏览器标签品牌配置","branding","platform"),"企业品牌",changes,Map.of("version",version+1));
  return display(row(false));
 }
 static Map<String,Object> validate(Map<String,Object> input){
  var keys=Set.of("assistantName","assistantMark","assistantTheme","assistantMotion","faviconMark","faviconTheme");
  if(!keys.equals(input.keySet()))throw bad("品牌配置字段不完整或包含不受支持的字段");
  var d=new LinkedHashMap<>(input);Object name=d.get("assistantName");
  if(!(name instanceof String s)||s.isBlank()||s.length()>20||s.chars().anyMatch(Character::isISOControl))throw bad("助手名称须为 1–20 个可显示字符");
  d.put("assistantName",((String)name).trim());
  for(String key:java.util.List.of("assistantMark","faviconMark"))if(!(d.get(key) instanceof String)||!Set.of("AI","SPARK_X","CHIP","MONOGRAM","XIN").contains(d.get(key)))throw bad("请选择内置品牌标识");
  for(String key:java.util.List.of("assistantTheme","faviconTheme"))if(!(d.get(key) instanceof String)||!Set.of("OCEAN","ROYAL","GRAPHITE").contains(d.get(key)))throw bad("请选择品牌配色");
  if(!(d.get("assistantMotion") instanceof Boolean))throw bad("请选择是否启用动效");return d;
 }
 private void image(Map<String,Object> out,Map<String,Object> previous,String kind,String upload,boolean clear,String actor){
  if(clear&&upload!=null)throw bad("移除图标时不能同时上传");
  String key=kind+"ImageHash";if(upload==null){if(!clear&&previous.containsKey(key))out.put(key,previous.get(key));return;}
  byte[] bytes=normalizeImage(upload);String hash;
  try{hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));}catch(Exception ex){throw new IllegalStateException(ex);}
  db.sql("INSERT INTO platform_brand_asset(hash,content,created_by) VALUES(:h,:c,:u) ON CONFLICT(hash) DO NOTHING").param("h",hash).param("c",bytes).param("u",actor).update();out.put(key,hash);
 }
 /** Inspect dimensions before decoding, discard metadata, and produce a bounded inert PNG. */
 static byte[] normalizeImage(String data){
  if(data==null||data.length()>400000||!data.startsWith("data:image/png;base64,"))throw bad("请上传 PNG/JPG/WebP 图标，经页面处理后保存");
  byte[] bytes;try{bytes=Base64.getDecoder().decode(data.substring(22));}catch(Exception e){throw bad("图标文件无效");}
  if(bytes.length>300000)throw bad("图标过大，请压缩后上传");
  try(var input=ImageIO.createImageInputStream(new ByteArrayInputStream(bytes))){
   var readers=ImageIO.getImageReaders(input);if(!readers.hasNext())throw bad("图标不是有效的图片");var reader=readers.next();
   try{reader.setInput(input);int w=reader.getWidth(0),h=reader.getHeight(0);if(w<1||h<1||w>1024||h>1024||!reader.getFormatName().equalsIgnoreCase("png"))throw bad("请使用不超过 1024 像素的 PNG 图标");
    var source=reader.read(0);var target=new BufferedImage(256,256,BufferedImage.TYPE_INT_ARGB);var g=target.createGraphics();
    try{g.setRenderingHint(RenderingHints.KEY_INTERPOLATION,RenderingHints.VALUE_INTERPOLATION_BICUBIC);double scale=Math.min(256.0/w,256.0/h);int width=Math.max(1,(int)Math.round(w*scale)),height=Math.max(1,(int)Math.round(h*scale));g.drawImage(source,(256-width)/2,(256-height)/2,width,height,null);}finally{g.dispose();}
    var output=new ByteArrayOutputStream();ImageIO.write(target,"png",output);return output.toByteArray();
   }finally{reader.dispose();}
  }catch(ResponseStatusException ex){throw ex;}catch(Exception ex){throw bad("图标无法读取，请更换图片");}
 }
 @GetMapping("/api/branding/images/{kind}.png") public ResponseEntity<byte[]> image(@PathVariable String kind){
  if(!Set.of("assistant","favicon").contains(kind))throw missing();Object hash=config(row(false)).get(kind+"ImageHash");if(hash==null)throw missing();return png(hash.toString());
 }
 @GetMapping("/api/branding/favicon") public ResponseEntity<byte[]> favicon(){
  var d=config(row(false));if(d.containsKey("faviconImageHash"))return png(d.get("faviconImageHash").toString());
  return ResponseEntity.ok().cacheControl(CacheControl.noCache()).contentType(MediaType.valueOf("image/svg+xml")).header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'").body(svg(d.get("faviconMark").toString(),d.get("faviconTheme").toString()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
 }
 private ResponseEntity<byte[]> png(String hash){byte[] bytes=db.sql("SELECT content FROM platform_brand_asset WHERE hash=:h").param("h",hash).query(byte[].class).optional().orElseThrow(BrandingController::missing);return ResponseEntity.ok().cacheControl(CacheControl.noCache()).contentType(MediaType.IMAGE_PNG).body(bytes);}
 private String svg(String mark,String theme){
  var t=(Map<String,String>)((Map<?,?>)catalog.get("themes")).get(theme);var m=(Map<String,Object>)((Map<?,?>)catalog.get("marks")).get(mark);
  if(mark.equals("SPARK_X")||mark.equals("AI")){
   var result=new StringBuilder("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 64 64\"><rect width=\"64\" height=\"64\" rx=\"16\" fill=\"#f0f4ff\"/>");
   for(var raw:(java.util.List<?>)m.get("paths")){var p=(Map<?,?>)raw;result.append("<path d=\"").append(p.get("d")).append("\" fill=\"none\" stroke=\"").append(t.get("ink")).append("\" stroke-width=\"2.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\" opacity=\"").append(p.get("opacity")).append("\"/>");}
   return result.append("</svg>").toString();
  }
  var s=new StringBuilder("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 64 64\"><defs><linearGradient id=\"g\" x2=\"1\" y2=\"1\"><stop stop-color=\"").append(t.get("start")).append("\"/><stop offset=\"1\" stop-color=\"").append(t.get("end")).append("\"/></linearGradient></defs><rect width=\"64\" height=\"64\" rx=\"17\" fill=\"url(#g)\"/>");
  for(var raw:(java.util.List<?>)m.get("paths")){var p=(Map<?,?>)raw;boolean stroke=Boolean.TRUE.equals(p.get("stroke"));s.append("<path d=\"").append(p.get("d")).append("\" fill=\"").append(stroke?"none":"white").append("\" stroke=\"").append(stroke?t.get("accent"):"none").append("\" stroke-width=\"2\" stroke-linecap=\"round\" opacity=\"").append(p.get("opacity")).append("\"/>");}
  if(mark.equals("XIN"))s.append("<text x=\"32\" y=\"45\" text-anchor=\"middle\" font-family=\"sans-serif\" font-weight=\"700\" font-size=\"39\" fill=\"white\">芯</text>");return s.append("</svg>").toString();
 }
 private static ResponseStatusException bad(String message){return new ResponseStatusException(HttpStatus.BAD_REQUEST,message);}
 private static ResponseStatusException missing(){return new ResponseStatusException(HttpStatus.NOT_FOUND,"图标不存在");}
}
