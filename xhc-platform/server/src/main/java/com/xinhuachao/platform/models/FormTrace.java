package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.context.SecurityContextHolder;
import tools.jackson.databind.ObjectMapper;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Transaction-local, nestable evidence context. Never retained on pooled connections. */
@Service public class FormTrace {
 private final ThreadLocal<Boolean> muted=new ThreadLocal<>();
 private final ThreadLocal<Map<String,Object>> local=new ThreadLocal<>();
 private final JdbcClient db;private final ObjectMapper json;
 public FormTrace(JdbcClient db,ObjectMapper json){this.db=db;this.json=json;}
 public final class Scope implements AutoCloseable {private final Map<String,Object> previous;private Scope(Map<String,Object> previous){this.previous=previous;}public void close(){if(previous==null)local.remove();else local.set(previous);set(json.writeValueAsString(previous==null?Map.of():previous));}}
 private void set(String value){db.sql("SELECT set_config('xhc.form_context',:v,true)").param("v",value).query(String.class).single();}
 public Map<String,Object> context(){return local.get()==null?Map.of():local.get();}
 public Scope open(Map<String,Object> context){var prior=local.get();local.set(context);set(json.writeValueAsString(context));return new Scope(prior);}
 public Scope open(UUID record,UUID run,String actor,String node,String name,String task,String phase,Map<String,Object> schema,Map<String,Object> modes){
  var ctx=new LinkedHashMap<String,Object>();ctx.put("recordId",record.toString());if(run!=null)ctx.put("runId",run.toString());ctx.put("actor",actor);var auth=SecurityContextHolder.getContext().getAuthentication();ctx.put("initiatedBy",auth==null?actor:auth.getName());ctx.put("nodeId",node);ctx.put("nodeName",name);if(task!=null)ctx.put("taskId",task);ctx.put("phase",phase);ctx.put("schema",schema);ctx.put("modes",modes);return open(ctx);
 }
 public Scope creation(UUID record,String actor,Map<String,Object> schema,String action,boolean hook){
  var ctx=new LinkedHashMap<String,Object>();ctx.put("recordId",record.toString());ctx.put("actor",actor);ctx.put("initiatedBy",actor);ctx.put("nodeId","record");ctx.put("nodeName","受控动作建账");ctx.put("phase","CREATE_RECORD");ctx.put("schema",schema);ctx.put("modes",Map.of());ctx.put("creationAction",action);ctx.put("creationHook",hook);return open(ctx);
 }
 public <T> T withoutSteps(java.util.function.Supplier<T> action){var previous=muted.get();muted.set(true);try{return action.get();}finally{if(previous==null)muted.remove();else muted.set(previous);}}
 public void step(String kind,Map<String,Object> before,Map<String,Object> after,Map<String,Object> metadata){if(Boolean.TRUE.equals(muted.get()))return;var ctx=context();if(ctx.get("recordId") instanceof String id)event(UUID.fromString(id),kind,before,after,metadata,Objects.toString(ctx.get("trust"),"COMMITTED"));}
 public long event(UUID record,String kind,Map<String,Object> before,Map<String,Object> after,Map<String,Object> metadata,String trust){return db.sql("SELECT xhc_form_event(:r,:k,CAST(:b AS jsonb),CAST(:a AS jsonb),CAST(:m AS jsonb),:t)").param("r",record).param("k",kind).param("b",json.writeValueAsString(before)).param("a",json.writeValueAsString(after)).param("m",json.writeValueAsString(metadata)).param("t",trust).query(Long.class).single();}
 public void snapshot(UUID record,String kind,Map<String,Object> metadata){var data=json.readValue(db.sql("SELECT data::text FROM model_record WHERE id=:r").param("r",record).query(String.class).single(),Map.class);step(kind,data,data,metadata);}
 public static Map<String,Object> modes(Map<String,Object> schema){var out=new LinkedHashMap<String,Object>();for(var f:fields(schema))if(Boolean.TRUE.equals(f.get("hidden")))out.put((String)f.get("key"),"HIDDEN");return out;}
}
