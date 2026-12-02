package com.xinhuachao.platform.agent;

import org.springframework.stereotype.Component;

@Component
public class UnconfiguredRuntime implements AgentRuntime {
    public Status status() { return new Status("unconfigured",false,"尚未连接 Agent 服务，当前无法执行 AI 任务"); }
}
