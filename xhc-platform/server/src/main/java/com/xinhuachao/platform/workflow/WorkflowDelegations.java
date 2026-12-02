package com.xinhuachao.platform.workflow;
import java.util.*;
import java.util.function.Predicate;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;

@Service public class WorkflowDelegations {
 final JdbcClient db;final AccessPolicy policy;public WorkflowDelegations(JdbcClient db,AccessPolicy policy){this.db=db;this.policy=policy;}
 public List<String> principals(String user){return db.sql("SELECT DISTINCT principal FROM workflow_delegation WHERE delegate=:u AND enabled AND starts_at<=now() AND ends_at>now()").param("u",user).query(String.class).list().stream().filter(u->policy.permissions(u).containsAll(Set.of("workflow:delegate","workflow:tasks","workflow:approve"))).toList();}
 public Map<String,Object> match(String user,String workflow,Predicate<String> direct){for(var row:db.sql("SELECT id,principal FROM workflow_delegation WHERE delegate=:u AND enabled AND starts_at<=now() AND ends_at>now() AND (workflow_ids='[]'::jsonb OR jsonb_exists(workflow_ids,:flow)) ORDER BY starts_at,id").param("u",user).param("flow",workflow).query().listOfRows()){String principal=row.get("principal").toString();if(policy.permissions(principal).containsAll(Set.of("workflow:delegate","workflow:tasks","workflow:approve"))&&direct.test(principal))return row;}return null;}
}
