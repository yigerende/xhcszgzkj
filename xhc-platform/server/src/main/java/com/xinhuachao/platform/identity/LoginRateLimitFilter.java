package com.xinhuachao.platform.identity;

import java.io.IOException;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.web.filter.OncePerRequestFilter;
import com.xinhuachao.platform.audit.AuditContext;

final class LoginRateLimitFilter extends OncePerRequestFilter {
    private final LoginRateLimiter limiter;
    LoginRateLimitFilter(LoginRateLimiter limiter) {this.limiter=limiter;}
    @Override protected boolean shouldNotFilter(HttpServletRequest request) {
        return !request.getMethod().equals("POST")||!request.getRequestURI().equals("/api/auth/login");
    }
    @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain) throws ServletException,IOException {
        long wait=limiter.attempt(req.getRemoteAddr(),req.getParameter("username"));
        if(wait>0) {
            AuditContext.reason("LOGIN_RATE_LIMITED");AuditContext.detail("retryAfterSeconds",wait);
            res.setStatus(429);res.setHeader("Retry-After",String.valueOf(wait));res.setContentType("application/json;charset=UTF-8");
            res.getWriter().write("{\"message\":\"登录尝试过于频繁，请稍后重试\"}");return;
        }
        chain.doFilter(req,res);
    }
}
