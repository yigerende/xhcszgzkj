package com.xinhuachao.platform.workflow;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.common.Pages;
import com.xinhuachao.platform.models.ModelSchema;
import com.xinhuachao.platform.models.FormPresentation;
import static com.xinhuachao.platform.workflow.FlowDefinition.map;
import static com.xinhuachao.platform.models.ModelService.missing;

/** Employee application directory: filter live grants before counts and pagination. */
@RestController
@RequestMapping("/api/flows")
@PreAuthorize("hasAuthority('workflow:start')")
@Transactional(readOnly=true)
public class FlowStartCatalogController {
 private final FlowService s;private final FlowRouteService routes;
 public FlowStartCatalogController(FlowService s,FlowRouteService routes){this.s=s;this.routes=routes;}
 private static final String CTE="""
  WITH RECURSIVE releases AS (
   SELECT r.workflow_id,r.name,r.version,r.revision,r.definition,false AS preview_only
    FROM workflow_current_release r JOIN workflow_design d ON d.id=r.workflow_id AND d.published_version=r.version
   UNION ALL
   SELECT d.id,d.name,0,0,d.definition,true FROM workflow_design d
    WHERE d.published_version=0 AND :includeDrafts AND jsonb_exists(CAST(:grants AS jsonb),'flows:read')
  ), eligible AS (
   SELECT r.workflow_id AS id,r.name,r.version,r.revision,
    r.preview_only,
    r.definition->>'modelId' AS model_id,(r.definition->>'modelVersion')::int AS model_version,
    c.id AS category_id,c.name AS category_name,c.sort_order AS category_order,
    (WITH RECURSIVE path AS (
      SELECT id,parent_id,name,0 AS depth FROM engine_category WHERE id=c.id
      UNION ALL SELECT p.id,p.parent_id,p.name,t.depth+1
       FROM engine_category p JOIN path t ON p.id=t.parent_id
     ) SELECT string_agg(name,' / ' ORDER BY depth DESC) FROM path) AS category_path
   FROM workflow_design d
   JOIN releases r ON r.workflow_id=d.id
   JOIN business_model m ON m.id=r.definition->>'modelId'
    AND EXISTS (SELECT 1 FROM model_release mr WHERE mr.model_id=m.id AND mr.version=(r.definition->>'modelVersion')::int)
   JOIN engine_category c ON c.id=d.category_id AND c.kind='flows' AND c.deleted_at IS NULL
   WHERE d.deleted_at IS NULL AND m.deleted_at IS NULL AND coalesce(r.definition->>'startMode','MANUAL')<>'BUSINESS'
    AND jsonb_exists(CAST(:grants AS jsonb),'records:read')
    AND jsonb_exists(CAST(:grants AS jsonb),'records:write')
    AND jsonb_exists(CAST(:grants AS jsonb),'model:'||m.id||':read')
    AND jsonb_exists(CAST(:grants AS jsonb),'model:'||m.id||':create')
    AND jsonb_exists(CAST(:grants AS jsonb),'model:'||m.id||':edit')
    AND jsonb_exists(CAST(:grants AS jsonb),'flow:'||d.id||':start')
    AND jsonb_exists(CAST(:starters AS jsonb),d.id)
    AND (:state='ALL' OR (:state='DRAFT' AND r.preview_only) OR (:state='PUBLISHED' AND NOT r.preview_only))
    AND (:q='' OR r.name ILIKE :search OR c.name ILIKE :search)
  ), ancestry AS (
   SELECT e.id AS flow_id,c.id,c.parent_id FROM eligible e JOIN engine_category c ON c.id=e.category_id
   UNION SELECT a.flow_id,p.id,p.parent_id FROM ancestry a
    JOIN engine_category p ON p.id=a.parent_id AND p.deleted_at IS NULL AND p.kind='flows'
  ), visible AS (SELECT id,count(DISTINCT flow_id) AS flow_count FROM ancestry GROUP BY id)
  """;
 private Map<String,Object> params(Authentication auth,String q){
  if(q.length()>160)throw ModelSchema.bad("搜索内容最多 160 字");
  return new HashMap<>(Map.of("includeDrafts",false,"state","ALL","starters",s.json.writeValueAsString(s.startableDesigns(auth.getName())),"grants",s.json.writeValueAsString(s.policy.permissions(auth.getName())),
   "q",q.trim(),"search","%"+q.trim().replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"));
 }
 private void directoryParams(Map<String,Object> params,boolean includeDrafts,String state){
  if(!Set.of("ALL","PUBLISHED","DRAFT").contains(state))throw ModelSchema.bad("流程状态无效");
  params.put("includeDrafts",includeDrafts);params.put("state",state);
 }
 private UUID category(String id){try{return UUID.fromString(id);}catch(IllegalArgumentException e){throw ModelSchema.bad("分类参数无效");}}
 private Map<String,Object> page(String select,String from,String order,Map<String,Object> params,int page,int size){
  Pages.validate(page,size);
  long total=s.db.sql(CTE+" SELECT count(*) "+from).params(params).query(Long.class).single();
  var rows=s.db.sql(CTE+" SELECT "+select+" "+from+" ORDER BY "+order+" LIMIT :limit OFFSET :offset")
   .params(params).param("limit",size).param("offset",Pages.offset(page,size)).query().listOfRows();
  return Pages.result(rows,total,page,size);
 }
 @GetMapping("/start-options/page")
 public Map<String,Object> options(Authentication auth,@RequestParam(defaultValue="") String categoryId,
   @RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,
   @RequestParam(defaultValue="false") boolean includeDrafts,@RequestParam(defaultValue="ALL") String state,@RequestParam(defaultValue="false") boolean direct,@RequestParam(defaultValue="") String ids){
  var p=params(auth,q);directoryParams(p,includeDrafts,state);String from="FROM eligible e";
  if(!categoryId.isBlank()){p.put("category",category(categoryId));from+=direct?" WHERE e.category_id=:category":" WHERE EXISTS (SELECT 1 FROM ancestry a WHERE a.flow_id=e.id AND a.id=:category)";}
  if(!ids.isBlank()){var wanted=Arrays.asList(ids.split(","));if(wanted.size()>40||wanted.stream().anyMatch(x->!x.matches("[a-z][a-z0-9_]{1,39}")))throw ModelSchema.bad("流程标识无效");p.put("wanted",wanted);from+=(from.contains(" WHERE ")?" AND ":" WHERE ")+"e.id IN (:wanted)";}
  return page("e.*",from,"e.category_order,e.category_path,e.category_id,e.preview_only DESC,e.name,e.id",p,page,pageSize);
 }
 public record DirectoryFlow(String id, String name, boolean preview_only) {}
 public record DirectoryCard(UUID id, String name, String path, List<DirectoryFlow> flows) {}

 @GetMapping("/start-directory")
 public List<DirectoryCard> directory(Authentication auth, @RequestParam(defaultValue="") String q,
                                      @RequestParam(defaultValue="PUBLISHED") String state) {
  var filters=params(auth,q);
  directoryParams(filters,true,state);
  return s.db.sql(CTE+"""
    SELECT id,name,preview_only,category_id,category_name,category_path
    FROM eligible
    ORDER BY bool_or(preview_only) OVER (PARTITION BY category_id) DESC,
             category_order,category_path,category_id,preview_only DESC,name,id
    """).params(filters).query(rs -> {
   var cards=new ArrayList<DirectoryCard>();
   DirectoryCard card=null;
   while(rs.next()) {
    UUID categoryId=rs.getObject("category_id",UUID.class);
    if(card==null || !card.id().equals(categoryId)) {
     card=new DirectoryCard(categoryId,rs.getString("category_name"),rs.getString("category_path"),new ArrayList<>());
     cards.add(card);
    }
    card.flows().add(new DirectoryFlow(rs.getString("id"),rs.getString("name"),rs.getBoolean("preview_only")));
   }
   return cards;
  });
 }

 @GetMapping("/start-category-cards")
 public Map<String,Object> cards(Authentication auth,@RequestParam(defaultValue="") String q,
   @RequestParam(defaultValue="ALL") String state,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize){
  Pages.validate(page,pageSize);var p=params(auth,q);directoryParams(p,true,state);
  long total=s.db.sql(CTE+" SELECT count(DISTINCT category_id) FROM eligible").params(p).query(Long.class).single();
  var categories=s.db.sql(CTE+" SELECT category_id AS id,category_name AS name,category_path AS path,count(*) AS flow_count,count(*) FILTER (WHERE preview_only) AS preview_count FROM eligible GROUP BY category_id,category_name,category_path,category_order ORDER BY (count(*) FILTER (WHERE preview_only)>0) DESC,category_order,category_path,category_id LIMIT :limit OFFSET :offset")
   .params(p).param("limit",pageSize).param("offset",Pages.offset(page,pageSize)).query().listOfRows();
  var result=new ArrayList<Map<String,Object>>();
  if(!categories.isEmpty()){
   var flows=s.db.sql(CTE+" SELECT * FROM (SELECT e.*,row_number() OVER (PARTITION BY category_id ORDER BY preview_only DESC,name,id) AS rank FROM eligible e WHERE category_id IN (:ids)) ranked WHERE rank<=10 ORDER BY category_id,rank")
    .params(p).param("ids",categories.stream().map(c->c.get("id")).toList()).query().listOfRows();
   for(var category:categories){var card=new LinkedHashMap<>(category);card.put("flows",flows.stream().filter(f->f.get("category_id").equals(category.get("id"))).toList());result.add(card);}
  }
  return Pages.result(result,total,page,pageSize);
 }
 @GetMapping("/start-categories")
 public Map<String,Object> categories(Authentication auth,@RequestParam(defaultValue="") String parentId,
   @RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="50") int pageSize){
  var p=params(auth,q);String where="c.parent_id IS NULL";
  if(!parentId.isBlank()){p.put("parent",category(parentId));where="c.parent_id=:parent";}
  return page("c.id,c.name,c.parent_id,v.flow_count,(SELECT count(*) FROM engine_category child JOIN visible cv ON cv.id=child.id WHERE child.parent_id=c.id) AS child_count",
   "FROM engine_category c JOIN visible v ON v.id=c.id WHERE "+where,"c.sort_order,c.name,c.id",p,page,pageSize);
 }
 @GetMapping("/start-options/{id}")
 public Map<String,Object> option(Authentication auth,@PathVariable String id){
  var p=params(auth,"");p.put("id",id);
  var rows=s.db.sql(CTE+" SELECT * FROM eligible WHERE id=:id").params(p).query().listOfRows();
  if(rows.isEmpty())throw missing();return rows.getFirst();
 }
 @GetMapping("/{id}/draft-preview")
 @PreAuthorize("hasAuthority('workflow:start') and hasAuthority('flows:read')")
 public Map<String,Object> draftPreview(Authentication auth,@PathVariable String id){
  s.policy.lockUse();var p=params(auth,"");directoryParams(p,true,"DRAFT");p.put("id",id);
  var allowed=s.db.sql(CTE+" SELECT * FROM eligible WHERE id=:id").params(p).query().listOfRows();
  if(allowed.isEmpty())throw missing();var row=s.design(id,false);var d=s.models.parse(row.get("definition_json"));
  var schema=d.get("application") instanceof Map<?,?>?s.nodeSchema(d,map(d.get("application"))):s.schema(d);
  schema=s.modelAccess.schema((String)d.get("modelId"),auth.getName(),schema);
  var modes=new HashMap<String,String>();if(d.get("application") instanceof Map<?,?> n)map(n.get("fields")).forEach((k,v)->modes.put(k,(String)v));
  schema=FormPresentation.render(schema,schema.get("presentation") instanceof Map<?,?> config?map(config):Map.of(),Map.of(),modes);
  if(schema.get("presentation") instanceof Map<?,?> config){var display=new LinkedHashMap<>(map(config));display.remove("events");display.remove("dataLinks");schema.put("presentation",display);}
  var keys=new HashSet<>(ModelSchema.fields(schema).stream().map(f->(String)f.get("key")).toList());
  return Map.of("id",id,"name",row.get("name"),"version",row.get("version"),"previewOnly",true,"schema",schema,
   "graph",routes.graph(d,new FlowParticipants.Context(auth.getName(),null,Map.of(),s.schema(d)),null,keys));
 }
}
