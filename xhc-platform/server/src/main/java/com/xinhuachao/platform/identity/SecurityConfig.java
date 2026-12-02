package com.xinhuachao.platform.identity;

import java.util.ArrayList;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.*;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfFilter;
import org.springframework.security.web.csrf.CsrfException;
import com.xinhuachao.platform.audit.*;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
@EnableMethodSecurity
public class SecurityConfig {
    @Bean PasswordEncoder passwordEncoder() { return new BCryptPasswordEncoder(); }

    @Bean UserDetailsService users(JdbcClient db,AccessPolicy policy) {
        return username -> {
            var user = db.sql("SELECT * FROM app_user WHERE username = :name").param("name", username).query().listOfRows().stream().findFirst()
                .orElseThrow(() -> new UsernameNotFoundException("账号不存在"));
            var authorities = new ArrayList<>(policy.permissions(username));
            db.sql("SELECT ur.role_code FROM user_role ur JOIN app_role r ON r.code=ur.role_code WHERE ur.username=:name AND r.enabled").param("name",username).query(String.class).list()
                .forEach(role -> authorities.add("ROLE_" + role));
            return new PlatformUser(username,(String)user.get("password_hash"),(Boolean)user.get("enabled"),
                authorities.stream().map(SimpleGrantedAuthority::new).toList(),((Number)user.get("auth_version")).longValue());
        };
    }

    @Bean SecurityFilterChain security(HttpSecurity http, UserDetailsService users, AuditService audit,LoginRateLimiter limiter,AccessPolicy policy,JdbcClient db) throws Exception {
        return http.csrf(csrf -> csrf.csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler()).ignoringRequestMatchers("/api/documents/office-bridge/*/callback"))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/auth/csrf", "/api/auth/login", "/actuator/health", "/error").permitAll()
                .requestMatchers(org.springframework.http.HttpMethod.GET,"/api/system-addresses","/api/auth/feishu/**","/api/branding","/api/branding/favicon","/api/branding/images/*.png").permitAll()
                .requestMatchers("/api/documents/office-bridge/*/file", "/api/documents/office-bridge/*/callback").permitAll()
                .requestMatchers("/api/docs/**", "/api/openapi/**", "/swagger-ui/**").hasRole("ADMIN")
                .requestMatchers("/api/admin/**").access((authentication,context)->{
                    var identity=authentication.get();var grants=identity.getAuthorities().stream().map(Object::toString).collect(java.util.stream.Collectors.toSet());
                    var request=context.getRequest();boolean allowed=grants.contains("ROLE_ADMIN") || identity.isAuthenticated()&&ManagementPages.apiAllowed(request.getRequestURI(),request.getMethod(),grants,policy.menuResources());
                    return new org.springframework.security.authorization.AuthorizationDecision(allowed);
                })
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(login -> login.loginProcessingUrl("/api/auth/login")
                .successHandler((req,res,auth) -> {audit.identify(AuditContext.current(),auth);limiter.succeeded(req.getRemoteAddr(),auth.getName());res.setContentType("application/json;charset=UTF-8"); res.getWriter().write("{\"ok\":true}");})
                .failureHandler((req,res,e) -> {AuditContext.reason("LOGIN_FAILED");res.setStatus(401); res.setContentType("application/json;charset=UTF-8"); res.getWriter().write("{\"message\":\"账号或密码错误\"}");}))
            .logout(logout -> logout.logoutUrl("/api/auth/logout").invalidateHttpSession(true).deleteCookies("XHC_SESSION")
                .logoutSuccessHandler((req,res,auth) -> res.setStatus(204)))
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((req,res,e) -> {AuditContext.reason("AUTHENTICATION_REQUIRED");res.setStatus(401);res.setContentType("application/json;charset=UTF-8");res.getWriter().write("{\"message\":\"请先登录\"}");})
                .accessDeniedHandler((req,res,e) -> {AuditContext.reason(e instanceof CsrfException?"CSRF_REJECTED":"ACCESS_DENIED");res.setStatus(403);res.setContentType("application/json;charset=UTF-8");res.getWriter().write("{\"message\":\"无权操作或请求验证已过期\"}");}))
            .addFilterBefore(new CurrentIdentityFilter(users,db), CsrfFilter.class)
            .addFilterBefore(new AuditRequestFilter(audit), CurrentIdentityFilter.class)
            .addFilterBefore(new LoginRateLimitFilter(limiter), UsernamePasswordAuthenticationFilter.class)
            .build();
    }
}
