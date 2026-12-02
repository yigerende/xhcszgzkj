package com.xinhuachao.platform.agent;

/** Adapter contract. Enterprise authorization must complete before any runtime call. */
public interface AgentRuntime {
    record Status(String provider, boolean connected, String message) {}
    Status status();
}
