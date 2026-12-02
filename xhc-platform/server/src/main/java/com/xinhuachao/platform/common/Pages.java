package com.xinhuachao.platform.common;

import java.util.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.AuditContext;

/** Shared database pagination contract. Authorization and filters must be inside the query. */
public final class Pages {
 private Pages(){}
 public static void validate(int page,int size){if(page<1||page>1000000||!Set.of(10,50,100,1000).contains(size))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"分页参数无效：每页仅支持 10、50、100、1000 条");}
 public static long offset(int page,int size){validate(page,size);return (long)(page-1)*size;}
 public static Map<String,Object> result(List<?> items,long total,int page,int size){validate(page,size);AuditContext.detail("page",page);AuditContext.detail("pageSize",size);AuditContext.detail("returnedCount",items.size());return new LinkedHashMap<>(Map.of("items",items,"total",total,"page",page,"pageSize",size));}
 public static Map<String,Object> query(JdbcClient db,String select,String from,String order,Map<String,?> params,int page,int size){
  validate(page,size);long total=db.sql("SELECT count(*) "+from).params(params).query(Long.class).single();
  var items=db.sql("SELECT "+select+" "+from+" ORDER BY "+order+" LIMIT :pageLimit OFFSET :pageOffset").params(params).param("pageLimit",size).param("pageOffset",offset(page,size)).query().listOfRows();
  return result(items,total,page,size);
 }
}
