package com.xinhuachao.platform.identity;

import java.net.URI;
import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

/** One authoritative address book. Empty values never silently become production localhost URLs. */
@Service public class SystemAddressService {
 private final JdbcClient db;
 public SystemAddressService(JdbcClient db){this.db=db;}
 public Map<String,Object> settings(){return db.sql("SELECT version,api_url,pc_url,mobile_url,admin_url,agent_pc_url,agent_mobile_url FROM system_address_settings WHERE id").query().singleRow();}
 public static String validate(String value,boolean originOnly){
  String v=value==null?"":value.trim();if(v.isEmpty())return "";
  try {var u=URI.create(v);boolean local=Set.of("localhost","127.0.0.1","[::1]").contains(Objects.toString(u.getHost(),""));
   if(v.length()>500||u.getHost()==null||u.getRawUserInfo()!=null||u.getRawQuery()!=null||u.getRawFragment()!=null||v.contains("\\")||v.contains("%")||!("https".equals(u.getScheme())||local&&"http".equals(u.getScheme()))||originOnly&&!Set.of("","/").contains(u.getPath()))throw new IllegalArgumentException();
   return v.replaceAll("/+$","");
  }catch(Exception ex){throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"请输入 HTTPS 访问地址（本机测试允许 HTTP），不含账号、查询参数或锚点；服务地址只填域名和端口");}
 }
 public String url(String kind,String path){var base=Objects.toString(settings().get(kind+"_url"),"");return base.isEmpty()?"":base+(path.startsWith("/")?path:"/"+path);}
 public String required(String kind,String path){String result=url(kind,path);if(result.isEmpty())throw new ResponseStatusException(HttpStatus.CONFLICT,"请先在基础设置配置系统访问地址");return result;}
 public void requireSharedHost(){var s=settings();String host=URI.create(required("api","/")).getHost();for(String k:List.of("pc_url","mobile_url")){String v=Objects.toString(s.get(k),"");if(v.isEmpty()||!Objects.equals(host,URI.create(v).getHost()))throw new ResponseStatusException(HttpStatus.CONFLICT,"飞书免登要求服务、PC 与手机入口使用同一主机名，以便安全共享登录会话");}}
}
