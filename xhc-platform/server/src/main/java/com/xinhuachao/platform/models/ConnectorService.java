package com.xinhuachao.platform.models;

import java.util.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.spec.*;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Value;
import static com.xinhuachao.platform.models.ModelSchema.*;

@Service public class ConnectorService {
 final ModelService s;private final Set<String> origins;private final byte[] key;
 public ConnectorService(ModelService s,@Value("${XHC_CONNECTOR_ALLOWED_ORIGINS:http://127.0.0.1:18190}") String origins,@Value("${XHC_CONNECTOR_KEY:}") String key){this.s=s;this.origins=new HashSet<>(Arrays.asList(origins.split(",")));this.key=key.isBlank()?null:Base64.getDecoder().decode(key);}
 public void validate(Map<String,Object> d){if(d==null||!d.keySet().equals(Set.of("url","method","idempotent","headers","timeoutMs"))||!Arrays.asList("GET","POST","PUT").contains(d.get("method"))||!(d.get("idempotent") instanceof Boolean)||!(d.get("headers") instanceof Map<?,?> headers)||headers.size()>8||!(d.get("timeoutMs") instanceof Number n)||n.intValue()!=n.doubleValue()||n.intValue()<500||n.intValue()>5000)throw bad("连接器契约无效");uri(String.valueOf(d.get("url")));for(var e:headers.entrySet()){String name=String.valueOf(e.getKey());if(!Arrays.asList("Accept","Content-Type","X-System-Code").contains(name)||!(e.getValue() instanceof String v)||v.length()>200||v.contains("\r")||v.contains("\n"))throw bad("请求头仅允许登记的非敏感字段；凭据请使用专用输入框");}}
 public URI uri(String value){try{URI uri=new URI(value);String origin=uri.getScheme()+"://"+uri.getHost()+(uri.getPort()<0?"":":"+uri.getPort());if(!origins.contains(origin)||uri.getRawUserInfo()!=null||uri.getRawFragment()!=null||uri.getRawQuery()!=null||value.length()>500||uri.getHost()==null||!(uri.getScheme().equals("https")||origin.equals("http://127.0.0.1:18190")))throw bad("地址不在服务器登记的允许范围内；测试仅开放本机 18190，正式地址由运维登记");return uri;}catch(URISyntaxException e){throw bad("接口地址格式错误");}}
 public String encrypt(String secret){if(secret==null)return null;if(secret.isEmpty())return null;if(secret.length()>4000||secret.contains("\r")||secret.contains("\n"))throw bad("接口凭据格式错误");if(key==null||key.length!=32)throw bad("服务器尚未配置连接器凭据加密密钥");try{byte[] nonce=new byte[12];new SecureRandom().nextBytes(nonce);var cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,new SecretKeySpec(key,"AES"),new GCMParameterSpec(128,nonce));byte[] encrypted=cipher.doFinal(secret.getBytes(StandardCharsets.UTF_8));return Base64.getEncoder().encodeToString(nonce)+"."+Base64.getEncoder().encodeToString(encrypted);}catch(Exception e){throw new IllegalStateException("Credential encryption unavailable");}}
 public String decrypt(String value){if(value==null)return null;try{String[] parts=value.split("\\.");var cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.DECRYPT_MODE,new SecretKeySpec(key,"AES"),new GCMParameterSpec(128,Base64.getDecoder().decode(parts[0])));return new String(cipher.doFinal(Base64.getDecoder().decode(parts[1])),StandardCharsets.UTF_8);}catch(Exception e){throw new IllegalStateException("Credential decryption unavailable");}}
 public Map<String,Object> release(String id,int version){return s.db.sql("SELECT r.*,r.definition::text AS definition_json,c.enabled,c.secret_cipher FROM integration_connector_release r JOIN integration_connector c ON c.id=r.connector_id WHERE r.connector_id=:id AND r.version=:v AND c.enabled").param("id",id).param("v",version).query().listOfRows().stream().findFirst().orElseThrow(()->bad("连接器未发布或已停用"));}
}
