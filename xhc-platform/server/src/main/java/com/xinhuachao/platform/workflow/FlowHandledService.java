package com.xinhuachao.platform.workflow;
import java.util.*;
import org.springframework.stereotype.Service;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelService.*;
@Service public class FlowHandledService {
 private final FlowService s;public FlowHandledService(FlowService s){this.s=s;}
 public Map<String,Object> detail(long decision,String user){
  s.models.require(user,"workflow:handled");
  var rows=s.db.sql("SELECT d.*,d.actor_snapshot::text AS snapshot,m.model_id,r.id AS flow_id,r.record_id,r.workflow_id,r.workflow_version,r.workflow_revision,r.status,r.applicant,r.created_at AS started_at,v.name,v.definition::text AS definition_json FROM workflow_decision d JOIN workflow_run r ON r.id=d.run_id JOIN model_record m ON m.id=r.record_id JOIN workflow_snapshot v ON v.workflow_id=r.workflow_id AND v.version=r.workflow_version AND v.revision=r.workflow_revision WHERE r.deleted_at IS NULL AND d.id=:id AND d.actor=:u AND d.decision IN ('APPROVE','RETURN','REJECT')").param("id",decision).param("u",user).query().listOfRows();if(rows.isEmpty())throw missing();var row=rows.getFirst();
  var result=row.get("snapshot")==null?new LinkedHashMap<String,Object>():new LinkedHashMap<>(s.models.parse(row.get("snapshot")));
  if(result.isEmpty()){for(String k:List.of("name","workflow_id","workflow_version","workflow_revision","status","applicant","record_id"))result.put(k,row.get(k));result.put("id",row.get("flow_id"));result.put("created_at",row.get("started_at"));result.put("nodeName",row.get("node_name"));result.put("schema",Map.of("fields",List.of()));result.put("data",Map.of());result.put("actions",List.of());result.put("history",List.of(Map.of("id",decision,"node_id",row.get("node_id"),"node_name",row.get("node_name"),"actor",user,"decision",row.get("decision"),"comment",row.get("comment"),"created_at",row.get("created_at"))));result.put("legacySnapshot",true);}
  else {var schema=ModelSchema.cast(result.get("schema"));var data=ModelSchema.cast(result.get("data"));var rules=s.modelAccess.fields((String)row.get("model_id"),user);schema.put("fields",ModelSchema.fields(schema).stream().filter(f->!"HIDDEN".equals(rules.get(f.get("key")))).peek(f->f.put("readOnly",true)).toList());data.keySet().removeIf(k->"HIDDEN".equals(rules.get(k)));if(schema.get("presentation") instanceof Map<?,?> p)schema.put("presentation",FormPresentation.clientConfig(ModelSchema.cast(p),schema));result.put("schema",schema);result.put("data",data);}
  var definition=s.models.parse(row.get("definition_json"));var currentNode=FlowDefinition.nodes(definition).stream().filter(n->n.get("id").equals(row.get("node_id"))).findFirst().orElse(null);
  if(result.get("history") instanceof List<?> history)result.put("history",s.opinionHistory((UUID)row.get("flow_id"),definition,user,FlowOpinions.visible(history.stream().map(FlowDefinition::map).toList(),currentNode,user)));
  var readonlySchema=ModelSchema.cast(result.get("schema"));if(readonlySchema.get("presentation") instanceof Map<?,?> presentation){var safe=new LinkedHashMap<String,Object>(ModelSchema.cast(presentation));safe.put("events",List.of());safe.put("dataLinks",List.of());readonlySchema.put("presentation",safe);}
  var live=s.run((UUID)row.get("flow_id"),false);result.putAll(FlowReclaimPolicy.state(s,live,user));result.put("version",live.get("version"));result.put("recordVersion",s.record((UUID)live.get("record_id"),false).get("version"));result.put("handled",true);result.put("canApprove",false);result.put("canResubmit",false);result.put("activeTasks",List.of());result.put("decisionId",decision);result.put("handledDecision",row.get("decision"));result.put("handledAt",row.get("created_at"));return result;
 }
}
