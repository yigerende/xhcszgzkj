package com.xinhuachao.platform.audit;

import java.io.IOException;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.util.ContentCachingResponseWrapper;
import com.xinhuachao.platform.identity.RedisBoundaryFilter;

/** Runs inside SecurityContextHolderFilter, before identity refresh, CSRF, login and authorization. */
public final class AuditRequestFilter extends OncePerRequestFilter {
    private final AuditService audit;
    public AuditRequestFilter(AuditService audit) {this.audit=audit;}
    @Override protected boolean shouldNotFilter(HttpServletRequest req) {
        return !req.getRequestURI().startsWith("/api/") || (req.getMethod().equals("GET")&&req.getRequestURI().equals("/api/auth/csrf"));
    }
    @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain) throws IOException,ServletException {
        var state=new AuditContext.State();state.operation=AuditCatalog.resolve(req);state.ip=req.getRemoteAddr();
        state.device=device(req.getHeader("User-Agent"));
        var source=req.getHeader("X-XHC-Surface");
        state.source="portal".equals(source)||"admin".equals(source)?source:"api";
        state.details.put("sourceDeclared",!state.source.equals("api"));
        state.details.put("method",req.getMethod());
        var wrapped=new ContentCachingResponseWrapper(res);
        AuditContext.set(state);req.setAttribute(RedisBoundaryFilter.STATE_ATTRIBUTE,state);res.setHeader("X-Request-Id",state.requestId.toString());
        try {
            try {
                audit.identify(state,SecurityContextHolder.getContext().getAuthentication());
                if((state.operation.action().equals("auth:login")||state.operation.action().equals("feishu:login"))&&req.getMethod().equals("POST")) {
                    state.details.put("attemptedAccount",AuditCatalog.identifier(req.getParameter("username")));
                }
                state.attemptId=audit.independent(state,"ATTEMPT","PENDING",0);
            } catch(RuntimeException e) {
                if(RedisBoundaryFilter.isRedisFailure(e))throw new ServletException(e);
                unavailable(wrapped,state);wrapped.copyBodyToResponse();return;
            }
            try {chain.doFilter(req,wrapped);}
            catch(Exception e) {
                if(RedisBoundaryFilter.isRedisFailure(e))throw new ServletException(e);
                // Log exception types and code locations only; never exception messages or payloads.
                Throwable diagnostic=e;
                for(int depth=0;diagnostic!=null&&depth<8;depth++,diagnostic=diagnostic.getCause()) {
                    var frames=java.util.Arrays.stream(diagnostic.getStackTrace()).limit(4).map(StackTraceElement::toString).toList();
                    LoggerFactory.getLogger(AuditRequestFilter.class).error("Request failed; requestId={}, exceptionType={}, frames={}",state.requestId,diagnostic.getClass().getName(),frames);
                }
                // Keep framework/DB exception text and payloads out of audit and client responses.
                state.reason=e instanceof AuditService.Unavailable?"AUDIT_UNAVAILABLE":"SERVER_ERROR";
                wrapped.resetBuffer();wrapped.setStatus(e instanceof AuditService.Unavailable?503:500);
                wrapped.setContentType("application/json;charset=UTF-8");
                wrapped.getWriter().write("{\"message\":\"操作未完成，请稍后重试\"}");
            }
            int status=wrapped.getStatus();
            String outcome=status<400?"SUCCESS":status==401||status==403||status==429?"DENIED":"FAILURE";
            if((state.operation.action().equals("auth:login")||state.operation.action().equals("feishu:login"))&&status==401)outcome="FAILURE";
            if((state.operation.action().equals("auth:login")||state.operation.action().equals("feishu:login"))&&status>=400) {
                SecurityContextHolder.clearContext();if(req.getSession(false)!=null)req.getSession(false).invalidate();
            }
            if(state.reason==null && status>=400)state.reason=reason(status);
            if(state.businessCommitted)state.details.put("businessCommitted",true);
            try {audit.independent(state,state.businessCommitted?"RESPONSE":state.clientReported?"CLIENT":"RESULT",outcome,status);}
            catch(RuntimeException e) {
                // ATTEMPT remains durable; a committed BUSINESS event remains durable as well.
                // No unaudited successful read/login response is released.
                if((state.operation.action().equals("auth:login")||state.operation.action().equals("feishu:login"))) {
                    SecurityContextHolder.clearContext();if(req.getSession(false)!=null)req.getSession(false).invalidate();
                }
                unavailable(wrapped,state);
            }
            wrapped.copyBodyToResponse();
        } finally {AuditContext.clear();}
    }
    private static void unavailable(ContentCachingResponseWrapper res,AuditContext.State state) throws IOException {
        LoggerFactory.getLogger(AuditRequestFilter.class).error("Audit storage unavailable; requestId={}, businessCommitted={}",state.requestId,state.businessCommitted);
        res.resetBuffer();res.setStatus(503);res.setContentType("application/json;charset=UTF-8");
        res.getWriter().write(state.businessCommitted?"{\"message\":\"业务已保存，但响应记录异常；请刷新核对，勿重复提交\"}":"{\"message\":\"审计服务暂时不可用，本次操作未放行，请稍后重试\"}");
    }
    private static String reason(int status) {return switch(status) {case 400->"VALIDATION_FAILED";case 401->"AUTHENTICATION_REQUIRED";case 403->"ACCESS_DENIED";case 404->"NOT_FOUND_OR_NOT_OWNED";case 409->"VERSION_OR_STATE_CONFLICT";case 503->"SERVICE_UNAVAILABLE";default->"REQUEST_FAILED";};}
    private static String device(String ua) {
        if(ua==null)return "未知终端";
        String os=ua.contains("Windows")?"Windows":ua.contains("Android")?"Android":ua.contains("iPhone")?"iOS":ua.contains("Mac")?"macOS":ua.contains("Linux")?"Linux":"其他系统";
        String browser=ua.contains("Edg/")?"Edge":ua.contains("Chrome/")?"Chrome":ua.contains("Firefox/")?"Firefox":ua.contains("Safari/")?"Safari":"API/其他客户端";
        return os+" / "+browser;
    }
}
