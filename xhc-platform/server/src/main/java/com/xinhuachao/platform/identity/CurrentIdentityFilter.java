package com.xinhuachao.platform.identity;

import java.io.IOException;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.CredentialsContainer;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.*;
import org.springframework.web.filter.OncePerRequestFilter;

/** Refresh current identity and permissions so account disabling/revocation takes effect immediately. */
final class CurrentIdentityFilter extends OncePerRequestFilter {
    private final UserDetailsService users;
    private final org.springframework.jdbc.core.simple.JdbcClient db;
    CurrentIdentityFilter(UserDetailsService users,org.springframework.jdbc.core.simple.JdbcClient db) { this.users=users;this.db=db; }
    @Override protected void doFilterInternal(HttpServletRequest request,HttpServletResponse response,FilterChain chain) throws ServletException,IOException {
        var auth=SecurityContextHolder.getContext().getAuthentication();
        if(auth!=null && auth.isAuthenticated() && !(auth instanceof AnonymousAuthenticationToken)) {
            try {
                var user=users.loadUserByUsername(auth.getName());
                Object binding=request.getSession(false)==null?null:request.getSession(false).getAttribute("XHC_FEISHU");
                if(binding instanceof java.util.Map<?,?> f){long valid=db.sql("SELECT count(*) FROM feishu_application a JOIN feishu_identity_mapping m ON m.tenant_key=a.tenant_key WHERE a.id=:a AND a.version=:av AND a.enabled AND a.sso_enabled AND a.deleted_at IS NULL AND m.id=:m AND m.version=:mv AND m.enabled AND m.confirmed AND m.kind='USER' AND m.local_id=:u").param("a",java.util.UUID.fromString(f.get("app").toString())).param("av",f.get("appVersion")).param("m",java.util.UUID.fromString(f.get("mapping").toString())).param("mv",f.get("mappingVersion")).param("u",auth.getName()).query(Long.class).single();if(valid!=1)throw new UsernameNotFoundException("External identity revoked");}
                if(!user.isEnabled() || !(user instanceof PlatformUser current) || !(auth.getPrincipal() instanceof PlatformUser previous) || current.authVersion()!=previous.authVersion())
                    throw new UsernameNotFoundException("Account credentials or status changed");
                if(user instanceof CredentialsContainer credentials) credentials.eraseCredentials();
                SecurityContextHolder.getContext().setAuthentication(UsernamePasswordAuthenticationToken.authenticated(user,null,user.getAuthorities()));
            } catch(UsernameNotFoundException e) {
                com.xinhuachao.platform.audit.AuditContext.reason("ACCOUNT_REVOKED");
                SecurityContextHolder.clearContext();
                if(request.getSession(false)!=null) request.getSession(false).invalidate();
                response.setStatus(401);response.setContentType("application/json;charset=UTF-8");
                response.getWriter().write("{\"message\":\"账号状态已变更，请重新登录\"}");return;
            }
        }
        chain.doFilter(request,response);
    }
}
