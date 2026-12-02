package com.xinhuachao.platform.collaboration;
import java.util.*;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Directory detail sections reference ordinary published ledgers, never a separate HR store. */
final class DirectoryProfileSchema {
 static Map<String,Object> validate(Object raw,PortalSchema portal){
  var c=map(raw);portal.keys(c,"sections","accountActions","overview");var result=new LinkedHashMap<String,Object>();
  result.put("overview",portal.bool(c,"overview",false));result.put("accountActions",portal.bool(c,"accountActions",false));var sections=new ArrayList<Map<String,Object>>();var ids=new HashSet<String>();
  for(Object item:list(c.getOrDefault("sections",List.of()),30)){
   var v=map(item);portal.keys(v,"id","title","model","view","personField","allowCreate","flowId","selfView","eventDateField");var out=new LinkedHashMap<String,Object>();
   out.put("id",portal.ident(v.get("id"),ids));out.put("title",portal.s.text(v.get("title"),40,false));
   String model=portal.s.text(v.get("model"),64,false),view=portal.s.text(v.getOrDefault("view","main"),40,false),person=portal.s.text(v.get("personField"),64,false);
   var schema=portal.views.currentSchema(model);
   if(ModelSchema.fields(schema).stream().noneMatch(f->person.equals(f.get("key"))&&"person".equals(f.get("type"))))throw bad("档案关联必须选择台账的人员字段");
   var views=(List<?>)ModelWorkspaceSchema.config(schema).getOrDefault("views",List.of());
   if(views.stream().map(ModelSchema::cast).noneMatch(x->view.equals(x.get("id"))&&!"PAGE".equals(x.get("type"))))throw bad("档案台账视图不存在或不是数据列表");
   if(v.get("selfView") instanceof String sv&&!sv.isBlank()){if(views.stream().map(ModelSchema::cast).noneMatch(x->sv.equals(x.get("id"))&&!"PAGE".equals(x.get("type"))))throw bad("本人档案视图不存在");out.put("selfView",sv);}
   if(v.get("eventDateField") instanceof String date&&!date.isBlank()){
    if(ModelSchema.fields(schema).stream().noneMatch(f->date.equals(f.get("key"))&&Set.of("date","datetime").contains(f.get("type"))))throw bad("档案事件日期须选择日期或日期时间字段");out.put("eventDateField",date);
   }
   out.put("model",model);out.put("view",view);out.put("personField",person);out.put("allowCreate",portal.bool(v,"allowCreate",false));
   if(v.get("flowId") instanceof String flow&&!flow.isBlank()){
    if(portal.s.db.sql("SELECT count(*) FROM workflow_design d JOIN workflow_current_release r ON r.workflow_id=d.id AND r.version=d.published_version WHERE d.id=:id AND d.deleted_at IS NULL AND r.definition->>'modelId'=:model").param("id",flow).param("model",model).query(Long.class).single()!=1)throw bad("档案办理流程必须引用当前台账模型");out.put("flowId",flow);
   }
   sections.add(out);
  }
  result.put("sections",sections);return result;
 }
}
