package com.xinhuachao.platform.audit;

import java.time.*;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

@RestController
@RequestMapping("/api/admin/audit")
@PreAuthorize("hasAuthority('audit:read')")
public class AuditController {
    private final JdbcClient db;
    private final ObjectMapper json;
    public AuditController(JdbcClient db,ObjectMapper json) {this.db=db;this.json=json;}
    private static final String COLUMNS="e.id,e.actor,e.actor_name,e.org_id,e.org_name,e.action,e.category,e.module,e.summary,e.object_type,e.object_name,e.resource_id,e.stage,e.outcome,e.trust,e.source,e.created_at,e.request_id,e.reason_code,e.http_status";
    // Pending means no result known at the query boundary; it is never inferred to be a failure.
    private static final String VISIBLE="(e.stage IN ('BUSINESS','RESULT','CLIENT','LEGACY','SYSTEM') OR (e.stage='RESPONSE' AND e.outcome<>'SUCCESS') OR (e.stage='ATTEMPT' AND NOT EXISTS (SELECT 1 FROM audit_event r WHERE r.request_id=e.request_id AND r.stage<>'ATTEMPT' AND r.id<=:snapshot)))";
    @GetMapping public List<Map<String,Object>> recent(@RequestParam(defaultValue="false") boolean humanOnly) {
        return db.sql("SELECT id,actor,actor_name,action,summary,module,resource_id,created_at FROM audit_event WHERE stage IN ('BUSINESS','LEGACY','SYSTEM') AND (NOT :humanOnly OR actor_type='HUMAN') ORDER BY id DESC LIMIT 100").param("humanOnly",humanOnly).query().listOfRows();
    }
    @GetMapping("/events") public Map<String,Object> events(
        @RequestParam(defaultValue="") String category,@RequestParam(defaultValue="") String outcome,
        @RequestParam(defaultValue="") String source,@RequestParam(defaultValue="") String actor,
        @RequestParam(defaultValue="") String department,@RequestParam(defaultValue="") String q,
        @RequestParam(required=false) String from,@RequestParam(required=false) String to,
        @RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,
        @RequestParam(required=false) Long snapshot) {
        if(page<1||page>10000||!Set.of(10,50,100,1000).contains(pageSize)||q.length()>100||actor.length()>100||department.length()>100) bad();
        allow(category,Set.of("access","config","business","legacy"));
        allow(outcome,Set.of("SUCCESS","FAILURE","DENIED","PENDING","UNKNOWN"));
        allow(source,Set.of("admin","portal","api","system","unknown"));
        Instant end=instant(to,Instant.now()),start=instant(from,end.minus(Duration.ofDays(7)));
        if(!start.isBefore(end)||Duration.between(start,end).compareTo(Duration.ofDays(90))>0) bad();
        long boundary=snapshot==null?AuditContext.current().attemptId-1:snapshot;
        if(boundary<0)bad();
        var params=new HashMap<String,Object>();params.put("snapshot",boundary);params.put("from",java.sql.Timestamp.from(start));params.put("to",java.sql.Timestamp.from(end));
        var where=new StringBuilder(" FROM audit_event e WHERE e.id<=:snapshot AND e.created_at>=:from AND e.created_at<=:to");
        for(var entry:Map.of("category",category,"outcome",outcome,"source",source,"actor",actor,"org_id",department).entrySet()) {
            if(!entry.getValue().isBlank()) {where.append(" AND e.").append(entry.getKey()).append("=:").append(entry.getKey());params.put(entry.getKey(),entry.getValue());}
        }
        if(!q.isBlank()) {where.append(" AND (position(lower(:q) in lower(concat_ws(' ',e.actor,e.actor_name,e.summary,e.action,e.object_name,e.resource_id,e.request_id::text)))>0)");params.put("q",q.trim());}
        AuditContext.detail("filters",Map.of("category",category,"outcome",outcome,"source",source,"hasActor",!actor.isBlank(),"hasDepartment",!department.isBlank(),"hasKeyword",!q.isBlank(),"from",start.toString(),"to",end.toString()));
        AuditContext.detail("page",page);AuditContext.detail("pageSize",pageSize);AuditContext.detail("snapshot",boundary);
        // Disjoint branches keep exact counts while allowing narrow partial indexes and an anti join.
        String settled="(e.stage IN ('BUSINESS','RESULT','CLIENT','LEGACY','SYSTEM') OR (e.stage='RESPONSE' AND e.outcome<>'SUCCESS'))";
        String openRequests="""
            SELECT request_id FROM audit_request_bounds
            WHERE first_attempt IS NOT NULL AND (first_result IS NULL OR first_result>first_attempt)
            AND int8range(least(first_attempt,first_result),first_result,'[)') @> CAST(:snapshot AS bigint)
            """;
        var counts=db.sql("SELECT outcome,sum(n)::bigint AS count FROM (SELECT e.outcome,count(*) n"+where+" AND "+settled+" GROUP BY e.outcome UNION ALL SELECT e.outcome,count(*) n"+where+" AND e.stage='ATTEMPT' AND e.request_id IS NULL GROUP BY e.outcome UNION ALL SELECT e.outcome,count(*) n"+where+" AND e.stage='ATTEMPT' AND e.request_id IN ("+openRequests+") GROUP BY e.outcome) counted GROUP BY outcome").params(params).query().listOfRows();
        long total=counts.stream().mapToLong(row->((Number)row.get("count")).longValue()).sum();
        params.put("limit",pageSize);params.put("offset",(page-1)*pageSize);
        var items=db.sql("SELECT "+COLUMNS+where+" AND "+VISIBLE+" ORDER BY e.id DESC LIMIT :limit OFFSET :offset").params(params).query().listOfRows();
        return Map.of("items",items,"total",total,"page",page,"pageSize",pageSize,"snapshot",boundary,"counts",counts,"from",start.toString(),"to",end.toString());
    }
    @GetMapping("/events/{id}")
    @PreAuthorize("hasAuthority('audit:read') and hasAuthority('audit:detail')")
    public Map<String,Object> detail(@PathVariable long id) {
        var rows=db.sql("SELECT "+COLUMNS+",e.actor_type,e.roles::text,e.ip,e.device,e.parent_id,e.duration_ms,e.details::text,e.changes::text FROM audit_event e WHERE e.id=:id").param("id",id).query().listOfRows();
        if(rows.isEmpty())throw new ResponseStatusException(HttpStatus.NOT_FOUND,"审计记录不存在");
        var event=new LinkedHashMap<>(rows.getFirst());
        for(String key:List.of("roles","details","changes")) event.put(key,json.readValue((String)event.get(key),Object.class));
        var chain=event.get("request_id")==null?List.of():db.sql("SELECT id,stage,outcome,summary,reason_code,http_status,created_at FROM audit_event WHERE request_id=:request ORDER BY id").param("request",event.get("request_id")).query().listOfRows();
        var params=Map.of("type",event.get("object_type"),"resource",event.get("resource_id"),"snapshot",Long.MAX_VALUE);
        String related=" FROM audit_event e WHERE e.object_type=:type AND e.resource_id=:resource AND "+VISIBLE;
        long count=db.sql("SELECT count(*)"+related).params(params).query(Long.class).single();
        var history=db.sql("SELECT "+COLUMNS+related+" ORDER BY e.id DESC LIMIT 50").params(params).query().listOfRows();
        return Map.of("event",event,"chain",chain,"related",history,"relatedTotal",count);
    }
    @GetMapping("/options") public Map<String,Object> options() {
        return Map.of("departments",db.sql("""
            WITH RECURSIVE departments AS (
                (SELECT org_id,org_name FROM audit_event WHERE org_id IS NOT NULL
                 ORDER BY (org_name IS NULL),coalesce(org_name,''),org_id LIMIT 1)
                UNION ALL
                SELECT next.* FROM departments d CROSS JOIN LATERAL (
                    SELECT org_id,org_name FROM audit_event WHERE org_id IS NOT NULL
                    AND ((org_name IS NULL),coalesce(org_name,''),org_id) >
                        ((d.org_name IS NULL),coalesce(d.org_name,''),d.org_id)
                    ORDER BY (org_name IS NULL),coalesce(org_name,''),org_id LIMIT 1
                ) next
            ) SELECT org_id AS id,org_name AS name FROM departments LIMIT 500
            """).query().listOfRows());
    }
    private static void allow(String value,Set<String> allowed) {if(!value.isEmpty()&&!allowed.contains(value))bad();}
    private static Instant instant(String value,Instant fallback) {
        try {return value==null||value.isBlank()?fallback:Instant.parse(value);}catch(DateTimeException e){bad();return fallback;}
    }
    private static void bad() {throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"筛选条件不正确；单次时间跨度最多 90 天");}
}
