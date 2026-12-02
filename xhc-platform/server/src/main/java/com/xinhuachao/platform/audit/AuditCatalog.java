package com.xinhuachao.platform.audit;

import jakarta.servlet.http.HttpServletRequest;

/** Explicit route catalogue. Unknown routes are still recorded without arbitrary URL/query content. */
public final class AuditCatalog {
    public record Operation(String category,String module,String action,String summary,String objectType,String resourceId) {}
    public static Operation op(String category,String module,String action,String summary,String type,String id) {
        return new Operation(category,module,action,summary,type,id);
    }
    public static String identifier(String value) {
        return value!=null && value.matches("[a-zA-Z0-9_.:@-]{1,100}")?value:"unrecognized";
    }
    public static Operation resolve(HttpServletRequest req) {
        var path=req.getRequestURI();var method=req.getMethod();boolean read=method.equals("GET");
        if(path.equals("/api/search/sources")||path.equals("/api/admin/search-settings"))return op(read?"access":"config","统一搜索",read?"search:read":"search:configure",read?"读取授权搜索来源":"维护搜索来源","search","platform");
        if(path.equals("/api/preferences"))return op(read?"access":"business","个人设置","experience:"+(read?"read":"save"),read?"读取本人使用偏好":"保存本人使用偏好","experience-preference","self");
        if(path.equals("/api/branding")||path.startsWith("/api/branding/")||path.equals("/api/admin/branding"))return op(read?"access":"config","企业品牌",read?(path.contains("/images/")||path.endsWith("/favicon")?"branding:image":"branding:read"):"branding:save",read?"读取企业品牌展示配置或图标":"维护助手与标签图标配置","branding","platform");
        if(path.startsWith("/api/documents"))return op(read?"access":"business","文档中心","document:"+(read?(path.endsWith("/content")?("true".equals(req.getParameter("download"))?"download":"preview"):"read"):method.toLowerCase()),"读取或维护授权文档","document",identifier(path.split("/").length>3?path.split("/")[3]:"list"));
        if(path.startsWith("/api/admin/sync-plans"))return op(read?"access":"config","集成中心","sync:"+(read?"read":method.toLowerCase()),"维护同步计划与运行记录","sync-plan",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/collaboration/subjects"))return op("access","协同配置","collaboration:subjects","查询协同配置范围对象","directory","subjects");
        if(path.startsWith("/api/admin/portals")||path.startsWith("/api/portal/"))return op(read?"access":"config","门户配置","portal:"+(read?"read":method.toLowerCase()),read?"读取授权门户或配置":"维护门户配置与发布","portal",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/notices")||path.startsWith("/api/admin/notices")||path.startsWith("/api/admin/notice-categories"))return op(read?"access":"business","公告资讯","notice:"+(read?"read":method.toLowerCase()),read?"读取授权公告、附件或回执":"维护公告或确认阅读","notice",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/calendar"))return op(read?"access":"business","工作日程","calendar:"+(read?"read":method.toLowerCase()),read?"读取本人参与的日程":"维护工作安排或参与状态","calendar",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/flow-operations/monitor/")&&path.contains("/form-history"))return op("access","流程表单追溯","flow-form-history:read","查询节点表单历史","workflow-form-history",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/flow-operations/monitor"))return op(read?"access":"business","流程监控","flow-monitor:"+(read?"read":"intervene"),read?"查询授权流程监控信息":"执行流程干预","workflow-monitor",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/delegations")||path.startsWith("/api/flow-operations")||path.startsWith("/api/admin/flow-operations"))return op(read?"access":"business","流程运营","flow-operations:"+(read?"read":method.toLowerCase()),read?"查询委托或流程运行信息":"维护审批委托或流程督办","flow-operations",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/message-templates")||path.startsWith("/api/messages/preferences")||path.equals("/api/messages/summary"))return op(read?"access":"config","消息中心","message:"+(read?"settings-read":"settings-save"),"读取或维护通知偏好与模板","notification-settings",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/engine-categories/")){var parts=path.split("/");return op(read?"access":"config","引擎分类","category:"+(read?"read":path.contains("/assign/")?"assign":method.equals("POST")?"create":method.equals("DELETE")?"delete":"update"),read?"查询分类":"维护引擎分类","engine-category",identifier(parts[parts.length-1]));}
        if(path.startsWith("/api/crm/")||path.startsWith("/api/admin/crm/")) {var parts=path.split("/");return op(read?"access":path.startsWith("/api/admin/")?"config":"business","CRM","crm:"+(read?"query":method.toLowerCase())+":"+identifier(parts[parts.length-1]),read?"查询授权 CRM 数据":"处理 CRM 业务或配置","crm-api",identifier(parts[parts.length-1]));}
        if(path.startsWith("/api/admin/lists/"))return op("access","平台列表","list:query","按授权分页查询列表","list",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.equals("/api/location/reverse"))return op("access","地图服务","location:resolve","解析主动定位地址，坐标和地址不入审计","location","lookup");
        if(path.startsWith("/api/admin/maps"))return op(read?"access":path.endsWith("/test")?"access":"config","地图服务",read?"map:read":path.endsWith("/test")?"map:test":"map:save","管理或测试地图地址解析配置","map-settings","amap");
        if(path.matches("/api/models/[^/]+/records/[^/]+/print")||path.matches("/api/flows/runs/[^/]+/print"))return op("access","业务表单","form:print-prepare","按当前权限生成打印数据；不代表实际已打印","form",identifier(path.split("/")[path.split("/").length-2]));
        if(path.matches("/api/models/[^/]+/records/[^/]+/action-jobs(/page)?"))return op("access","业务动作","action:jobs","查询本人接口任务","integration-job","current-record");
        if(path.startsWith("/api/admin/business-actions"))return op(read?"access":"config","业务动作",read?"action:read":path.endsWith("/publish")?"action:publish":"action:save",read?"查询业务动作配置":"维护业务动作","business-action","configuration");
        if(path.startsWith("/api/admin/connectors"))return op(read?"access":"config","接口连接器",read?"connector:read":path.endsWith("/resolve")?"connector:reconcile":"connector:save",read?"查询连接器与任务":"维护连接器或核对任务","connector","configuration");
        if(path.matches("/api/models/[^/]+/records/[^/]+/actions.*"))return op(read?"access":"business","业务动作",read?"action:buttons":"action:execute",read?"查询授权业务按钮":"执行业务按钮","model-record",identifier(path.split("/")[5]));
        if(path.startsWith("/api/admin/form-extensions"))return op(read?"access":"config","表单扩展",read?"extension:read":path.endsWith("/publish")?"extension:publish":"extension:save",read?"查询隔离脚本及版本":"维护隔离表单脚本","extension","configuration");
        if(path.matches("/api/flows/[^/]+/(start-schema|start-form)"))return op("access","流程引擎","flow:application-schema","查询授权申请节点表单","workflow-design",identifier(path.split("/")[3]));
        if(path.startsWith("/api/admin/flow-entry-bindings/"))return op(read?"access":"config","流程管理",read?"flow:entry-read":"flow:entry","读取或维护流程发起绑定","model",identifier(path.split("/")[4]));
        if(path.matches("/api/admin/(models|ledgers)/[^/]+/view-navigation(/pages)?"))return op(read?"access":"config","台账管理",read?"ledger:views-read":"model:views","读取或维护台账页签与视图","model",identifier(path.split("/")[4]));
        if(path.matches("/api/admin/ledgers/[^/]+/preview"))return op("access","台账管理","ledger:preview","按当前权限预览台账列表数据，不保存配置","model",identifier(path.split("/")[4]));
        if(path.startsWith("/api/admin/ledgers/"))return op(read?"access":"config","台账管理",read?"ledger:read":"ledger:publish","读取或维护独立台账配置","model",identifier(path.split("/")[4]));
        if(path.startsWith("/api/model-references"))return op("access","关联记录","reference:search","按当前领域权限查询关联候选","model-reference","selector");
        if(path.matches("/api/models/[^/]+/workspaces/.*")||path.matches("/api/models/[^/]+/records/[^/]+/(relations/.*|metrics)"))return op("access","配置应用","workspace:read","查询授权应用视图与关联汇总","model",identifier(path.split("/")[3]));
        if(path.startsWith("/api/form-links/"))return op("access","数据联动","form-link:resolve","按当前授权解析字段联动","model","runtime");
        if(path.startsWith("/api/form-events/"))return op("access","表单扩展",path.endsWith("/report")?"extension:client-report":"extension:runtime","表单事件授权与客户端结果声明","extension","runtime");
        if(path.startsWith("/api/admin/form-views"))return op(read?"access":"config","表单视图",read?"form-view:read":path.endsWith("/publish")?"form-view:publish":"form-view:save",read?"查询表单视图及版本":"维护表单视图","form-view","template");
        if(path.startsWith("/api/admin/reporting-relations"))return op(read?"access":"config","组织人员",read?"directory:reporting-read":"directory:reporting-update",read?"查询审批组织关系":"维护审批组织关系","directory","reporting");
        if(path.startsWith("/api/admin/browsers")||path.startsWith("/api/browsers/"))return op(read?"access":"config","自定义浏览框",read?"browser:read":"browser:save",read?"查询浏览框配置与授权数据":"维护浏览框配置","browser","configuration");
        if(path.startsWith("/api/admin/model-security"))return op(read?"access":"config","数据权限",read?"model:security-read":"model:security",read?"查看模型数据范围与字段授权":"维护模型数据权限","model","security");
        if(path.startsWith("/api/admin/messages")||path.startsWith("/api/messages"))return op(read?"access":path.startsWith("/api/admin/")?"config":"business","消息中心",read?"message:query":"message:command",read?"查询通知规则与本人消息":"处理通知操作","message","messages");
        if(path.startsWith("/api/files"))return op(read?"access":"business","业务附件",read?"file:download":"file:upload",read?"下载授权附件":"上传附件","file",path.split("/").length>3?identifier(path.split("/")[3]):"upload");
        if((path.equals("/api/directory/options")||path.equals("/api/directory/page")))return op("access","组织目录","directory:select","查询可选择人员与部门","directory","options");
        if(path.matches("/api/models/[^/]+/export"))return op("access","业务台账","record:export","导出授权台账数据","model",identifier(path.split("/")[3]));
        if(path.startsWith("/api/admin/flow-designs/tests"))return op(read?"access":"config","流程测试",read?"flow:test-read":"flow:test-command",read?"查询本人隔离测试":"操作隔离测试，不写入正式业务","workflow-test",path.split("/").length>5?identifier(path.split("/")[5]):"list");
        if(path.matches("/api/admin/flow-designs/[^/]+/(current-config|new-version)"))return op("config","流程管理",path.endsWith("/new-version")?"flow:new-version":"flow:current-config",path.endsWith("/new-version")?"主动创建流程新版本":"修改当前流程版本并生效","workflow-design",identifier(path.split("/")[4]));
        if(path.matches("/api/admin/flow-designs/[^/]+/model-update(-preview|s)?"))return op(path.endsWith("/model-update")?"config":"access","流程管理",path.endsWith("/model-update")?"flow:model-update":"flow:model-update-preview",path.endsWith("/model-update")?"同步建模到流程草稿":"对比流程绑定的建模版本","workflow-design",identifier(path.split("/")[4]));
        if(path.equals("/api/admin/flow-designs")||path.startsWith("/api/admin/flow-designs/")) {
            var parts=path.split("/");var id=parts.length>4?identifier(parts[4]):"list";
            return op(read?"access":"config","流程引擎",read?"flow:config-read":path.endsWith("/activate")?"flow:activate":path.endsWith("/revise")?"flow:revise":path.endsWith("/revision-preview")?"flow:revision-preview":path.endsWith("/publish")?"flow:publish":path.endsWith("/validate")?"flow:validate":method.equals("POST")?"flow:create":"flow:save",read?"查询流程配置与版本":"维护审批流程配置","workflow-design",id);
        }
        if(path.matches("/api/flows/runs/[^/]+/(status|viewed)"))return op(read?"access":"business","流程中心",read?"flow:status-read":"flow:document-viewed",read?"查询授权流程办理状态":"记录本人打开流程单据","workflow-run",identifier(path.split("/")[4]));
        if(path.endsWith("/route-preview")&&path.startsWith("/api/flows/"))return op("access","流程中心","flow:route-preview","预览审批路径与节点人员，不执行节点动作","workflow","preview");
        if(path.startsWith("/api/flows/handled"))return op("access","流程中心","flow:handled-read","查询本人办理快照","workflow-decision","handled");
        if(path.equals("/api/flows/inbox-categories"))return op("access","流程中心","flow:inbox-categories","查询本人流程列表分类和数量","workflow-category","inbox");
        if(path.endsWith("/draft-preview")&&path.startsWith("/api/flows/"))return op("access","流程中心","flow:draft-preview","查看授权的待配置流程，仅预览不执行","workflow-design",identifier(path.split("/")[3]));
        if(path.equals("/api/flows/start-categories")||path.equals("/api/flows/start-category-cards")||path.equals("/api/flows/start-directory"))return op("access","流程中心","flow:start-categories","查询当前授权的流程分类","workflow-category","catalog");
        if(path.startsWith("/api/flows/start-options"))return op("access","流程中心","flow:start-catalog","查询当前授权的流程发起目录","workflow-design","catalog");
        if(path.startsWith("/api/flows/")) {
            var parts=path.split("/");var id=parts.length>4?identifier(parts[4]):"list";
            return op(read?"access":"business","流程引擎",read?"flow:read":path.endsWith("/decision")?"flow:decision":path.endsWith("/resubmit")?"flow:resubmit":path.endsWith("/withdraw")?"flow:withdraw":path.endsWith("/transfer")?"flow:transfer":path.endsWith("/copy")?"flow:copy":"flow:start",read?"查询授权审批与节点详情":"处理台账审批","workflow-run",id);
        }
        if(path.equals("/api/admin/models")||path.startsWith("/api/admin/models/")) {
            var parts=path.split("/");var id=parts.length>4?identifier(parts[4]):"list";
            return op(read?"access":"config","建模引擎",read?"model:read":path.endsWith("/publish")?"model:publish":method.equals("POST")?"model:create":"model:save",read?"查询模型及发布版本":"维护模型与表单版本","model",id);
        }
        if(path.equals("/api/models")||path.startsWith("/api/models/")) {
            var parts=path.split("/");boolean record=parts.length>4&&parts[4].equals("records");var id=parts.length>5?identifier(parts[5]):parts.length>3?identifier(parts[3]):"list";
            return op(read?"access":"business","业务台账",read?(path.endsWith("/history")?"record:history":record?"record:read":"model:catalog"):path.endsWith("/archive")?"record:archive":method.equals("POST")?"record:create":"record:edit",read?"查询授权模型及业务记录":"维护授权业务记录",record?"model-record":"model",id);
        }
        if(path.equals("/api/auth/login")) return op("access","身份认证","auth:login","企业账号登录","account","login");
        if(path.equals("/api/auth/logout")) return op("access","身份认证","auth:logout","退出登录","account","logout");
        if(path.equals("/api/auth/navigation")) return op("access","页面导航","navigation:check","实时校验身份与页面权限","menu","page");
        if(path.equals("/api/auth/me")) return op("access","身份认证","auth:me","读取当前身份","account","current");
        if(path.equals("/api/admin/directory/options")) return op("access","组织人员","directory:options","查询人员维护选项","directory","options");
        if(path.equals("/api/admin/users") || path.startsWith("/api/admin/users/")) {
            var parts=path.split("/");var id=parts.length>4?identifier(parts[4]):(read?"list":"new");
            var suffix=parts.length>5?parts[5]:"";
            var action=read?(suffix.equals("impact")?"user:impact":"user:list"):method.equals("POST")?"user:create":suffix.equals("password")?"user:password":suffix.equals("state")?"user:state":"user:update";
            return op(read?"access":"config","组织人员",action,read?"查询员工资料及未办事项":suffix.equals("password")?"重置员工登录密码":"维护员工资料与状态","user",id);
        }
        if(path.equals("/api/admin/roles") || path.startsWith("/api/admin/roles/")) return op(read?"access":"config","角色权限",read?"role:list":method.equals("POST")?"role:create":"role:update",read?"查询角色目录":"维护角色资料与状态","role",path.equals("/api/admin/roles")?(read?"list":"new"):identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/org/")) return op(read?"access":"config","组织人员",read?"org:impact":"org:update",read?"查询组织关联影响":"调整组织资料、层级与状态","org",identifier(path.split("/")[4]));
        if(path.startsWith("/api/admin/positions/")) return op("config","组织人员","position:update","修改岗位资料与状态","position",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.equals("/api/navigation/resolve")) return op("access","门户导航","menu:resolve","校验当前页面的菜单入口","menu","page");
        if(path.equals("/api/admin/menus/move")) return op("config","菜单管理","menu:move","移动菜单及调整层级顺序","menu","layout");
        if(path.equals("/api/admin/menus") || path.startsWith("/api/admin/menus/")) {
            var id=path.equals("/api/admin/menus")?(read?"list":"new"):identifier(path.substring(path.lastIndexOf('/')+1));
            return op(read?"access":"config","菜单管理",read?"menu:read":method.equals("DELETE")?"menu:delete":method.equals("POST")?"menu:create":"menu:update",
                read?"查询前台菜单配置":method.equals("DELETE")?"删除前台菜单":method.equals("POST")?"新增前台菜单":"修改前台菜单","menu",id);
        }
        if(path.startsWith("/api/navigation/access/")) return op("access","门户导航","menu:access","校验前台菜单访问","menu",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/access/check/")) return op("access","角色权限","permissions:check","校验页面资源访问","permission",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.startsWith("/api/admin/access/")) {
            var id=identifier(path.substring(path.lastIndexOf('/')+1));
            if(path.contains("/users/")) return op("config","角色权限","user:access","调整人员安全等级及授权归属","user",id);
            if(path.contains("/preview/")) return op("access","角色权限","permissions:preview","预览人员实际权限","user",id);
            return op(read?"access":"config","角色权限",read?"permissions:read":"permissions:save",read?"查询授权配置":"保存资源授权规则","permission",id);
        }
        if(path.equals("/api/admin/positions")) return op(read?"access":"config","组织人员",read?"position:list":"position:create",read?"查询组织岗位":"新增组织岗位","position",read?"list":"new");
        if(path.startsWith("/api/admin/mobile-applications")||path.startsWith("/api/mobile-applications/")) return op(read?"access":"config","移动应用",read?"application:read":"application:configure",read?"读取移动应用与工作台":"配置移动应用","application","catalog");
        if(path.startsWith("/api/admin/feishu")||path.startsWith("/api/auth/feishu")) return op(read?"access":"config","飞书集成",path.contains("/auth/")?"feishu:login":read?"feishu:read":"feishu:configure",path.contains("/auth/")?"飞书身份验证":"访问飞书集成配置","integration","feishu");
        if(path.equals("/api/system-addresses")||path.equals("/api/admin/system-addresses")) return op(read?"access":"config","基础设置",read?"addresses:read":"addresses:save","系统访问地址","settings","addresses");
        if(path.equals("/api/activity/events")) return op("access","界面交互","activity:report","接收界面操作报告","page","activity");
        if(path.equals("/api/admin/audit") || path.equals("/api/admin/audit/events")) return op("access","审计中心","audit:search","查询审计记录","audit-query","events");
        if(path.startsWith("/api/admin/audit/events/")) return op("access","审计中心","audit:view","查看审计详情","audit-event",identifier(path.substring(path.lastIndexOf('/')+1)));
        if(path.equals("/api/admin/audit/options")) return op("access","审计中心","audit:options","读取审计筛选项","audit-query","options");
        if(path.equals("/api/admin/org")) return op(read?"access":"config","组织人员",read?"org:list":"org:create",read?"查询组织结构":"新增组织部门","org",read?"list":"new");
        if(path.startsWith("/api/admin/forms")) {
            String id=path.equals("/api/admin/forms")?"list":identifier(path.substring(path.lastIndexOf('/')+1));
            return op(read?"access":"config","表单设计",read?"form:read":"form:save",read?"查询表单配置":"保存表单草稿","form",id);
        }
        if(path.equals("/api/workflow/route-preview"))return op("access","流程中心","workflow:route-preview","预览基础申请路径与办理人","request","preview");
        if(path.equals("/api/workflow/inbox")) return op("access","流程中心","workflow:inbox","按当前员工分页查询基础流程事项","request","inbox");
        if(path.equals("/api/workflow/requests")) return op(read?"access":"business","流程中心",read?"workflow:list":"workflow:start",read?"查询本人申请":"提交业务申请","request",read?"list":"new");
        if(path.matches("/api/workflow/requests/[^/]+/history")) return op("access","流程中心","workflow:history","查看申请操作历史","request",identifier(path.split("/")[4]));
        if(path.equals("/api/workflow/tasks")) return op("access","流程中心","workflow:tasks","查询分配给我的待办","task","list");
        if(path.matches("/api/workflow/tasks/[^/]+/complete")) return op("business","流程中心","workflow:complete","办理申请审批","task",identifier(path.split("/")[4]));
        if(path.equals("/api/admin/users")) return op("access","组织人员","user:list","查询人员账号","user","list");
        if(path.equals("/api/admin/roles")) return op("access","角色权限","role:list","查询角色权限","role","list");
        if(path.equals("/api/admin/workflows")) return op("access","流程管理","workflow:definitions","查询流程定义","workflow","list");
        if(path.equals("/api/admin/overview")) return op("access","管理总览","platform:overview","读取管理总览","platform","overview");
        if(path.equals("/api/agent/status")) return op("access","业务助手","agent:status","检查助手连接状态","agent","status");
        if(path.startsWith("/api/openapi") || path.startsWith("/api/docs")) return op("access","接口文档","api:docs","访问接口文档","api","docs");
        return op("access","接口访问","api:unmapped","访问未登记接口","api","unmapped");
    }
}
