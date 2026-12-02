package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.audit.*;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

@Service
public class ModelService {
    public final FormTrace trace; final JdbcClient db;final ObjectMapper json;final AccessPolicy policy;final AuditService audit;
    public ModelService(FormTrace trace,JdbcClient db,ObjectMapper json,AccessPolicy policy,AuditService audit){this.trace=trace;this.db=db;this.json=json;this.policy=policy;this.audit=audit;}
    public void lockModel(String model){
        var groups=db.sql("SELECT DISTINCT r.schema->'serialization'->>'group' AS g FROM model_release r WHERE r.model_id=:m AND jsonb_exists(r.schema,'serialization') ORDER BY g").param("m",model).query(String.class).list();
        groups.forEach(g->policy.lockCommand("record-domain:"+g));
        db.sql("""
            SELECT pg_advisory_xact_lock(hashtextextended('predecessor:'||m.id,314157))
            FROM business_model m JOIN model_release v ON v.model_id=m.id AND v.version=m.published_version
            WHERE m.id=:m AND v.schema->'constraints' @> '[{"type":"PREDECESSOR"}]'::jsonb
            """).param("m",model).query().listOfRows();
    }
    public void lockRecord(UUID record){db.sql("SELECT model_id FROM model_record WHERE id=:r").param("r",record).query(String.class).optional().ifPresent(this::lockModel);}
    public String permission(String id,String action){return "model:"+id+":"+action;}
    public void require(String username,String... permissions){var granted=policy.permissions(username);for(var p:permissions)if(!granted.contains(p))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"当前账号没有此模型操作权限");}
    public Map<String,Object> model(String id,boolean lock){return one("SELECT *,schema::text AS schema_json FROM business_model WHERE deleted_at IS NULL AND id=:id"+(lock?" FOR UPDATE":""),id);}
    public Map<String,Object> one(String sql,String id){return db.sql(sql).param("id",id).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);}
    @SuppressWarnings("unchecked") public Map<String,Object> parse(Object value){return json.readValue((String)value,Map.class);}
    public Map<String,Object> release(String id,int version){var r=db.sql("SELECT *,schema::text AS schema_json FROM model_release WHERE model_id=:id AND version=:v").param("id",id).param("v",version).query().listOfRows();if(r.isEmpty())throw missing();return r.getFirst();}
    public Map<String,Object> configuration(Map<String,Object> row){var out=new LinkedHashMap<>(row);out.remove("schema_json");out.put("schema",parse(row.get("schema_json")));return out;}
    public void modelAudit(String action,String id,String name,int before,int after,Map<String,Object> details){audit.record(op("config","建模引擎","model:"+action,switch(action){case "create"->"创建业务模型";case "publish"->"发布表单版本";default->"保存模型草稿";},"model",id),name,List.of(change("version","配置版本",before,after)),details);}
    public static ResponseStatusException missing(){return new ResponseStatusException(HttpStatus.NOT_FOUND,"记录不存在或无权查看");}
    public static ResponseStatusException stale(){return new ResponseStatusException(HttpStatus.CONFLICT,"版本已变化，请重新加载后再操作");}
    public static int integer(Map<String,Object> row,String key){return ((Number)row.get(key)).intValue();}
}
