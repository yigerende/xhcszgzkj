package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.stereotype.Component;
import com.xinhuachao.platform.crm.CrmCatalog;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Version-compatible portal presentation contract. Data sources remain domain APIs. */
@Component
public class PortalSchema {
 final CollaborationSupport s; final CrmCatalog crm; final PortalAnalyticsSchema analytics;final com.xinhuachao.platform.models.ModelWorkspaceService views;
 public PortalSchema(CollaborationSupport s,CrmCatalog crm,PortalAnalyticsSchema analytics,com.xinhuachao.platform.models.ModelWorkspaceService views){this.s=s;this.crm=crm;this.analytics=analytics;this.views=views;}
 public static final Map<String,String> TYPES=Map.ofEntries(Map.entry("carousel","品牌轮播"),Map.entry("timeline","发展历程"),Map.entry("directory","组织通讯录"),Map.entry("work","我的工作"),Map.entry("metrics","工作概览"),Map.entry("apps","常用应用"),Map.entry("notices","公告资讯"),Map.entry("calendar","我的日程"),Map.entry("messages","最新消息"),Map.entry("crm","销售概览"),Map.entry("assistant","业务助手"),Map.entry("records","业务台账"),Map.entry("crmRecords","CRM 业务列表"),Map.entry("text","图文内容"),Map.entry("links","快捷链接"),Map.entry("indicators","经营指标"),Map.entry("kpi","核心指标卡"),Map.entry("trend","经营趋势图"),Map.entry("ranking","分类排行"),Map.entry("composition","构成分析"),Map.entry("targets","目标达成"),Map.entry("risks","指标预警"));
 Object bool(Map<String,Object> m,String key,boolean fallback){Object v=m.getOrDefault(key,fallback);if(!(v instanceof Boolean))throw bad("显示选项无效");return v;}
 String choice(Object raw,Set<String> options){String v=s.text(raw,40,false);if(!options.contains(v))throw bad("配置选项无效");return v;}
 void keys(Map<String,Object> m,String...allowed){if(!Set.of(allowed).containsAll(m.keySet()))throw bad("门户包含未登记的配置字段");}
 String color(Object v){String c=s.text(v,7,false);if(!c.matches("#[0-9a-fA-F]{6}"))throw bad("颜色必须为六位色值");return c;}
 String ident(Object v,Set<String> ids){String id=s.text(v,50,false);if(!id.matches("[a-zA-Z0-9_-]+")||!ids.add(id))throw bad("标识重复或无效");return id;}
 List<String> menus(Object raw){var out=new ArrayList<String>();for(Object v:list(raw,50)){String id=s.text(v,100,false);if(s.db.sql("SELECT count(*) FROM access_resource WHERE id=:id AND kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL AND path IS NOT NULL").param("id",id).query(Integer.class).single()!=1)throw bad("快捷菜单已删除，请重新选择");if(!out.contains(id))out.add(id);}return out;}
 public Map<String,Object> validate(Map<String,Object> raw,String actor,Set<String> retainedImages){
  keys(raw,"name","theme","widgets","audience","priority","isDefault","columns","gap","padding","maxWidth","background","banner","pages","autoAssign","dashboard","layoutStyle","navigation","contentStyle","mobileLayout","motionStyle","entryMenuId","desktopLayout","desktopIconStyle","desktopBackdrop");
  var c=new LinkedHashMap<String,Object>();c.put("layoutStyle",choice(raw.getOrDefault("layoutStyle","classic"),Set.of("classic","workplace")));c.put("name",s.text(raw.get("name"),100,false));c.put("theme",choice(raw.get("theme"),Set.of("blue","slate","teal")));c.put("priority",s.number(raw.getOrDefault("priority",0),0,1000));c.put("isDefault",bool(raw,"isDefault",false));c.put("autoAssign",bool(raw,"autoAssign",true));c.put("audience",s.audience(raw.getOrDefault("audience",List.of())));
  if(raw.get("entryMenuId") instanceof String id && !id.isBlank()){
   var valid=s.db.sql("SELECT count(*) FROM access_resource WHERE id=:id AND deleted_at IS NULL AND (path LIKE '/workspace/%' OR (path LIKE '/portals/%' AND parent_id<>'menu:position-portals') OR path IN ('/crm/overview','/crm/analytics'))").param("id",s.text(id,100,false)).query(Integer.class).single();
   if(valid!=1)throw bad("请选择有效的工作台菜单");
   c.put("entryMenuId",id);
  }
  if(raw.containsKey("mobileLayout"))c.put("mobileLayout",choice(raw.get("mobileLayout"),Set.of("standard","workbench","company","workspace")));
  if(raw.containsKey("motionStyle"))c.put("motionStyle",choice(raw.get("motionStyle"),Set.of("dynamic","subtle","still")));
  if(raw.containsKey("desktopBackdrop"))c.put("desktopBackdrop",choice(raw.get("desktopBackdrop"),Set.of("default","blueLilac","iceBlue")));
  if(raw.containsKey("desktopIconStyle"))c.put("desktopIconStyle",choice(raw.get("desktopIconStyle"),Set.of("system","softSolid")));
  if(raw.containsKey("desktopLayout"))c.put("desktopLayout",choice(raw.get("desktopLayout"),Set.of("inherit","panorama","finance","hub","erp","marketing")));
  if(raw.containsKey("contentStyle"))c.put("contentStyle",choice(raw.get("contentStyle"),Set.of("standard","focus","overview","editorial","studio","campus","fieldReport","desk")));
  if(raw.containsKey("navigation")){var n=map(raw.get("navigation"));keys(n,"featured","showEntries","sortOrder","icon","description","placement","standalone");c.put("navigation",Map.of("standalone",bool(n,"standalone",true),"placement",choice(n.getOrDefault("placement","inline"),Set.of("inline","sidebar")),"featured",bool(n,"featured",false),"showEntries",bool(n,"showEntries",false),"sortOrder",s.number(n.getOrDefault("sortOrder",100),0,9999),"icon",choice(n.getOrDefault("icon","monitor"),new HashSet<>(com.xinhuachao.platform.identity.PortalPages.ICONS)),"description",s.text(n.getOrDefault("description",""),100,true)));}
  if(raw.containsKey("dashboard")){var d=map(raw.get("dashboard"));keys(d,"enabled","defaultPeriod");c.put("dashboard",Map.of("enabled",bool(d,"enabled",false),"defaultPeriod",choice(d.getOrDefault("defaultPeriod","year"),Set.of("week","month","quarter","year","calendarMonth"))));}
  int columns=s.number(raw.getOrDefault("columns",12),1,40);c.put("columns",columns);c.put("gap",s.number(raw.getOrDefault("gap",22),0,48));c.put("padding",s.number(raw.getOrDefault("padding",0),0,48));int width=s.number(raw.getOrDefault("maxWidth",0),0,2400);if(width!=0&&width<760)throw bad("页面最大宽度至少 760，0 表示铺满");c.put("maxWidth",width);c.put("background",color(raw.getOrDefault("background","#f3f5fa")));
  var banner=map(raw.getOrDefault("banner",Map.of()));keys(banner,"visible","title","subtitle","showGreeting","eyebrow","note","backgroundStart","backgroundEnd","textColor","decoration","density","motion","desktopDecoration");
  var bannerOut=new LinkedHashMap<String,Object>();bannerOut.put("visible",bool(banner,"visible",true));bannerOut.put("title",s.text(banner.getOrDefault("title","欢迎回到工作空间"),100,false));bannerOut.put("subtitle",s.text(banner.getOrDefault("subtitle",""),200,true));bannerOut.put("showGreeting",bool(banner,"showGreeting",true));
  for(String key:List.of("eyebrow","note"))if(banner.containsKey(key))bannerOut.put(key,s.text(banner.get(key),100,true));
  for(String key:List.of("backgroundStart","backgroundEnd","textColor"))if(banner.containsKey(key))bannerOut.put(key,color(banner.get(key)));
  if(banner.containsKey("density"))bannerOut.put("density",choice(banner.get("density"),Set.of("standard","compact","slim")));
  if(banner.containsKey("desktopDecoration"))bannerOut.put("desktopDecoration",choice(banner.get("desktopDecoration"),Set.of("landscape","semiconductor","none")));
  if(banner.containsKey("decoration"))bannerOut.put("decoration",choice(banner.get("decoration"),Set.of("circuit","none")));bannerOut.put("motion",bool(banner,"motion",false));c.put("banner",bannerOut);
  var pages=new ArrayList<Map<String,Object>>();var pageIds=new HashSet<String>();for(Object v:list(raw.getOrDefault("pages",List.of(Map.of("id","main","title","工作首页"))),8)){var p=map(v);keys(p,"id","title","scopeEnabled");pages.add(Map.of("id",ident(p.get("id"),pageIds),"title",s.text(p.get("title"),30,false),"scopeEnabled",bool(p,"scopeEnabled",false)));}if(pages.isEmpty())throw bad("至少保留一个门户页签");c.put("pages",pages);
  var widgets=new ArrayList<Map<String,Object>>();var ids=new HashSet<String>();int contentLength=0;
  for(Object item:list(raw.get("widgets"),64)){
   var w=map(item);keys(w,"id","type","title","span","mobileVisible","mobileOrder","menuIds","pageId","desktopVisible","showHeader","height","tone","audience","sourceId","mode","query","blocks","imageId","analysis","directoryFields","directoryRoots","directoryProfile","appearance","recordScope","recordView","recordDisplay","slides","milestones","timelineStyle","autoplay","interval","paginationStyle","showPlayback");var out=new LinkedHashMap<String,Object>();String id=ident(w.get("id"),ids),type=choice(w.get("type"),TYPES.keySet());out.put("id",id);out.put("type",type);out.put("title",s.text(w.get("title"),60,false));out.put("span",s.number(w.get("span"),1,columns));String page=s.text(w.getOrDefault("pageId",pages.getFirst().get("id")),50,false);if(!pageIds.contains(page))throw bad("组件所属页签已删除");out.put("pageId",page);out.put("mobileOrder",s.number(w.getOrDefault("mobileOrder",widgets.size()),0,999));out.put("mobileVisible",bool(w,"mobileVisible",true));out.put("desktopVisible",bool(w,"desktopVisible",true));out.put("showHeader",bool(w,"showHeader",true));int height=s.number(w.getOrDefault("height",0),0,1200);if(height!=0&&height<160)throw bad("组件高度至少 160，0 表示自适应");out.put("height",height);out.put("tone",choice(w.getOrDefault("tone","card"),Set.of("card","soft","plain")));out.put("audience",s.audience(w.getOrDefault("audience",List.of())));out.put("menuIds",menus(w.getOrDefault("menuIds",List.of())));out.put("query",s.text(w.getOrDefault("query",""),100,true));
   if(!type.equals("carousel")&&(w.containsKey("paginationStyle")||w.containsKey("showPlayback")))throw bad("翻页样式和播放按钮仅适用轮播组件");
   if(type.equals("carousel")){
    if(w.containsKey("paginationStyle"))out.put("paginationStyle",choice(w.get("paginationStyle"),Set.of("bars","lightning","triangles")));
    if(w.containsKey("showPlayback"))out.put("showPlayback",bool(w,"showPlayback",true));
    var slides=new ArrayList<Map<String,Object>>();for(Object rawSlide:list(w.getOrDefault("slides",List.of()),8)){
     var slide=map(rawSlide);keys(slide,"title","subtitle","eyebrow","imageId","menuId","style","noticeId","actionLabel");var clean=new LinkedHashMap<String,Object>();
     clean.put("title",s.text(slide.getOrDefault("title",""),100,true));clean.put("subtitle",s.text(slide.getOrDefault("subtitle",""),240,true));clean.put("eyebrow",s.text(slide.getOrDefault("eyebrow",""),60,true));
     if(slide.containsKey("actionLabel"))clean.put("actionLabel",s.text(slide.get("actionLabel"),24,true));
     clean.put("style",choice(slide.getOrDefault("style","blue"),Set.of("blue","indigo","teal","energy","powerDesign","productCover","photoCover")));String img=s.text(slide.getOrDefault("imageId",""),40,true);validateImage(img,actor,retainedImages);clean.put("imageId",img);
     String menu=s.text(slide.getOrDefault("menuId",""),100,true);if(!menu.isBlank())menus(List.of(menu));clean.put("menuId",menu);
     String notice=s.text(slide.getOrDefault("noticeId",""),40,true);
     if(!notice.isBlank()){
      if(!menu.isBlank()||s.db.sql("SELECT count(*) FROM collaboration_notice WHERE id::text=:id").param("id",notice).query(Long.class).single()!=1)throw bad("请选择有效的文章或菜单");
      clean.put("noticeId",notice);
     }
     slides.add(clean);
    }out.put("slides",slides);out.put("autoplay",bool(w,"autoplay",true));out.put("interval",s.number(w.getOrDefault("interval",7),5,30));
   }
   if(type.equals("notices")&&w.containsKey("slides")){
    var covers=new ArrayList<Map<String,Object>>();
    for(Object itemCover:list(w.get("slides"),8)){
     var cover=map(itemCover);keys(cover,"imageId");
     String file=s.text(cover.get("imageId"),40,false);validateImage(file,actor,retainedImages);
     covers.add(Map.of("imageId",file));
    }
    out.put("slides",covers);
   }
   if(w.containsKey("timelineStyle")&&!type.equals("timeline"))throw bad("历程样式仅适用发展历程组件");
   if(type.equals("timeline")){
    if(w.containsKey("timelineStyle"))out.put("timelineStyle",choice(w.get("timelineStyle"),Set.of("track","story","milestones")));
    var milestones=new ArrayList<Map<String,Object>>();for(Object rawMilestone:list(w.getOrDefault("milestones",List.of()),30)){var m=map(rawMilestone);keys(m,"date","title","description","featured");var entry=new LinkedHashMap<String,Object>(Map.of("date",s.text(m.get("date"),30,false),"title",s.text(m.get("title"),100,false),"description",s.text(m.getOrDefault("description",""),400,true)));if(m.containsKey("featured"))entry.put("featured",bool(m,"featured",false));milestones.add(entry);}out.put("milestones",milestones);
   }
   if(w.containsKey("appearance")){
    var a=map(w.get("appearance"));keys(a,"appsLayout","appsColumns","shortcutOrder","menuIcons","menuTitles","menuCaptions","mobileMenuLabels","calendarStyle","emphasis","caption","icon","accent","mobileMenuLimit","mobilePreviewLimit","density","emptyState","overviewRegion","headlineCount","noticeLayout","recordLayout","scanMenuIds","deskGroup","mobileServiceGroup","desktopRegion","desktopMetrics","desktopOrder","desktopChart","desktopTitle","desktopDetail","desktopPanel","desktopTrends","desktopMirror","desktopColumns","desktopStatus","useDesktopSpan");var result=new LinkedHashMap<String,Object>();
    if(a.containsKey("scanMenuIds")){
     var selectedScan=menus(a.get("scanMenuIds"));
     if(!"apps".equals(type)||!((List<?>)out.get("menuIds")).containsAll(selectedScan))throw bad("扫码入口必须属于已选择的应用菜单");
     for(String scanId:selectedScan)if(s.db.sql("SELECT count(*) FROM access_resource WHERE id=:id AND (path LIKE '/ledger/%' OR path LIKE '/model-view/%')").param("id",scanId).query(Integer.class).single()!=1)throw bad("扫码入口需要选择建模台账");
     result.put("scanMenuIds",selectedScan);
    }
    if(a.containsKey("deskGroup")){
     if(!Set.of("records","crmRecords").contains(type))throw bad("合并清单仅适用业务列表");
     result.put("deskGroup",s.text(a.get("deskGroup"),60,true));
    }
    if(a.containsKey("mobileServiceGroup")){
     if(!Set.of("records","crmRecords").contains(type))throw bad("手机服务卡仅适用业务列表");
     result.put("mobileServiceGroup",s.text(a.get("mobileServiceGroup"),60,true));
    }
    if(a.containsKey("recordLayout")){
     if(!Set.of("records","crmRecords").contains(type))throw bad("记录排版仅适用业务列表");
     result.put("recordLayout",choice(a.get("recordLayout"),Set.of("list","board","agenda","coverage","service")));
    }
    if(a.containsKey("noticeLayout")){
     if(!type.equals("notices"))throw bad("资讯排版仅适用公告资讯");
     result.put("noticeLayout",choice(a.get("noticeLayout"),Set.of("list","cards","bulletin","brief")));
    }
    if(a.containsKey("desktopMirror")){
     var mirror=map(a.get("desktopMirror"));keys(mirror,"page","title","panel","order");
     String other=s.text(mirror.get("page"),50,false);
     if(!pageIds.contains(other)||other.equals(page))throw bad("请选择其他已有的 PC 专题");
     result.put("desktopMirror",Map.of("page",other,"title",s.text(mirror.get("title"),60,true),
       "panel",choice(mirror.get("panel"),Set.of("standard","targets","financials")),
       "order",s.number(mirror.get("order"),0,999)));
    }
    if(a.containsKey("desktopStatus")){
     if(!type.equals("crmRecords"))throw bad("台账状态仅用于 CRM 记录");
     result.put("desktopStatus",choice(a.get("desktopStatus"),new HashSet<>(crm.states(s.text(w.get("sourceId"),50,false)))));
    }
    if(a.containsKey("desktopColumns")){
     if(!type.equals("crmRecords"))throw bad("PC 台账列仅用于 CRM 记录");
     var fields=new ArrayList<String>();var unique=new HashSet<String>();
     for(Object v:list(a.get("desktopColumns"),12))fields.add(ident(v,unique));
     result.put("desktopColumns",fields);
    }
    if(a.containsKey("desktopTrends")){
     if(!type.equals("trend"))throw bad("PC 趋势设置仅用于趋势图");
     var variants=map(a.get("desktopTrends"));keys(variants,"amount","ratio");
     var normalized=new LinkedHashMap<String,Object>();
     for(String mode:List.of("amount","ratio"))normalized.put(mode,analytics.validate(variants.get(mode),"trend"));
     result.put("desktopTrends",normalized);
    }
    if(a.containsKey("desktopTitle"))result.put("desktopTitle",s.text(a.get("desktopTitle"),60,true));
    if(a.containsKey("desktopDetail"))result.put("desktopDetail",s.text(a.get("desktopDetail"),60,true));
    if(a.containsKey("desktopPanel"))result.put("desktopPanel",choice(a.get("desktopPanel"),Set.of("standard","progress","alerts","exposure","organization","ranking","targets","financials","table")));
    if(Boolean.TRUE.equals(bool(a,"useDesktopSpan",false)))result.put("useDesktopSpan",true);
    if(a.containsKey("desktopOrder"))result.put("desktopOrder",s.number(a.get("desktopOrder"),0,999));
    if(a.containsKey("desktopChart")){
     if(!type.equals("composition"))throw bad("PC 构成图样式仅适用于构成分析");
     result.put("desktopChart",choice(a.get("desktopChart"),Set.of("bar","donut","segmented","stages","pie")));
    }
    if(a.containsKey("desktopRegion"))result.put("desktopRegion",choice(a.get("desktopRegion"),Set.of("auto","headline","analysis","ledger","context","attention","more")));
    if(a.containsKey("desktopMetrics")){
     if(!"kpi".equals(type))throw bad("PC 首排指标仅适用于指标卡");
     var metricIds=new HashSet<String>();
     for(Object definition:list(map(w.get("analysis")).get("metrics"),64))metricIds.add(s.text(map(definition).get("id"),50,false));
     var selected=new LinkedHashSet<String>();
     for(Object selectedId:list(a.get("desktopMetrics"),8)){
      String metric=s.text(selectedId,50,false);
      if(!metricIds.contains(metric)||!selected.add(metric))throw bad("PC 首排指标无效或重复");
     }
     result.put("desktopMetrics",List.copyOf(selected));
    }
    if(a.containsKey("overviewRegion"))result.put("overviewRegion",choice(a.get("overviewRegion"),Set.of("auto","headline","analysis","ledger","context","attention","more")));
    if(a.containsKey("headlineCount"))result.put("headlineCount",s.number(a.get("headlineCount"),1,8));
    if(a.containsKey("mobilePreviewLimit")){if(!Set.of("work","notices","calendar","messages","records","crmRecords").contains(type))throw bad("手机摘要条数仅适用列表组件");result.put("mobilePreviewLimit",s.number(a.get("mobilePreviewLimit"),1,10));}
    if(a.containsKey("emptyState"))result.put("emptyState",choice(a.get("emptyState"),Set.of("compact","standard","hide")));
    if(a.containsKey("density"))result.put("density",choice(a.get("density"),Set.of("standard","compact")));
    if(a.containsKey("emphasis"))result.put("emphasis",choice(a.get("emphasis"),Set.of("standard","primary","subtle")));
    if(a.containsKey("caption"))result.put("caption",s.text(a.get("caption"),120,true));
    if(a.containsKey("icon"))result.put("icon",choice(a.get("icon"),new HashSet<>(com.xinhuachao.platform.identity.PortalPages.ICONS)));
    if(a.containsKey("accent"))result.put("accent",color(a.get("accent")));
    for(String key:List.of("appsLayout","appsColumns","shortcutOrder","menuIcons","menuTitles","menuCaptions","mobileMenuLabels","mobileMenuLimit"))if(a.containsKey(key)&&!type.equals("apps"))throw bad("快捷入口配置仅适用常用应用");
    if(a.containsKey("calendarStyle")&&!type.equals("calendar"))throw bad("日程样式仅适用日程组件");
    if(a.containsKey("mobileMenuLimit")){int limit=s.number(a.get("mobileMenuLimit"),0,12);if(!Set.of(0,4,8,12).contains(limit))throw bad("手机入口数量无效");result.put("mobileMenuLimit",limit);}
    if(a.containsKey("appsLayout"))result.put("appsLayout",choice(a.get("appsLayout"),Set.of("grid","strip","panel","centers","services")));
    if(a.containsKey("appsColumns"))result.put("appsColumns",s.number(a.get("appsColumns"),2,6));
    if(a.containsKey("shortcutOrder"))result.put("shortcutOrder",choice(a.get("shortcutOrder"),Set.of("menu","selected")));
    if(a.containsKey("calendarStyle"))result.put("calendarStyle",choice(a.get("calendarStyle"),Set.of("list","agenda")));
    if(a.containsKey("menuIcons")){var icons=map(a.get("menuIcons"));var chosen=(List<?>)out.get("menuIds");if(icons.size()>50||!chosen.containsAll(icons.keySet()))throw bad("图标必须属于当前组件选中的菜单");var safe=new LinkedHashMap<String,Object>();icons.forEach((key,value)->safe.put(key,choice(value,new HashSet<>(com.xinhuachao.platform.identity.PortalPages.ICONS))));result.put("menuIcons",safe);}
    for(String key:List.of("menuTitles","menuCaptions")){
     if(!a.containsKey(key))continue;
     var values=map(a.get(key));var chosen=(List<?>)out.get("menuIds");
     if(values.size()>50||!chosen.containsAll(values.keySet()))throw bad("入口文字必须属于当前组件选中的菜单");
     var clean=new LinkedHashMap<String,String>();
     values.forEach((idKey,value)->{String label=s.text(value,key.equals("menuTitles")?24:60,true);if(!label.isBlank())clean.put(idKey,label);});
     result.put(key,clean);
    }
    if(a.containsKey("mobileMenuLabels")){var labels=map(a.get("mobileMenuLabels"));var chosen=(List<?>)out.get("menuIds");if(labels.size()>50||!chosen.containsAll(labels.keySet()))throw bad("手机短名称必须属于当前组件选中的菜单");var safe=new LinkedHashMap<String,Object>();labels.forEach((key,value)->{String label=s.text(value,16,true);if(!label.isBlank())safe.put(key,label);});result.put("mobileMenuLabels",safe);}
    out.put("appearance",result);
   }
   if(type.equals("directory")){var selected=list(w.getOrDefault("directoryFields",List.of("department","positions","phone","email","location")),11);if(new HashSet<>(selected).size()!=selected.size()||!Set.of("department","branch","positions","phone","mobile","email","location","employeeNo","manager","jobTitle","jobGrade").containsAll(selected))throw bad("通讯录展示字段无效");out.put("directoryFields",selected);var roots=list(w.getOrDefault("directoryRoots",List.of()),30);var clean=new ArrayList<String>();for(Object rawRoot:roots){String root=s.text(rawRoot,64,false);if(clean.contains(root)||s.db.sql("SELECT count(*) FROM org_unit WHERE id=:id AND enabled").param("id",root).query(Long.class).single()!=1)throw bad("通讯录组织范围无效");clean.add(root);}out.put("directoryRoots",clean);if(w.containsKey("directoryProfile"))out.put("directoryProfile",DirectoryProfileSchema.validate(w.get("directoryProfile"),this));}
   if(PortalAnalyticsSchema.TYPES.contains(type))out.put("analysis",analytics.validate(w.get("analysis"),type));
   String source=s.text(w.getOrDefault("sourceId",""),100,true),mode=s.text(w.getOrDefault("mode",""),30,true);
   if(type.equals("indicators")&&!Set.of("sales","finance","research","supply").contains(source))throw bad("请选择已登记的指标组");
   if(type.equals("records")&&!source.isBlank()&&s.db.sql("SELECT count(*) FROM business_model WHERE deleted_at IS NULL AND id=:id AND published_version IS NOT NULL").param("id",source).query(Integer.class).single()!=1)throw bad("请使用已发布台账");
   if(type.equals("crmRecords")&&!source.isBlank())crm.get(source);
   if(w.containsKey("recordView")||w.containsKey("recordDisplay")){
    if(!type.equals("records")||source.isBlank())throw bad("台账视图仅适用于已绑定模型的业务台账");
    String view=s.text(w.getOrDefault("recordView",""),40,true);if(view.isBlank())throw bad("请先选择台账视图");
    var modelSchema=views.currentSchema(source);
    if(list(com.xinhuachao.platform.models.ModelWorkspaceSchema.config(modelSchema).getOrDefault("views",List.of()),40).stream().map(CollaborationSupport::map).noneMatch(v->view.equals(v.get("id"))))throw bad("台账视图已失效");
    if(w.containsKey("recordScope"))throw bad("台账视图使用自身数据范围，请勿同时设置分析归属");
    out.put("recordView",view);out.put("recordDisplay",PortalRecordOptions.validate(w.getOrDefault("recordDisplay",Map.of()),modelSchema));
   }

   if(w.containsKey("recordScope")){if(!Set.of("records","crmRecords").contains(type)||source.isBlank())throw bad("仅业务列表支持归属配置");var binding=map(w.get("recordScope"));keys(binding,"scopePersonField","scopeDepartmentField","scopeNote");var clean=new LinkedHashMap<String,Object>();for(String key:List.of("scopePersonField","scopeDepartmentField"))clean.put(key,s.text(binding.getOrDefault(key,""),40,true));clean.put("scopeNote",s.text(binding.getOrDefault("scopeNote",""),160,true));int v=type.equals("records")?((Number)s.models.model(source,false).get("published_version")).intValue():0;var fs=analytics.fields(type.equals("records")?"model":"crm",source,v);String sp=(String)clean.get("scopePersonField"),sd=(String)clean.get("scopeDepartmentField");if(!sp.isBlank()&&!sp.equals("@owner"))analytics.field(fs,sp,Set.of("person"));if(!sd.isBlank())analytics.field(fs,sd,Set.of("department"));out.put("recordScope",clean);}
   if(type.equals("work")&&!source.isBlank()&&s.db.sql("SELECT count(*) FROM engine_category WHERE id::text=:id AND kind='flows' AND deleted_at IS NULL").param("id",source).query(Integer.class).single()!=1)throw bad("流程分类已失效，请重新选择");
   if(type.equals("notices")&&!source.isBlank()&&s.db.sql("SELECT count(*) FROM notice_category WHERE id::text=:id AND deleted_at IS NULL").param("id",source).query(Integer.class).single()!=1)throw bad("公告分类已失效");
   if(type.equals("work")&&!Set.of("","tasks","handled","mine").contains(mode)||type.equals("crmRecords")&&!Set.of("","all","mine","shared","overdue","due","unfollowed","incomplete","pool","myFollowDue","myCollectionDue").contains(mode))throw bad("组件数据范围无效");out.put("sourceId",source);out.put("mode",mode);
   var blocks=new ArrayList<Map<String,Object>>();for(Object b:list(w.getOrDefault("blocks",List.of()),30)){var block=map(b);keys(block,"type","text");String text=s.text(block.get("text"),5000,true);contentLength+=text.length();blocks.add(Map.of("type",choice(block.get("type"),Set.of("paragraph","heading","quote","bullet")),"text",text));}out.put("blocks",blocks);
   String image=s.text(w.getOrDefault("imageId",""),40,true);validateImage(image,actor,retainedImages);out.put("imageId",image);widgets.add(out);
  }
  if(widgets.isEmpty()||contentLength>50000)throw bad("至少保留一个组件，图文总量不超过 50000 字");c.put("widgets",widgets);return c;
 }
 private void validateImage(String image,String actor,Set<String> retainedImages){if(!image.isBlank()){if(!image.matches("[a-fA-F0-9-]{36}"))throw bad("图片标识无效");var f=s.db.sql("SELECT owner,content FROM business_file WHERE purpose='BUSINESS' AND id::text=:id").param("id",image).query().listOfRows().stream().findFirst().orElseThrow(()->bad("图片不存在"));if(!actor.equals(f.get("owner"))&&!retainedImages.contains(image))throw bad("请上传自己有权使用的图片");imageType((byte[])f.get("content"));}}
 public static Set<String> images(Map<String,Object> c){var ids=new HashSet<String>();for(Object v:list(c.getOrDefault("widgets",List.of()),64)){String id=String.valueOf(map(v).getOrDefault("imageId",""));if(!id.isBlank())ids.add(id);for(Object slide:list(map(v).getOrDefault("slides",List.of()),8)){String image=Objects.toString(map(slide).get("imageId"),"");if(!image.isBlank())ids.add(image);}}return ids;}
 public static String imageType(byte[] b){if(b.length>8&&b[0]==(byte)137&&b[1]==80&&b[2]==78&&b[3]==71)return "image/png";if(b.length>3&&b[0]==(byte)255&&b[1]==(byte)216&&b[2]==(byte)255)return "image/jpeg";throw bad("门户图片仅支持 PNG/JPEG");}
 public Map<String,Object> visible(Map<String,Object> source,String actor){var grants=s.policy.permissions(actor);var c=new LinkedHashMap<>(source);c.remove("audience");var out=new ArrayList<Map<String,Object>>();for(Object v:list(c.getOrDefault("widgets",List.of()),64)){var w=new LinkedHashMap<>(map(v));Object rules=w.getOrDefault("audience",List.of());if(!list(rules,100).isEmpty()&&!s.matches(rules,actor))continue;if(!available(w,actor,grants))continue;w.remove("audience");out.add(w);}filterArticleLinks(out,actor,grants);c.put("widgets",out);var visiblePages=list(c.getOrDefault("pages",List.of()),8).stream().map(CollaborationSupport::map).filter(p->out.stream().anyMatch(w->Objects.equals(w.get("pageId"),p.get("id")))).toList();c.put("pages",visiblePages);return c;}
 private void filterArticleLinks(List<Map<String,Object>> widgets,String actor,Set<String> grants){
  var slides=new ArrayList<Map<String,Object>>();
  for(var w:widgets){
   if(!"carousel".equals(w.get("type")))continue;
   var copy=new ArrayList<Map<String,Object>>();
   for(Object item:list(w.getOrDefault("slides",List.of()),8)){
    var slide=new LinkedHashMap<>(map(item));copy.add(slide);
    if(slide.containsKey("noticeId"))slides.add(slide);
   }
   w.put("slides",copy);
  }
  if(slides.isEmpty())return;
  var ids=slides.stream().map(slide->slide.get("noticeId").toString()).distinct().toList();
  var allowed=grants.contains("notices:read")?new HashSet<>(s.db.sql("SELECT n.id::text FROM collaboration_notice n WHERE n.id::text IN (:ids) AND "+NoticeController.visible()).param("ids",ids).param("u",actor).query(String.class).list()):Set.<String>of();
  slides.forEach(slide->{if(!allowed.contains(slide.get("noticeId")))slide.remove("noticeId");});
 }
 boolean available(Map<String,Object> w,String actor,Set<String> grants){
  String type=(String)w.get("type"),source=Objects.toString(w.get("sourceId"),"");
  if(type.equals("records")){
   if(!grants.containsAll(Set.of("records:read","model:"+source+":read")))return false;
   if(w.get("recordView") instanceof String view&&!view.isBlank())try{views.view(source,view,actor);}catch(org.springframework.web.server.ResponseStatusException e){if(e.getStatusCode().value()==403||e.getStatusCode().value()==404)return false;throw e;}
  }
  if(type.equals("crmRecords")&&!grants.contains("crm:"+source+":read"))return false;
  if(Set.of("calendar","messages","notices").contains(type)&&!grants.contains(type+":read"))return false;
  if(type.equals("directory")&&!grants.contains("directory:read"))return false;
  if(type.equals("work")&&Collections.disjoint(grants,Set.of("workflow:tasks","workflow:read","workflow:handled")))return false;
  return true;
 }

}
