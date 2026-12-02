package com.xinhuachao.platform.audit;

import java.util.*;

/** Request-local evidence; never populated from arbitrary client event fields. */
public final class AuditContext {
    private static final ThreadLocal<State> CURRENT=new ThreadLocal<>();
    private AuditContext() {}
    public static State current() { return CURRENT.get(); }
    static void set(State state) { CURRENT.set(state); }
    static void clear() { CURRENT.remove(); }
    public static void reason(String code) { if(current()!=null) current().reason=code; }
    public static void detail(String key,Object value) { if(current()!=null && value!=null) current().details.put(key,value); }
    /** Explicit background-job identity; never inherits a request thread's credentials. */
    public static AutoCloseable system(String actor,String delegatedActor) {
        var previous=current();var state=new State();state.actor=actor;state.actorType="SYSTEM";state.source="system";
        state.details.put("delegatedActor",delegatedActor);set(state);return ()->{if(previous==null)clear();else set(previous);};
    }
    public static final class State {
        public final UUID requestId=UUID.randomUUID();
        public final long started=System.nanoTime();
        public long attemptId;
        public String actor="anonymous", actorType="ANONYMOUS", actorName,orgId,orgName;
        public List<String> roles=List.of();
        public AuditCatalog.Operation operation;
        public String source="api",ip,device,reason;
        public boolean businessCommitted,clientReported;
        public final Map<String,Object> details=new LinkedHashMap<>();
    }
}
