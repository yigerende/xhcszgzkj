package com.xinhuachao.platform.identity;

import java.io.IOException;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.SessionRepositoryFilter;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.util.ContentCachingResponseWrapper;
import org.slf4j.LoggerFactory;
import com.xinhuachao.platform.audit.*;

/** Outside the Redis session filter: storage failures must not bypass audit or release a response. */
public final class RedisBoundaryFilter extends OncePerRequestFilter {
    public static final String STATE_ATTRIBUTE=RedisBoundaryFilter.class.getName()+".auditState";
    private final AuditService audit;
    RedisBoundaryFilter(AuditService audit){this.audit=audit;}
    @Override protected boolean shouldNotFilter(HttpServletRequest req){return !req.getRequestURI().startsWith("/api/");}
    public static boolean isRedisFailure(Throwable error) {
        for(Throwable e=error;e!=null;e=e.getCause()) {
            String name=e.getClass().getName();
            if(name.startsWith("org.springframework.data.redis.")||name.startsWith("io.lettuce.core."))return true;
        }
        return false;
    }
    @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain) throws IOException,ServletException {
        var buffer=new ContentCachingResponseWrapper(res);
        try {chain.doFilter(req,buffer);}
        catch(Exception e) {
            if(!isRedisFailure(e)) {
                if(e instanceof IOException io)throw io;
                if(e instanceof ServletException servlet)throw servlet;
                throw new ServletException(e);
            }
            var state=(AuditContext.State)req.getAttribute(STATE_ATTRIBUTE);
            if(state==null) {
                state=new AuditContext.State();state.operation=AuditCatalog.resolve(req);state.ip=req.getRemoteAddr();
                var source=req.getHeader("X-XHC-Surface");state.source="admin".equals(source)||"portal".equals(source)?source:"api";
                state.details.put("identityUnavailable",true);
                state.details.put("method",req.getMethod());
            }
            state.reason="REDIS_UNAVAILABLE";state.clientReported=false;
            state.details.put("businessCommitted",state.businessCommitted);
            try {
                if(state.attemptId==0)state.attemptId=audit.independent(state,"ATTEMPT","PENDING",0);
                audit.independent(state,"RESPONSE","FAILURE",503);
            } catch(RuntimeException failure) {
                Throwable root=failure;while(root.getCause()!=null)root=root.getCause();
                LoggerFactory.getLogger(RedisBoundaryFilter.class).error("Redis and audit recording unavailable; requestId={}, causeType={}",state.requestId,root.getClass().getName());
            }
            buffer.resetBuffer();buffer.setStatus(503);buffer.setHeader("X-Request-Id",state.requestId.toString());
            buffer.setContentType("application/json;charset=UTF-8");
            buffer.getWriter().write(state.businessCommitted?"{\"message\":\"业务已保存，会话服务异常；请恢复后核对，勿重复提交\"}":"{\"message\":\"会话服务暂时不可用，请稍后重试\"}");
        }
        buffer.copyBodyToResponse();
    }
    @Configuration(proxyBeanMethods=false)
    public static class Registration {
        @Bean FilterRegistrationBean<RedisBoundaryFilter> redisFailureBoundary(AuditService audit) {
            var registration=new FilterRegistrationBean<>(new RedisBoundaryFilter(audit));
            registration.setOrder(SessionRepositoryFilter.DEFAULT_ORDER-1);return registration;
        }
    }
}
