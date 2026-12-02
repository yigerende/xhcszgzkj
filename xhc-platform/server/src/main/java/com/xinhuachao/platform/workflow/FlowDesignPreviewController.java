package com.xinhuachao.platform.workflow;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
import static com.xinhuachao.platform.models.ModelService.*;

/** Configuration preview shares the employee document and exact release schema. */
@RestController @RequestMapping("/api/admin/flow-designs")
@PreAuthorize("hasAuthority('flows:read')")
public class FlowDesignPreviewController {
 private final FlowService s;private final FlowRouteService routes;
 public FlowDesignPreviewController(FlowService s,FlowRouteService routes){this.s=s;this.routes=routes;}
 @GetMapping("/{id}/document-preview") @Transactional(readOnly=true)
 public Map<String,Object> preview(@PathVariable String id,@RequestParam(defaultValue="draft") String source,Authentication auth){
  s.policy.lockUse();s.models.require(auth.getName(),"flows:read");
  var row=load(s,id,source);var d=s.models.parse(row.get("definition_json"));
  var model=s.models.release((String)d.get("modelId"),((Number)d.get("modelVersion")).intValue());
  var n=d.get("application") instanceof Map<?,?>?map(d.get("application")):Map.<String,Object>of();
  var schema=n.isEmpty()?s.schema(d):s.nodeSchema(d,n);
  schema=s.modelAccess.schema((String)d.get("modelId"),auth.getName(),schema);
  var modes=new HashMap<String,String>();if(n.get("fields") instanceof Map<?,?>)map(n.get("fields")).forEach((k,v)->modes.put(k,(String)v));
  for(var f:ModelSchema.fields(schema))if(Boolean.TRUE.equals(f.get("readOnly")))modes.merge(f.get("key").toString(),"READ",FormPresentation::restrict);
  schema=FormPresentation.render(schema,schema.get("presentation") instanceof Map<?,?> c?map(c):Map.of(),Map.of(),modes);
  if(schema.get("presentation") instanceof Map<?,?> c){var config=new LinkedHashMap<>(map(c));config.remove("events");config.remove("dataLinks");schema.put("presentation",config);}
  schema.put("workflowOpinion",FlowOpinions.settings(n));
  var keys=new HashSet<>(ModelSchema.fields(schema).stream().map(f->(String)f.get("key")).toList());
  var result=new LinkedHashMap<String,Object>();result.put("id",id);result.put("name",row.get("name"));result.put("source",source);result.put("version",row.get("version"));result.put("modelName",model.get("name"));result.put("modelId",d.get("modelId"));result.put("modelVersion",d.get("modelVersion"));result.put("schema",schema);result.put("previewOnly",true);
  result.put("graph",routes.graph(d,new FlowParticipants.Context(auth.getName(),null,Map.of(),s.schema(d)),null,keys));return result;
 }
 static Map<String,Object> load(FlowService s,String id,String source){
  var draft=s.design(id,false);if(source.equals("draft"))return draft;
  if(!source.equals("active")&&!source.matches("version:[1-9][0-9]{0,7}"))throw ModelSchema.bad("预览来源无效");
  int version=source.equals("active")?integer(draft,"published_version"):Integer.parseInt(source.substring(8));
  var rows=s.db.sql("SELECT *,definition::text AS definition_json FROM workflow_current_release WHERE workflow_id=:id AND version=:v").param("id",id).param("v",version).query().listOfRows();
  if(rows.isEmpty())throw missing();return rows.getFirst();
 }
}
