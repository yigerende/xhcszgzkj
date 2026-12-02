package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.platform.EngineCategoryService;

/** Explicit, audited installation. No startup job overwrites a user's configuration. */
@RestController
public class PortalPresetController {
 final CollaborationSupport s; final PortalController portals; final EngineCategoryService categories; final PortalExecutivePreset executive;
 public PortalPresetController(CollaborationSupport s,PortalController portals,EngineCategoryService categories,PortalExecutivePreset executive){this.executive=executive;this.s=s;this.portals=portals;this.categories=categories;}
 UUID category(String name,int order,String actor){var ids=s.db.sql("SELECT id FROM engine_category WHERE kind='portals' AND name=:name AND deleted_at IS NULL").param("name",name).query(UUID.class).list();return ids.isEmpty()?(UUID)categories.create("portals",name,"门户工作空间分类",order,null,actor).get("id"):ids.getFirst();}
 Map<String,Object> widget(String id,String type,String title,int span,String page,String source){var w=new LinkedHashMap<String,Object>();w.put("id",id);w.put("type",type);w.put("title",title);w.put("span",span);w.put("pageId",page);w.put("sourceId",source);w.put("mobileVisible",true);w.put("menuIds",List.of());return w;}
 Map<String,Object> text(String id,String title,int span,String page,String content){var w=widget(id,"text",title,span,page,"");w.put("blocks",List.of(Map.of("type","paragraph","text",content)));return w;}
 Map<String,Object> config(String key,String actor){
  if(key.equals("ceo"))return executive.configuration(actor);
  var c=new LinkedHashMap<String,Object>();boolean employee=key.equals("employee");
  c.put("name",switch(key){case "employee"->"员工门户";case "marketing"->"营销门户";case "research"->"研发门户";case "operations"->"运营门户";default->"CEO 全公司驾驶舱";});
  c.put("theme",key.equals("ceo")?"slate":key.equals("research")||key.equals("operations")?"teal":"blue");
  c.put("isDefault",employee);c.put("autoAssign",employee);c.put("priority",employee?0:10);
  c.put("audience",List.of(Map.of("type",employee?"ALL":"USER","id",employee?"*":actor,"minLevel",0,"maxLevel",100,"descendants",false)));
  c.put("columns",12);c.put("gap",20);c.put("padding",0);c.put("maxWidth",0);c.put("background","#f3f5fa");
  String title=switch(key){case "employee"->"开启高效的一天";case "marketing"->"连接客户，推动每一个销售机会";case "research"->"让创新有序推进";case "operations"->"协同业务，保障交付";default->"全公司经营驾驶舱";};
  String subtitle=switch(key){case "employee"->"待办、应用、公告与日程，在这里有序汇集。";case "marketing"->"客户、商机、销售协同与回款，一站掌握授权业务。";case "research"->"聚焦研发协作、样品需求和重要里程碑。";case "operations"->"连接订单、服务与团队协作，及时处理运营事项。";default->"经营总览 · 销售回款 · 研发供应链 · 决策协同。数据始终按当前授权展示。";};
  c.put("banner",Map.of("visible",true,"showGreeting",!key.equals("ceo"),"title",title,"subtitle",subtitle));
  var pages=new ArrayList<Map<String,String>>();pages.add(Map.of("id","main","title",key.equals("ceo")?"经营总览":"工作首页"));
  var widgets=new ArrayList<Map<String,Object>>();
  if(employee){
   widgets.add(widget("metrics","metrics","我的工作概览",12,"main",""));widgets.add(widget("work","work","我的工作",8,"main",""));widgets.add(widget("apps","apps","常用应用",4,"main",""));widgets.add(widget("notices","notices","公司公告",8,"main",""));widgets.add(widget("calendar","calendar","我的日程",4,"main",""));
   pages.add(Map.of("id","service","title","消息与服务"));widgets.add(widget("messages","messages","工作消息",8,"service",""));widgets.add(widget("assistant","assistant","业务助手",4,"service",""));
  }else if(key.equals("ceo")){
   widgets.add(widget("sales","indicators","销售经营概览",12,"main","sales"));widgets.add(widget("finance","indicators","财务与盈利",12,"main","finance"));widgets.add(widget("research","indicators","研发进展",6,"main","research"));widgets.add(widget("supply","indicators","供应链与交付",6,"main","supply"));
   widgets.add(text("scope","数据口径",12,"main","当前销售统计来自本系统 CRM，按登录人的实际数据范围汇总，可下钻到明细。销售订单金额不等于财务营收；财务、研发、库存权威口径及金蝶连接尚未接通，不展示模拟经营数。"));
   pages.add(Map.of("id","sales","title","销售与回款"));widgets.add(widget("opportunities","crmRecords","商机清单",6,"sales","opportunities"));widgets.add(widget("orders","crmRecords","销售订单",6,"sales","orders"));widgets.add(widget("receivables","crmRecords","应收业务",6,"sales","receivables"));widgets.add(widget("payments","crmRecords","回款记录",6,"sales","payments"));
   pages.add(Map.of("id","decisions","title","决策协同"));widgets.add(widget("work","work","我的决策待办",8,"decisions",""));widgets.add(widget("calendar","calendar","经营会议与日程",4,"decisions",""));widgets.add(widget("notices","notices","公司公告",8,"decisions",""));widgets.add(widget("messages","messages","工作消息",4,"decisions",""));
  }else{
   widgets.add(widget("overview",key.equals("marketing")?"indicators":"metrics",key.equals("marketing")?"销售经营概览":"我的协作概览",12,"main",key.equals("marketing")?"sales":""));
   widgets.add(widget("work","work","我的工作",8,"main",""));widgets.add(widget("calendar","calendar","工作日程",4,"main",""));
   pages.add(Map.of("id","business","title",key.equals("marketing")?"客户与销售":key.equals("research")?"研发协同":"订单与服务"));
   if(key.equals("marketing")){widgets.add(widget("customers","crmRecords","我的客户",6,"business","customers"));widgets.add(widget("opportunities","crmRecords","我的商机",6,"business","opportunities"));widgets.add(widget("activities","crmRecords","跟进计划",6,"business","activities"));widgets.add(widget("campaigns","crmRecords","营销活动",6,"business","campaigns"));}
   else if(key.equals("research")){widgets.add(widget("research","indicators","研发项目与阶段进展",12,"business","research"));widgets.add(widget("samples","crmRecords","样品与技术协同",8,"business","samples"));widgets.add(text("guide","研发工作区",4,"business","在门户设计器中添加业务台账组件，选择公司已发布的研发项目、试验或评审台账，即可展示当前人员有权访问的数据。"));}
   else{widgets.add(widget("orders","crmRecords","订单协同",6,"business","orders"));widgets.add(widget("service","crmRecords","客户服务",6,"business","service"));widgets.add(widget("supply","indicators","供应链运营",12,"business","supply"));}
   pages.add(Map.of("id","news","title","资讯与应用"));widgets.add(widget("notices","notices","公告资讯",8,"news",""));widgets.add(widget("apps","apps","授权应用",4,"news",""));
  }
  c.put("pages",pages);c.put("widgets",widgets);return c;
 }
 @PostMapping("/api/admin/portals/initialize") @PreAuthorize("hasAuthority('portals:manage')") @Transactional
 public Map<String,Object> initialize(Authentication auth){
  s.write(auth.getName(),"portals:manage",true);var created=new ArrayList<UUID>();var retained=new ArrayList<String>();
  for(String key:List.of("employee","marketing","research","operations","ceo")){
   if(s.db.sql("SELECT EXISTS(SELECT 1 FROM portal_template WHERE preset_key=:key)").param("key",key).query(Boolean.class).single()){retained.add(key);continue;}
   var c=config(key,auth.getName());
   // An existing customized default must remain the default.
   if(key.equals("employee")&&s.db.sql("SELECT EXISTS(SELECT 1 FROM portal_template WHERE is_default AND deleted_at IS NULL)").query(Boolean.class).single()){c.put("isDefault",false);c.put("autoAssign",false);}
   String group=key.equals("employee")?"员工服务":key.equals("ceo")?"经营决策":"业务协同";
   c.put("categoryId",category(group,key.equals("employee")?10:key.equals("ceo")?30:20,auth.getName()).toString());
   var row=portals.create(c,auth);UUID id=(UUID)row.get("id");s.db.sql("UPDATE portal_template SET preset_key=:key WHERE id=:id").param("key",key).param("id",id).update();
   portals.publish(id,Map.of("version",row.get("version")),auth);created.add(id);
  }
  s.event("门户配置","portal:initialize",auth.getName(),Map.of("created",created,"retained",retained,"existingConfigurationsPreserved",true));return Map.of("created",created,"retained",retained);
 }
}
