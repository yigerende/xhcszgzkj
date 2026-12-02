package com.xinhuachao.platform.workflow;
import java.util.*;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.simple.JdbcClient;
import com.xinhuachao.platform.identity.AccessPolicy;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.workflow.FlowDefinition.map;

@Service
public class FlowParticipants {
 private final JdbcClient db;private final AccessPolicy policy;private final ModelService models;private final ModelAccessService access;private final ModelBrowserService browsers;
 public FlowParticipants(JdbcClient db,AccessPolicy policy,ModelService models,ModelAccessService access,ModelBrowserService browsers){this.db=db;this.policy=policy;this.models=models;this.access=access;this.browsers=browsers;}
 public static final Set<String> STATIC=Set.of("USER","ROLE","POSITION","DEPARTMENT");
 public static final Set<String> TYPES=Set.of("EVERYONE","UNASSIGNED","USER","ROLE","POSITION","DEPARTMENT","APPLICANT","MANAGER","DEPARTMENT_HEAD","PARENT_DEPARTMENT_HEAD","FORM_PERSON","FORM_PERSON_MANAGER","FORM_PERSON_DEPARTMENT_HEAD","FORM_DEPARTMENT_HEAD","FORM_DEPARTMENT_POSITION","PREVIOUS_HANDLER","PREVIOUS_HANDLER_MANAGER","RELATED_OWNER","MATRIX","REGISTERED");
 public record Context(String applicant,UUID runId,Map<String,Object> data,Map<String,Object> schema,List<Map<String,Object>> testHistory){
  public Context(String applicant,UUID runId,Map<String,Object> data,Map<String,Object> schema){this(applicant,runId,data,schema,null);}
 }
 public record Resolution(List<String> users,List<Map<String,Object>> evidence,boolean fallbackUsed){}
 public static void validate(Map<String,Object> a,Map<String,Object> schema,int depth){
  if(a==null||depth>2||!Set.of("type","id","includeDescendants","field","level","position","rows","ownerField","historyMode","note","processingMode","batch","condition").containsAll(a.keySet())||!(a.get("type") instanceof String)||!TYPES.contains(a.get("type")))throw bad("审批来源不受支持");
  if(a.containsKey("processingMode")&&!Set.of("ANY","ALL","SEQUENTIAL","COPY","COPY_ACK").contains(a.get("processingMode")))throw bad("操作人处理方式无效");
  if(a.containsKey("batch"))integer(a.get("batch"),0,999);
  if(a.containsKey("condition"))FlowConnections.condition(a.get("condition"),schema,0,new int[]{0});
  String type=(String)a.get("type");if(a.containsKey("note"))FlowDefinition.text(a.get("note"),2000);if(a.containsKey("includeDescendants")&&!(a.get("includeDescendants") instanceof Boolean))throw bad("下级部门选项无效");
  if(STATIC.contains(type)||type.startsWith("PREVIOUS_HANDLER")||type.equals("REGISTERED"))FlowDefinition.text(a.get("id"),64);
  if(type.equals("REGISTERED")&&!"RECORD_OWNER".equals(a.get("id")))throw bad("审批解析器未登记");
  if(a.containsKey("historyMode")&&!Arrays.asList("CURRENT_ROUND","LATEST_ROUND").contains(a.get("historyMode")))throw bad("历史节点取人范围无效");
  if(a.containsKey("ownerField"))FlowDefinition.text(a.get("ownerField"),40);
  if(a.containsKey("level"))integer(a.get("level"),1,10);
  if(type.startsWith("FORM_")||type.equals("RELATED_OWNER")){
   var f=ModelSchema.fields(schema).stream().filter(x->Objects.equals(x.get("key"),a.get("field"))).findFirst().orElseThrow(()->bad("请选择审批来源字段"));
   String expected=type.startsWith("FORM_PERSON")?"person":type.equals("RELATED_OWNER")?"browser":"department";if(!expected.equals(f.get("type")))throw bad("审批来源字段类型不匹配");
   if(type.equals("FORM_DEPARTMENT_POSITION"))FlowDefinition.text(a.get("position"),64);
  }
  if(type.equals("MATRIX")){
   if(!(a.get("rows") instanceof List<?> rows)||rows.isEmpty()||rows.size()>30)throw bad("审批矩阵需配置 1–30 条规则");
   for(Object raw:rows){if(!(raw instanceof Map<?,?>))throw bad("审批矩阵格式无效");var row=map(raw);if(!row.keySet().equals(Set.of("conditions","source"))||!(row.get("conditions") instanceof List<?> conditions)||conditions.size()>8)throw bad("审批矩阵条件无效");
    for(Object c:conditions){if(!(c instanceof Map<?,?>))throw bad("审批矩阵条件无效");var condition=map(c);if(!condition.keySet().equals(Set.of("field","op","value"))||!Arrays.asList("EQ","NE","GE","GT","LE","LT","IN").contains(condition.get("op")))throw bad("矩阵比较方式无效");String field=String.valueOf(condition.get("field"));if(!Arrays.asList("$department","$company").contains(field)&&ModelSchema.fields(schema).stream().noneMatch(f->field.equals(f.get("key"))&&Arrays.asList("text","select","number","money","department","person","boolean").contains(f.get("type"))))throw bad("矩阵条件字段无效");if(String.valueOf(condition.get("value")).length()>500)throw bad("矩阵条件过长");}
    if(!(row.get("source") instanceof Map<?,?>)||"MATRIX".equals(map(row.get("source")).get("type")))throw bad("审批矩阵不允许嵌套");validate(map(row.get("source")),schema,depth+1);
   }
  }
 }
 public static void validatePolicy(Map<String,Object> node,Map<String,Object> schema){
  validate(map(node.get("approver")),schema,0);if(!Arrays.asList("ANY","ALL","SEQUENTIAL").contains(node.getOrDefault("approvalMode","ANY")))throw bad("多人办理模式无效");
  if(node.get("approverPolicy")==null)return;if(!(node.get("approverPolicy") instanceof Map<?,?>))throw bad("审批策略无效");var p=map(node.get("approverPolicy"));
  if(!Set.of("additionalSources","groups","self","repeat","fallback","minLevel","maxLevel","department","includeDescendants").containsAll(p.keySet()))throw bad("审批策略包含未知配置");
  if(!Arrays.asList("ALLOW","EXCLUDE","MANAGER").contains(p.getOrDefault("self","ALLOW"))||!Arrays.asList("ALLOW","EXCLUDE").contains(p.getOrDefault("repeat","ALLOW")))throw bad("自审或重复审批策略无效");
  integer(p.getOrDefault("minLevel",0),0,100);integer(p.getOrDefault("maxLevel",100),0,100);if(((Number)p.getOrDefault("minLevel",0)).intValue()>((Number)p.getOrDefault("maxLevel",100)).intValue())throw bad("安全等级范围无效");
  if(p.containsKey("department")&&!"".equals(p.get("department")))FlowDefinition.text(p.get("department"),64);
  if(p.containsKey("includeDescendants")&&!(p.get("includeDescendants") instanceof Boolean))throw bad("部门范围无效");
  if(p.containsKey("additionalSources")){if(!(p.get("additionalSources") instanceof List<?> sources)||sources.size()>10)throw bad("最多追加 10 个审批来源");for(Object source:sources){if(!(source instanceof Map<?,?>))throw bad("审批来源无效");validate(map(source),schema,0);}}
  FlowOperatorGroups.validate(node,schema);
  if(p.get("fallback")!=null){if(!(p.get("fallback") instanceof Map<?,?>)||!STATIC.contains(map(p.get("fallback")).get("type")))throw bad("候补需指定人员、角色、岗位或部门");validate(map(p.get("fallback")),schema,0);}
 }
 private static int integer(Object value,int min,int max){if(!(value instanceof Number n)||n.doubleValue()!=n.intValue()||n.intValue()<min||n.intValue()>max)throw bad("数值范围无效");return n.intValue();}
 private String where(Map<String,Object> a){return switch((String)a.get("type")){
   case "EVERYONE"->"true";
   case "USER"->"u.username=:id";
   case "ROLE"->"EXISTS(SELECT 1 FROM user_role ur JOIN app_role r ON r.code=ur.role_code WHERE ur.username=u.username AND ur.role_code=:id AND r.enabled)";
   case "POSITION"->"EXISTS(SELECT 1 FROM user_position up JOIN app_position p ON p.id=up.position_id JOIN org_unit o ON o.id=p.org_id WHERE up.username=u.username AND p.id=:id AND p.enabled AND o.enabled)";
   case "DEPARTMENT"->Boolean.TRUE.equals(a.get("includeDescendants"))?"u.org_id IN (WITH RECURSIVE tree AS (SELECT id FROM org_unit WHERE id=:id AND enabled UNION ALL SELECT o.id FROM org_unit o JOIN tree t ON o.parent_id=t.id WHERE o.enabled) SELECT id FROM tree)":"u.org_id=:id";
   default->throw bad("此审批来源需要业务上下文");
  };
 }
 public boolean matches(Map<String,Object> a,String user){return !STATIC.contains(a.get("type"))||db.sql("SELECT count(*) FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.enabled AND o.enabled AND u.username=:u AND "+where(a)).param("u",user).param("id",a.get("id")).query(Integer.class).single()==1;}
 public List<String> resolve(Map<String,Object> a){if(!STATIC.contains(a.get("type")))return List.of();return staticUsers(a).stream().filter(this::activeApprover).toList();}
 private List<String> staticUsers(Map<String,Object> a){return db.sql("SELECT u.username FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.enabled AND o.enabled AND "+where(a)+" ORDER BY u.username LIMIT 201").param("id",a.get("id")).query(String.class).list();}
 private boolean activeReader(String user){return db.sql("SELECT count(*) FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled").param("u",user).query(Integer.class).single()==1&&policy.permissions(user).contains("workflow:read");}
 private boolean activeApprover(String user){return db.sql("SELECT count(*) FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled").param("u",user).query(Integer.class).single()==1&&policy.permissions(user).containsAll(Set.of("workflow:tasks","workflow:approve"));}
 private String scalar(String sql,String id){var rows=db.sql(sql).param("id",id).query().listOfRows();return rows.isEmpty()?null:(String)rows.getFirst().values().iterator().next();}
 private String org(String user){return scalar("SELECT org_id FROM app_user WHERE username=:id AND enabled",user);}
 private String manager(String user,int levels){for(int i=0;i<levels&&user!=null;i++)user=scalar("SELECT manager_username FROM app_user WHERE username=:id AND enabled",user);return user;}
 private String head(String department,int parents){for(int i=0;i<parents&&department!=null;i++)department=scalar("SELECT parent_id FROM org_unit WHERE id=:id AND enabled",department);return department==null?null:scalar("SELECT leader_username FROM org_unit WHERE id=:id AND enabled",department);}
 private static List<String> one(String value){return value==null?List.of():List.of(value);}
 private static String ref(Object v){return v instanceof Map<?,?> m?(String)m.get("id"):null;}
 private String company(String department){String last=department;for(int i=0;i<40&&department!=null;i++){last=department;department=scalar("SELECT parent_id FROM org_unit WHERE id=:id AND enabled",department);}return last;}
 private Object comparable(Object value){return value instanceof Map<?,?> m?m.get("id"):value;}
 private boolean condition(Map<String,Object> c,Context ctx){String field=(String)c.get("field");Object left=field.equals("$department")?org(ctx.applicant()):field.equals("$company")?company(org(ctx.applicant())):comparable(ctx.data().get(field));Object right=c.get("value");String op=(String)c.get("op");if(op.equals("IN"))return right instanceof List<?> list&&list.contains(left);if(op.equals("EQ")||op.equals("NE")){boolean same=Objects.equals(left,right)||(left instanceof Number&&right instanceof Number&&new BigDecimal(left.toString()).compareTo(new BigDecimal(right.toString()))==0);return op.equals("EQ")==same;}if(!(left instanceof Number)||!(right instanceof Number))return false;int cmp=new BigDecimal(left.toString()).compareTo(new BigDecimal(right.toString()));return switch(op){case "GE"->cmp>=0;case "GT"->cmp>0;case "LE"->cmp<=0;default->cmp<0;};}
 private List<String> source(Map<String,Object> a,Context ctx){String type=(String)a.get("type");if(STATIC.contains(type)||type.equals("EVERYONE"))return staticUsers(a);int level=((Number)a.getOrDefault("level",1)).intValue();String field=a.get("field") instanceof String fieldKey?ref(ctx.data().get(fieldKey)):null;
  return switch(type){
   case "APPLICANT","REGISTERED"->one(ctx.applicant());
   case "MANAGER"->one(manager(ctx.applicant(),level));
   case "UNASSIGNED"->List.of();
   case "DEPARTMENT_HEAD"->one(head(org(ctx.applicant()),0));
   case "PARENT_DEPARTMENT_HEAD"->one(head(org(ctx.applicant()),level));
   case "FORM_PERSON"->one(field);
   case "FORM_PERSON_MANAGER"->field==null?List.of():one(manager(field,level));
   case "FORM_PERSON_DEPARTMENT_HEAD"->field==null?List.of():one(head(org(field),0));
   case "FORM_DEPARTMENT_HEAD"->one(head(field,0));
   case "FORM_DEPARTMENT_POSITION"->field==null?List.of():staticUsers(Map.of("type","POSITION","id",a.get("position"))).stream().filter(u->field.equals(org(u))).toList();
   case "PREVIOUS_HANDLER","PREVIOUS_HANDLER_MANAGER"->{var actual=previous(a,ctx);yield type.equals("PREVIOUS_HANDLER_MANAGER")?actual.stream().map(u->manager(u,level)).filter(Objects::nonNull).toList():actual;}
   case "RELATED_OWNER"->{var result=new ArrayList<String>();Object raw=ctx.data().get(a.get("field"));
    var f=ModelSchema.fields(ctx.schema()).stream().filter(x->Objects.equals(x.get("key"),a.get("field"))).findFirst().orElseThrow();var config=ModelSchema.config(f);var bd=browsers.definition((String)config.get("browserId"),((Number)config.get("version")).intValue(),true);String model=(String)bd.get("modelId"),ownerField=(String)a.getOrDefault("ownerField","_owner");
    if(raw instanceof List<?> refs)for(Object item:refs){String id=ref(item);if(id==null)continue;try{var queried=(List<?>)browsers.query((String)config.get("browserId"),((Number)config.get("version")).intValue(),ctx.applicant(),"",1,id).get("items");if(queried.isEmpty())continue;if(bd.containsKey("sourceType")){String person=ref(ModelSchema.cast(ModelSchema.cast(queried.getFirst()).get("values")).get(ownerField.equals("_owner")?"owner":ownerField));if(person!=null)result.add(person);continue;}var record=access.record(model,UUID.fromString(id),ctx.applicant(),false,false);if(ownerField.equals("_owner"))result.add((String)record.get("owner"));else if(!"HIDDEN".equals(access.fields(model,ctx.applicant()).get(ownerField))){String person=ref(models.parse(record.get("data_json")).get(ownerField));if(person!=null)result.add(person);}}
     catch(org.springframework.web.server.ResponseStatusException unavailable){if(unavailable.getStatusCode().value()!=403&&unavailable.getStatusCode().value()!=404)throw unavailable;}}
    yield result;}
   case "MATRIX"->{var result=new ArrayList<String>();for(Object raw:(List<?>)a.get("rows")){var row=map(raw);if(((List<?>)row.get("conditions")).stream().allMatch(c->condition(map(c),ctx))){result.addAll(source(map(row.get("source")),ctx));break;}}yield result;}
   default->throw bad("审批来源未登记");
  };
 }
 private List<String> previous(Map<String,Object> source,Context ctx){
  if(ctx.testHistory()!=null){var history=ctx.testHistory();int end=history.size(),start=0;
   if("LATEST_ROUND".equals(source.get("historyMode"))){end=0;for(int i=0;i<history.size();i++)if("APPROVE".equals(history.get(i).get("decision"))&&source.get("id").equals(history.get(i).get("node")))end=i+1;}
   for(int i=0;i<end;i++)if("RESUBMIT".equals(history.get(i).get("decision")))start=i+1;
   return history.subList(start,end).stream().filter(h->"APPROVE".equals(h.get("decision"))&&source.get("id").equals(h.get("node"))).map(h->h.get("actor").toString()).distinct().sorted().toList();
  }
  if(ctx.runId()==null)return List.of();boolean latest="LATEST_ROUND".equals(source.get("historyMode"));
  String before=latest?" AND id < coalesce((SELECT max(id) FROM workflow_decision WHERE run_id=:r AND node_id=:n AND decision='APPROVE'),0)":"";
  return db.sql("SELECT DISTINCT actor FROM workflow_decision WHERE run_id=:r AND node_id=:n AND decision='APPROVE' AND id>coalesce((SELECT max(id) FROM workflow_decision WHERE run_id=:r AND decision='RESUBMIT'"+before+"),0)"+(latest?" AND id<=coalesce((SELECT max(id) FROM workflow_decision WHERE run_id=:r AND node_id=:n AND decision='APPROVE'),0)":"")+" ORDER BY actor").param("r",ctx.runId()).param("n",source.get("id")).query(String.class).list();
 }
 public void validateDependencies(Map<String,Object> definition,Map<String,Object> schema){
  var byId=new HashMap<String,Map<String,Object>>();FlowDefinition.nodes(definition).forEach(n->byId.put((String)n.get("id"),n));
  if(definition.get("application") instanceof Map<?,?> a)for(var source:FlowOperatorGroups.sources(map(a),true))validateDependency(source,schema,Set.of());
  if(definition.get("archive") instanceof Map<?,?> a)for(var source:FlowOperatorGroups.sources(map(a),true))validateDependency(source,schema,byId.keySet());
  if(definition.containsKey("connections")){for(var node:FlowDefinition.nodes(definition)){var before=FlowConnections.ancestors(definition,(String)node.get("id"));for(var source:FlowOperatorGroups.sources(node,true))validateDependency(source,schema,before);}return;}
  var routes=definition.getOrDefault("routing",FlowDefinition.nodes(definition).stream().map(n->Map.of("node",n.get("id"))).toList());validateRouteDependencies(FlowGraph.steps(routes),schema,byId,new HashSet<>());
 }
 private Set<String> validateRouteDependencies(List<Map<String,Object>> steps,Map<String,Object> schema,Map<String,Map<String,Object>> byId,Set<String> before){
  var previous=new HashSet<>(before);for(var step:steps){if(step.get("node") instanceof String id){var node=byId.get(id);for(var source:FlowOperatorGroups.sources(node,true))validateDependency(source,schema,previous);if(!"COPY".equals(node.get("kind")))previous.add(id);
   }else{var after=new HashSet<String>();for(Object raw:(List<?>)step.get("branches"))after.addAll(validateRouteDependencies(FlowGraph.steps(map(raw).get("steps")),schema,byId,previous));previous.addAll(after);}}
  return previous;
 }
 private void validateDependency(Map<String,Object> source,Map<String,Object> schema,Set<String> previous){
  String type=(String)source.get("type");if(type.startsWith("PREVIOUS_HANDLER")&&!previous.contains(source.get("id")))throw bad("历史办理人只能引用已在前序路径的办理节点，不能引用同时执行或互斥的兄弟分支");
  if(type.equals("RELATED_OWNER")){var field=ModelSchema.fields(schema).stream().filter(f->Objects.equals(f.get("key"),source.get("field"))).findFirst().orElseThrow();var c=ModelSchema.config(field);var browser=browsers.definition((String)c.get("browserId"),((Number)c.get("version")).intValue(),true);String ownerField=(String)source.getOrDefault("ownerField","_owner");if(browser.containsKey("sourceType")){String key=ownerField.equals("_owner")?"owner":ownerField;if(browsers.sourceFields((String)c.get("browserId"),((Number)c.get("version")).intValue()).stream().noneMatch(f->key.equals(f.get("key"))&&"person".equals(f.get("type"))))throw bad("此系统来源没有可用的人员字段");}else{var target=models.parse(models.release((String)browser.get("modelId"),((Number)browser.get("modelVersion")).intValue()).get("schema_json"));if(!ownerField.equals("_owner")&&ModelSchema.fields(target).stream().noneMatch(f->ownerField.equals(f.get("key"))&&"person".equals(f.get("type"))))throw bad("关联负责人必须选择来源模型的人员字段");}}
  if(type.equals("MATRIX"))for(Object row:(List<?>)source.get("rows"))validateDependency(map(map(row).get("source")),schema,previous);
 }
 // Terminal nodes define a scope, not an approval quorum. Preview defers form-dependent conditions.
 public boolean applicationAllowed(Map<String,Object> d,String user,Map<String,Object> data,Map<String,Object> cache){
  if(!(d.get("application") instanceof Map<?,?> app))return true;
  return scopeMatches(map(app),new Context(user,null,data==null?Map.of():data,data==null?Map.of():models.parse(models.release((String)d.get("modelId"),((Number)d.get("modelVersion")).intValue()).get("schema_json"))),user,data==null,cache);
 }
 public boolean scopeMatches(Map<String,Object> node,Context ctx,String user,boolean preview,Map<String,Object> cache){
  var p=node.get("approverPolicy") instanceof Map<?,?>?map(node.get("approverPolicy")):Map.<String,Object>of();
  String eligibleKey="terminal:"+user+":"+p.getOrDefault("minLevel",0)+":"+p.getOrDefault("maxLevel",100);
  boolean eligible=(Boolean)cache.computeIfAbsent(eligibleKey,k->db.sql("SELECT EXISTS(SELECT 1 FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.username=:u AND u.enabled AND o.enabled AND u.security_level BETWEEN :min AND :max)").param("u",user).param("min",p.getOrDefault("minLevel",0)).param("max",p.getOrDefault("maxLevel",100)).query(Boolean.class).single());
  if(!eligible)return false;
  String dept=(String)p.getOrDefault("department","");if(!dept.isEmpty()&&!scopeSource(Map.of("type","DEPARTMENT","id",dept,"includeDescendants",p.getOrDefault("includeDescendants",false)),ctx,user,preview,cache))return false;
  if(FlowOperatorGroups.configured(node)){
   for(var group:FlowOperatorGroups.groups(node))if(preview||FlowConnections.matches(group.get("condition"),ctx.data()))for(Object raw:(List<?>)group.get("sources")){var source=map(raw);if((preview||FlowConnections.matches(source.get("condition"),ctx.data()))&&scopeSource(source,ctx,user,preview,cache))return true;}
   return false;
  }
  return FlowOperatorGroups.sources(node,false).stream().anyMatch(a->(preview||FlowConnections.matches(a.get("condition"),ctx.data()))&&scopeSource(a,ctx,user,preview,cache));
 }
 private boolean scopeSource(Map<String,Object> a,Context ctx,String user,boolean preview,Map<String,Object> cache){
  String type=(String)a.get("type");if("EVERYONE".equals(type))return true;
  if(STATIC.contains(type))return (Boolean)cache.computeIfAbsent("source:"+user+":"+type+":"+a.get("id")+":"+a.get("includeDescendants"),k->matches(a,user));
  if("UNASSIGNED".equals(type))return false;
  if("MATRIX".equals(type)){for(Object raw:(List<?>)a.get("rows")){var row=map(raw);if(preview){if(scopeSource(map(row.get("source")),ctx,user,true,cache))return true;}else if(((List<?>)row.get("conditions")).stream().allMatch(c->condition(map(c),ctx)))return scopeSource(map(row.get("source")),ctx,user,false,cache);}return false;}
  if(preview&&(type.startsWith("FORM_")||type.startsWith("PREVIOUS_HANDLER")||type.equals("RELATED_OWNER")))return true;
  return source(a,ctx).contains(user);
 }
 public Resolution resolveScope(Map<String,Object> node,Context ctx){
  var users=db.sql("SELECT u.username FROM app_user u JOIN org_unit o ON o.id=u.org_id WHERE u.enabled AND o.enabled ORDER BY u.username").query(String.class).list();var cache=new HashMap<String,Object>();var matched=users.stream().filter(u->scopeMatches(node,ctx,u,false,cache)).limit(201).toList();
  if(matched.size()>200)throw bad("范围超过 200 人，请缩小预览范围；实际发起与归档查看不受预览人数限制");
  return new Resolution(matched,List.of(Map.of("type","TERMINAL_SCOPE","count",matched.size())),false);
 }
 public List<Map<String,Object>> operatorPlan(Map<String,Object> node,Context ctx){
  var policy=node.get("approverPolicy") instanceof Map<?,?>?map(node.get("approverPolicy")):Map.<String,Object>of();var plan=new ArrayList<Map<String,Object>>();var matched=new ArrayList<Map<String,Object>>();
  if(FlowOperatorGroups.configured(node)){for(var group:FlowOperatorGroups.groups(node))if(FlowConnections.matches(group.get("condition"),ctx.data()))for(Object raw:(List<?>)group.get("sources"))matched.add(map(raw));}else matched.addAll(FlowOperatorGroups.sources(node,false));
  var total=new HashSet<String>();for(var rule:matched){if(!FlowConnections.matches(rule.get("condition"),ctx.data()))continue;String mode=FlowOperatorPlan.mode(node,rule);var users=new LinkedHashSet<>(source(rule,ctx));filter(users,policy,ctx,mode.equals("COPY"));if(users.isEmpty()&&!mode.equals("COPY")&&policy.get("fallback") instanceof Map<?,?>){users.addAll(source(map(policy.get("fallback")),ctx));filter(users,policy,ctx,false);}if(users.isEmpty())throw bad("操作人规则没有符合当前权限和审批策略的人员，请调整来源或候补");total.addAll(users);if(total.size()>200)throw bad("单节点操作人不能超过 200 名");var item=new LinkedHashMap<String,Object>();item.put("mode",mode);item.put("batch",rule.getOrDefault("batch",0));item.put("users",new ArrayList<>(users));item.put("done",new ArrayList<String>());plan.add(item);}
  if(plan.isEmpty())throw bad("当前节点没有命中的操作人规则");return plan;
 }
 public Resolution resolveNode(Map<String,Object> node,Context ctx){
  if(FlowOperatorPlan.configured(node)){var plan=operatorPlan(node,ctx);return new Resolution(plan.stream().flatMap(x->((List<String>)x.get("users")).stream()).distinct().toList(),plan.stream().map(x->Map.<String,Object>of("type","OPERATOR_RULE","mode",x.get("mode"),"batch",x.get("batch"),"count",((List<?>)x.get("users")).size())).toList(),false);}
  var p=node.get("approverPolicy") instanceof Map<?,?>?map(node.get("approverPolicy")):Map.<String,Object>of();var evidence=new ArrayList<Map<String,Object>>();var users=new LinkedHashSet<String>();
  if(FlowOperatorGroups.configured(node)){
   for(var group:FlowOperatorGroups.groups(node)){
    boolean matched=FlowConnections.matches(group.get("condition"),ctx.data());var members=new LinkedHashSet<String>();
    if(matched)for(Object raw:(List<?>)group.get("sources"))members.addAll(source(map(raw),ctx));
    users.addAll(members);evidence.add(Map.of("type","OPERATOR_GROUP","groupId",group.get("id"),"name",group.get("name"),"matched",matched,"count",members.size()));
   }
  }else for(var a:FlowOperatorGroups.sources(node,false)){var candidates=source(a,ctx);users.addAll(candidates);evidence.add(Map.of("type",a.get("type"),"count",candidates.size()));}
  filter(users,p,ctx,"COPY".equals(node.get("kind")));boolean fallback=false;if(users.isEmpty()&&p.get("fallback") instanceof Map<?,?>){users.addAll(source(map(p.get("fallback")),ctx));filter(users,p,ctx,"COPY".equals(node.get("kind")));fallback=true;}
  if(users.size()>200)throw bad("单节点审批人不能超过 200 名，请缩小范围");return new Resolution(List.copyOf(users),evidence,fallback);
 }
 private void filter(LinkedHashSet<String> users,Map<String,Object> p,Context ctx,boolean copy){
  String self=(String)p.getOrDefault("self","ALLOW");if(!self.equals("ALLOW")&&users.remove(ctx.applicant())&&self.equals("MANAGER")){String superior=manager(ctx.applicant(),1);if(superior!=null)users.add(superior);}
  if("EXCLUDE".equals(p.get("repeat"))&&ctx.testHistory()!=null)users.removeAll(ctx.testHistory().stream().filter(h->"APPROVE".equals(h.get("decision"))).map(h->h.get("actor").toString()).toList());
  if("EXCLUDE".equals(p.get("repeat"))&&ctx.runId()!=null)users.removeAll(db.sql("SELECT DISTINCT actor FROM workflow_decision WHERE run_id=:r AND decision='APPROVE'").param("r",ctx.runId()).query(String.class).list());
  int min=((Number)p.getOrDefault("minLevel",0)).intValue(),max=((Number)p.getOrDefault("maxLevel",100)).intValue();String dept=(String)p.getOrDefault("department","");var grantCache=new HashMap<String,Boolean>();
  users.removeIf(u->!grantCache.computeIfAbsent(u,x->copy?activeReader(x):activeApprover(x))||db.sql("SELECT count(*) FROM app_user WHERE username=:u AND security_level BETWEEN :min AND :max").param("u",u).param("min",min).param("max",max).query(Integer.class).single()==0||(!dept.isEmpty()&&!matches(Map.of("type","DEPARTMENT","id",dept,"includeDescendants",p.getOrDefault("includeDescendants",false)),u)));
 }
 public Context context(Map<String,Object> run,Map<String,Object> data){var d=models.parse(run.get("definition_json"));return new Context((String)run.get("applicant"),(UUID)run.get("id"),data,models.parse(models.release((String)d.get("modelId"),((Number)d.get("modelVersion")).intValue()).get("schema_json")));}
 public boolean staticNode(Map<String,Object> node){return STATIC.contains(map(node.get("approver")).get("type"))&&!node.containsKey("approverPolicy");}
 public boolean matchesNode(Map<String,Object> node,String user){return !staticNode(node)||matches(map(node.get("approver")),user);}
}
