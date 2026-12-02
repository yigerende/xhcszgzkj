package com.xinhuachao.platform.audit;

import java.util.*;
import org.springframework.core.MethodParameter;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.http.server.*;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseBodyAdvice;

/** Only metadata, never request/response bodies. */
@ControllerAdvice
public class AuditResponseAdvice implements ResponseBodyAdvice<Object> {
    @Override public boolean supports(MethodParameter type,Class<? extends HttpMessageConverter<?>> converter) {return true;}
    @Override public Object beforeBodyWrite(Object body,MethodParameter type,MediaType media,Class<? extends HttpMessageConverter<?>> converter,ServerHttpRequest request,ServerHttpResponse response) {
        if(body instanceof Collection<?> rows)AuditContext.detail("returnedCount",rows.size());
        if(body instanceof Map<?,?> map && map.get("items") instanceof Collection<?> rows)AuditContext.detail("returnedCount",rows.size());
        return body;
    }
}
