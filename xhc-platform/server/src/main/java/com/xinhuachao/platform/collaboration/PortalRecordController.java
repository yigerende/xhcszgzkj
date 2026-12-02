package com.xinhuachao.platform.collaboration;

import java.util.*;
import java.time.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.models.*;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelService.missing;

@RestController
@Transactional(readOnly=true)
public class PortalRecordController {
 private final com.xinhuachao.platform.crm.CrmService crm;
 private final PortalController portals;private final ModelWorkspaceService views;private final ModelAccessService access;
 public PortalRecordController(PortalController portals,ModelWorkspaceService views,ModelAccessService access,com.xinhuachao.platform.crm.CrmService crm){this.crm=crm;this.portals=portals;this.views=views;this.access=access;}
 @GetMapping("/api/admin/portals/model-views/{model}") @PreAuthorize("hasAuthority('portals:manage')")
 public Map<String,Object> options(@PathVariable String model){var schema=views.currentSchema(model);return Map.of("views",ModelWorkspaceSchema.config(schema).getOrDefault("views",List.of()),"fields",ModelSchema.fields(schema).stream().map(f->Map.of("key",f.get("key"),"label",f.get("label"),"type",f.get("type"),"options",f.getOrDefault("options",List.of()))).toList());}
 @GetMapping("/api/portal/{id}/records/{widget}") @PreAuthorize("hasAuthority('portals:read') and hasAuthority('records:read')")
 public Map<String,Object> records(@PathVariable UUID id,@PathVariable String widget,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(required=false) String month,Authentication actor){
  var config=map(portals.widgetLayout(id,widget,actor).get("configuration"));var w=list(config.get("widgets"),64).stream().map(CollaborationSupport::map).filter(x->widget.equals(x.get("id"))&&"records".equals(x.get("type"))&&x.get("recordView") instanceof String v&&!v.isBlank()).findFirst().orElseThrow(ModelService::missing);
  return recordPage(w,page,pageSize,month,actor);
 }
 @GetMapping("/api/portal/{id}/record-pages") @PreAuthorize("hasAuthority('portals:read')")
 public Map<String,Object> firstPages(@PathVariable UUID id,@RequestParam List<String> widgets,
     @RequestParam(required=false) String month,@RequestParam(defaultValue="false") boolean desktop,Authentication actor){
  if(widgets.isEmpty()||widgets.size()>16||widgets.stream().anyMatch(key->key.length()>100))
   throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"组件数量或编号无效");
  var scope=new HashSet<>(widgets);
  var config=map(portals.assigned(id,actor).get("configuration"));
  var result=new LinkedHashMap<String,Object>();
  for(Object raw:list(config.get("widgets"),64)){
   var w=map(raw);String key=(String)w.get("id");
   if(!scope.contains(key))continue;
   try {
    if("records".equals(w.get("type")) && w.get("recordView") instanceof String view && !view.isBlank()){
     result.put(key,Map.of("page",recordPage(w,1,10,month,actor)));
    }else if("crmRecords".equals(w.get("type"))){
     var appearance=map(w.getOrDefault("appearance",Map.of()));
     String status=desktop && "table".equals(appearance.get("desktopPanel"))?Objects.toString(appearance.get("desktopStatus"),""):"";
     var data=crm.list((String)w.get("sourceId"),actor.getName(),Objects.toString(w.get("query"),""),status,
         PortalRecordOptions.crmTab(w),null,1,10,false,"");
     result.put(key,Map.of("page",data));
    }
   }catch(ResponseStatusException ex){
    result.put(key,Map.of("status",ex.getStatusCode().value(),"message",Objects.toString(ex.getReason(),"读取失败")));
   }
  }
  com.xinhuachao.platform.audit.AuditContext.detail("widgets",List.copyOf(widgets));
  return result;
 }
 private Map<String,Object> recordPage(Map<String,Object> w,int page,int pageSize,String month,Authentication actor){
  String model=(String)w.get("sourceId"),view=(String)w.get("recordView");views.view(model,view,actor.getName());var schema=views.currentSchema(model);var options=PortalRecordOptions.validate(w.getOrDefault("recordDisplay",Map.of()),schema);var rights=access.fields(model,actor.getName());
  String where="true";var params=new HashMap<String,Object>();
  if(Boolean.TRUE.equals(options.get("overdueOnly"))||((Number)options.get("dueWithinDays")).intValue()>0){
   for(String key:List.of("dueField","completedField","statusField")){String field=(String)options.get(key);if(!field.isBlank()&&"HIDDEN".equals(rights.get(field)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"延期判断字段无权访问");}
   params.put("portalDue",options.get("dueField"));params.put("portalToday",LocalDate.now(ZoneId.of("Asia/Shanghai")));
   boolean upcoming=((Number)options.get("dueWithinDays")).intValue()>0;if(upcoming)params.put("portalEnd",LocalDate.now(ZoneId.of("Asia/Shanghai")).plusDays(((Number)options.get("dueWithinDays")).intValue()));
   where="CASE WHEN pg_input_is_valid(r.data->>:portalDue,'date') THEN (r.data->>:portalDue)::date"+(upcoming?" BETWEEN :portalToday AND :portalEnd":"<:portalToday")+" ELSE false END";
   if(!options.get("completedField").equals("")){params.put("portalCompleted",options.get("completedField"));where+=" AND coalesce(r.data->>:portalCompleted,'')=''";}
   if(!((List<?>)options.get("closedValues")).isEmpty()){params.put("portalState",options.get("statusField"));params.put("portalClosed",options.get("closedValues"));where+=" AND coalesce(r.data->>:portalState,'') NOT IN (:portalClosed)";}
  }
  if("SELF".equals(options.get("dataScope"))){
   String person=(String)options.get("personField");if("HIDDEN".equals(rights.get(person)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"归属字段无权访问");
   params.put("portalActor",actor.getName());params.put("portalPerson",person);
   where+=" AND "+(person.equals("@owner")?"r.owner":"r.data->:portalPerson->>'id'")+"=:portalActor";
  }
  if(options.containsKey("monthField")){
   String key=(String)options.get("monthField");
   if("HIDDEN".equals(rights.get(key)))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"无权查看考核月份");
   if(month==null)month=YearMonth.now(ZoneId.of("Asia/Shanghai")).toString();
   if(!month.matches("[0-9]{4}-(0[1-9]|1[0-2])"))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"请选择有效月份");
   where+=" AND r.data->>:monthField=:selectedMonth";
   params.put("monthField",key);params.put("selectedMonth",month);
  }
  if(options.containsKey("progressField")&&"HIDDEN".equals(rights.get(options.get("progressField"))))options.remove("progressField");
  var result=views.records(model,view,actor.getName(),Objects.toString(w.get("query"),""),"{}",page,pageSize,where,params);
  var selected=(List<?>)options.get("fields");result.put("summaryFields",selected.stream().filter(k->!"HIDDEN".equals(rights.get(k))).map(k->{var f=ModelSchema.fields(schema).stream().filter(x->k.equals(x.get("key"))).findFirst().orElseThrow();return Map.of("key",k,"label",f.get("label"),"type",f.get("type"));}).toList());
  result.put("display",options);return result;
 }
}
