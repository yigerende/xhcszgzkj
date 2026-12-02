package com.xinhuachao.platform.identity;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import io.lettuce.core.ClientOptions;
import io.lettuce.core.resource.Delay;
import org.springframework.boot.data.redis.autoconfigure.ClientResourcesBuilderCustomizer;
import org.springframework.boot.data.redis.autoconfigure.LettuceClientOptionsBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods=false)
public class RedisClientConfig {
    @Bean ClientResourcesBuilderCustomizer boundedRedisReconnect() {
        return builder->builder.reconnectDelay(Delay.exponential(Duration.ofMillis(100),Duration.ofSeconds(2),2,TimeUnit.MILLISECONDS));
    }
    @Bean LettuceClientOptionsBuilderCustomizer rejectDisconnectedRedisCommands() {
        return builder->builder.disconnectedBehavior(ClientOptions.DisconnectedBehavior.REJECT_COMMANDS).requestQueueSize(1024);
    }
}
