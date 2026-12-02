package com.xinhuachao.platform.identity;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class LoginRateLimiter {
    private final StringRedisTemplate redis;
    private final String prefix;
    private final int window,accountLimit,ipLimit;
    private static final DefaultRedisScript<Long> ATTEMPT=new DefaultRedisScript<>("""
      local blocked = 0
      for i,key in ipairs(KEYS) do
        local count = redis.call('INCR',key)
        if count == 1 then redis.call('EXPIRE',key,ARGV[1]) end
        if count > tonumber(ARGV[i+1]) then
          blocked = math.max(blocked,redis.call('TTL',key))
        end
      end
      return blocked
      """,Long.class);
    public LoginRateLimiter(StringRedisTemplate redis,@Value("${xhc.redis.prefix}") String prefix,
        @Value("${xhc.login-limit.window-seconds}") int window,@Value("${xhc.login-limit.account-attempts}") int accountLimit,
        @Value("${xhc.login-limit.ip-attempts}") int ipLimit) {
        this.redis=redis;this.prefix=prefix;this.window=window;this.accountLimit=accountLimit;this.ipLimit=ipLimit;
        if(window<1||accountLimit<1||ipLimit<accountLimit)throw new IllegalArgumentException("Invalid login limits");
    }
    public long attempt(String ip,String account) {
        var result=redis.execute(ATTEMPT,List.of(ipKey(ip),accountKey(ip,account)),String.valueOf(window),String.valueOf(ipLimit),String.valueOf(accountLimit));
        if(result==null)throw new IllegalStateException("Login limiter did not return a result");
        return result;
    }
    public void succeeded(String ip,String account) {redis.delete(accountKey(ip,account));}
    // Same IP shares a Redis hash slot. Only the server connection address is used, never X-Forwarded-For.
    private String ipKey(String ip) {return prefix+":login:{"+digest(ip)+"}:ip";}
    private String accountKey(String ip,String account) {return prefix+":login:{"+digest(ip)+"}:account:"+digest(account==null?"":account);}
    private static String digest(String value) {
        try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));}
        catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}
    }
}
