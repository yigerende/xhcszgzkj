package com.xinhuachao.platform.collaboration;

import java.util.*;
import java.time.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelService.missing;

@RestController
public class PortalAnalyticsController {
 final PortalController portals;final PortalAnalytics analytics;final PortalExecutivePreset preset;
 public PortalAnalyticsController(PortalController portals,PortalAnalytics analytics,PortalExecutivePreset preset){this.portals=portals;this.analytics=analytics;this.preset=preset;}
 private Map<String,Object> configuredVariant(Map<String,Object> widget,String variant){
  if(variant.isEmpty())return widget;
  if(!Set.of("amount","ratio").contains(variant)||!(widget.get("appearance") instanceof Map<?,?> appearance)||!(appearance.get("desktopTrends") instanceof Map<?,?> modes)||!(modes.get(variant) instanceof Map<?,?> analysis))throw missing();
  var resolved=new LinkedHashMap<>(widget);resolved.put("analysis",analysis);return resolved;
 }
 @GetMapping("/api/portal/{id}/analytics/{widget}") @PreAuthorize("hasAuthority('portals:read')")
 public Map<String,Object> data(@PathVariable UUID id,@PathVariable String widget,@RequestParam(defaultValue="false") boolean previousMonth,@RequestParam(defaultValue="") String comparisonPeriod,@RequestParam(defaultValue="") String variant,@RequestParam LocalDate from,@RequestParam LocalDate to,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String organization,@RequestParam(defaultValue="") String person,@RequestParam(defaultValue="") String position,Authentication auth){
  var assigned=portals.widgetLayout(id,widget,auth);var config=map(assigned.get("configuration"));var w=list(config.get("widgets"),64).stream().map(CollaborationSupport::map).filter(v->widget.equals(v.get("id"))).findFirst().orElseThrow(()->missing());
  var subject=analytics.subjects.select(organization,person,position,auth.getName());
  if(subject.selected()&&list(config.get("pages"),8).stream().map(CollaborationSupport::map).noneMatch(p->Objects.equals(p.get("id"),w.get("pageId"))&&Boolean.TRUE.equals(p.get("scopeEnabled"))))throw com.xinhuachao.platform.models.ModelSchema.bad("本页未开启组织分析");
  return analytics.widget(configuredVariant(w,variant),from,to,page,pageSize,auth.getName(),subject,previousMonth,comparisonPeriod);
 }
 @GetMapping("/api/portal/{id}/analytics/{widget}/records") @PreAuthorize("hasAuthority('portals:read')")
 public Map<String,Object> records(@PathVariable UUID id,@PathVariable String widget,@RequestParam String metric,@RequestParam(defaultValue="") String variant,@RequestParam LocalDate from,@RequestParam LocalDate to,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="") String organization,@RequestParam(defaultValue="") String person,@RequestParam(defaultValue="") String position,Authentication auth){
  com.xinhuachao.platform.common.Pages.validate(page,pageSize);if(from.isAfter(to)||java.time.temporal.ChronoUnit.DAYS.between(from,to)>366||from.getYear()<2000||to.getYear()>2100)throw com.xinhuachao.platform.models.ModelSchema.bad("请选择不超过 367 天的有效期间");
  var assigned=portals.widgetLayout(id,widget,auth);var config=map(assigned.get("configuration"));var w=list(config.get("widgets"),64).stream().map(CollaborationSupport::map).filter(v->widget.equals(v.get("id"))).findFirst().orElseThrow(()->missing());
  var subject=analytics.subjects.select(organization,person,position,auth.getName());if(subject.selected()&&list(config.get("pages"),8).stream().map(CollaborationSupport::map).noneMatch(p->Objects.equals(p.get("id"),w.get("pageId"))&&Boolean.TRUE.equals(p.get("scopeEnabled"))))throw com.xinhuachao.platform.models.ModelSchema.bad("本页未开启组织分析");
  if(!(w.get("analysis") instanceof Map<?,?>))throw missing();var analysis=map(configuredVariant(w,variant).get("analysis"));var m=list(analysis.get("metrics"),8).stream().map(CollaborationSupport::map).filter(v->metric.equals(v.get("id"))).findFirst().orElseThrow(()->missing());
  if(!Set.of("model","crm").contains(m.get("sourceType")))throw com.xinhuachao.platform.models.ModelSchema.bad("计算指标请查看其组成指标的来源明细");
  if(subject.selected()&&analytics.subjects.field(m,subject).isBlank())throw com.xinhuachao.platform.models.ModelSchema.bad("此指标未配置当前对象的业务归属");
  return analytics.metric(m,"kpi","",from,to,page,pageSize,auth.getName(),subject,List.of(),true);
 }
 @GetMapping("/api/admin/portals/analytics/fields") @PreAuthorize("hasAuthority('portals:manage')")
 public Map<String,Object> fields(@RequestParam String sourceType,@RequestParam String sourceId,@RequestParam(defaultValue="0") int schemaVersion,Authentication auth){return analytics.metadata(sourceType,sourceId,schemaVersion,auth.getName());}
 @GetMapping("/api/admin/portals/executive-preset") @PreAuthorize("hasAuthority('portals:manage')")
 public Map<String,Object> template(Authentication auth){return preset.configuration(auth.getName());}
}
