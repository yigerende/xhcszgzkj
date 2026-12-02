package com.xinhuachao.platform.workflow;
import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.workflow.FlowDefinition.*;
/** Read-only diagnosis; no hook execution and no new recipient grants. */
@Service public class FlowReadiness {
 private final FlowService s;
 public FlowReadiness(FlowService s){this.s=s;}
 public Map<String,Object> inspect(Map<String,Object> d,String applicant,boolean admin){
  var result=new ArrayList<Map<String,Object>>();String immediate="";
  if(d.containsKey("connections")){var exits=FlowConnections.edges(d).stream().filter(e->"napplication".equals(e.get("from"))).toList();if(exits.size()==1&&exits.getFirst().get("condition")==null)immediate=Objects.toString(exits.getFirst().get("to"));}
  else {var steps=FlowGraph.steps(d.getOrDefault("routing",nodes(d).stream().map(n->Map.of("node",n.get("id"))).toList()));if(!steps.isEmpty()&&steps.getFirst().get("node") instanceof String id)immediate=id;}
  boolean blocked=false;
  for(var node:nodes(d)){
   var sources=FlowOperatorGroups.sources(node,true);var groups=FlowOperatorGroups.configured(node)?FlowOperatorGroups.groups(node):List.<Map<String,Object>>of();
   boolean conditional=node.get("condition")!=null||sources.stream().anyMatch(a->a.get("condition")!=null)||groups.stream().anyMatch(g->g.get("condition")!=null);
   boolean historic=sources.stream().anyMatch(a->Objects.toString(a.get("type")).startsWith("PREVIOUS_HANDLER"));
   boolean dynamic=conditional||sources.stream().anyMatch(a->!FlowParticipants.STATIC.contains(a.get("type"))&&!"EVERYONE".equals(a.get("type"))&&!"UNASSIGNED".equals(a.get("type")));
   String status=historic?"WAIT_PREVIOUS":dynamic?"WAIT_CONTEXT":"READY",message=historic?"等待前序节点实际办理结果":dynamic?"需要填写表单、发起人组织信息或条件后确定":"静态操作组已就绪";
   int count=0;var details=new ArrayList<Map<String,Object>>();
   if(admin)for(var source:sources){var item=new LinkedHashMap<String,Object>();item.put("type",source.get("type"));if(source.get("id")!=null)item.put("source",source.get("id"));if(source.get("field")!=null)item.put("field",source.get("field"));if(FlowParticipants.STATIC.contains(source.get("type")))item.put("available",s.people.resolve(source).size());details.add(item);}
   if(!dynamic){try{count=s.people.resolveNode(node,new FlowParticipants.Context(applicant,null,Map.of(),s.schema(d))).users().size();if(count==0){status="MISSING_PEOPLE";message="操作组没有可办理人员，请检查岗位成员、账号启用及审批权限";}}catch(org.springframework.web.server.ResponseStatusException ex){status="CONFIG_ERROR";message="操作组解析失败，请管理员检查配置";}}
   boolean required=node.get("id").equals(immediate)&&node.get("condition")==null&&Set.of("MISSING_PEOPLE","CONFIG_ERROR").contains(status);blocked|=required;
   var item=new LinkedHashMap<String,Object>();item.put("id",node.get("id"));item.put("name",node.get("name"));item.put("status",status);item.put("message",message);item.put("requiredBeforeStart",required);if(admin){item.put("available",count);item.put("sources",details);}result.add(item);
  }
  return Map.of("nodes",result,"blocked",blocked,"readOnly",true,"notice","检查不执行节点前后接口；动态操作组以实际到达节点时的解析结果为准");
 }
}
