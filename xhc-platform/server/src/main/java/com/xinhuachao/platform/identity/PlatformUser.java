package com.xinhuachao.platform.identity;

import java.util.Collection;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.User;

/** Credential-free after authentication; revision is checked against PostgreSQL on every request. */
public final class PlatformUser extends User {
    private static final long serialVersionUID=1L;
    private final long authVersion;
    public PlatformUser(String username,String password,boolean enabled,Collection<? extends GrantedAuthority> authorities,long authVersion) {
        super(username,password,enabled,true,true,true,authorities);this.authVersion=authVersion;
    }
    public long authVersion(){return authVersion;}
}
