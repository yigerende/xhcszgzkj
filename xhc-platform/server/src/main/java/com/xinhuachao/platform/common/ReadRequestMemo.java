package com.xinhuachao.platform.common;

import java.util.HashMap;
import java.util.Map;
import java.util.function.Supplier;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

/** Reuse metadata within one read request only. Never survives an HTTP request or policy lock. */
public final class ReadRequestMemo {
 private static final String KEY=ReadRequestMemo.class.getName();
 private ReadRequestMemo(){}
 @SuppressWarnings("unchecked") public static <T>T get(String key,Supplier<T> loader){
  if(!(RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes a)||!"GET".equals(a.getRequest().getMethod())||Boolean.TRUE.equals(a.getRequest().getAttribute(KEY+".disabled")))return loader.get();
  var request=a.getRequest();var memo=(Map<String,Object>)request.getAttribute(KEY);
  if(memo==null){memo=new HashMap<>();request.setAttribute(KEY,memo);}
  if(memo.containsKey(key))return (T)memo.get(key);
  T value=loader.get();memo.put(key,value);return value;
 }
 public static void disable(){if(RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes a){a.getRequest().removeAttribute(KEY);a.getRequest().setAttribute(KEY+".disabled",true);}}
}
