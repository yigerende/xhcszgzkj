package com.xinhuachao.platform.agent;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/agent")
public class AgentController {
    private final AgentRuntime runtime;
    public AgentController(AgentRuntime runtime) {this.runtime=runtime;}
    @GetMapping("/status") @org.springframework.security.access.prepost.PreAuthorize("hasAuthority('agent:read')") public AgentRuntime.Status status() {return runtime.status();}
}
