> 2026-11-16（V53–V54）：建模、台账、流程配置职责已独立。基础表单在建模管理，列表/统计/页签/按钮在台账管理，节点/动作/发起绑定在流程管理；均引用同一模型与数据权限。修复了模型升级后原发布流程无法发起的问题，研发立项归档建账已验证。48 个迁入草稿仍需完成审批来源及字段等核对，不能当作已启用。详情见 [职责拆分记录](engine-workbench-20261116-progress.md) 与 [使用说明](../../方案/建模台账流程-职责拆分与使用说明.md)。

> 2026-10-30（总手册 v1.55）：独立助手 PC :15179/assistant、H5 :15180/m/assistant 已落地，PC/H5 顶部动态 X、后台配置草稿和下载中心已做。用户确认自有 Vue 前端 + Hermes 能力，安装包后做；真实任务、设备控制、配置持久化尚未接入。见[前端说明](../../方案/芯华超助手-前端使用与运行说明.md)与[完整方案](../../方案/芯华超Agent-云端与员工电脑完整建设方案.html)。以下旧“仅原型 / AI 最后做”不覆盖本批已授权前端范围。

> 2026-10-29 全项目永久原则：所有新业务与改造默认由后台菜单/门户/权限/流程/建模配置承载；引擎缺能力或企业视觉不足，先增强通用引擎及后台配置 UI。禁止模型名/业务名特判和专属业务硬编码。只有用户明确特殊要求可例外，详见总手册 v1.39 §2.0。

> 2026-10-23：新增 [可配置经营驾驶舱](executive-dashboard.md)，在既有 portal draft/release 中保存分析配置。服务端对授权 CRM/固定发布版本台账进行数值聚合，前端复用 SVG 分析组件；未新增数据库迁移，下一迁移仍为 V32。

# 架构与实施记录

> 2026-10-23 更新：流程运营新增真实[流程监控与干预](workflow-monitoring.md)；后台管理功能可[挂载到员工自定义菜单](management-page-mounts.md)，按菜单及功能授权给非 ADMIN 用户使用。下文早期“全部管理接口必须 ADMIN”的描述以此次有界授权入口为准。独立后台、领域权限、数据范围与审计继续保留。

> V28：门户发布和灵活组件配置、公告、日程、消息偏好/模板及流程运营已落地，见 [协同模块](collaboration-workspace.md) 与 [实际验收](verification/collaboration/delivery.md)。复用原领域 API、当前权限、Flowable、审计和 PostgreSQL，不增加平行身份或任务引擎。

> V27（2026-10-23）：建模／流程采用左侧多级分类树，菜单按目录独立分页，CRM 三级目录由正式配置 API 持久化；路由一次实时鉴权、设计器按需加载、CRM 并行读取。使用与实测见 [目录树与导航修复](verification/navigation-tree/delivery.md)。

> V26（2026-10-23）：建模／流程独立分类、必选校验与调整归属已接入。后台菜单支持按目录查看全部后代，CRM 优化即时筛选、详情加载反馈与按需关联查询。见 [分类说明](engine-categories.md)。

> CRM（V24–V25，2026-10-23）：20 个可挂载页面、17 类业务对象、独立管理配置和 H5 已接真实接口；客户公海、报价到合同订单、审批与回款链路、审计及统一分页见 [实施说明](crm-implementation.md) 与 [验收](verification/crm/delivery.md)。员工 PC 侧栏按最新确认模板展开为 190px。高级 CRM 规则和外部集成边界详见实施说明；不把本次短测当作完整容量签收。

> V22（2026-10-23）：后台高德配置、服务端坐标转换与地址解析已接通，PC/H5 定位自动填地址并保存；Key 加密且不回显。见 [地图与定位地址](map-address.md) 与 [验收](verification/map-address/delivery.md)。

> V21 更新：节点信息直达操作人/前后赋值与接口/签字意见；节点模板右键字段权限和直接插入 JS 代码块；字段联动分步骤配置。见 [节点配置说明](node-configuration.md) 与 [验收记录](verification/node-configuration/delivery.md)。

> V20 更新：[节点编排与通用数据联动](workflow-routing-and-data-links.md) 增加真实 Flowable 条件/并行网关、申请/归档自动节点、独立视图和授权数据带出，保留同事务与审计。追加 JSONB 查询索引；集中 50 人联动测量仍未达到延迟目标，见 [本批验收](verification/routing-linkage/delivery.md)。

> 最新实现：V14–V19 的 [流程与建模增强](engine-enhancement.md) 已补充动态审批与多人办理、独立模板、布局与规则、QuickJS 事件、浏览框带出、业务按钮与可靠接口任务。本文原有基础架构与授权约束继续有效；早期实现边界与新功能冲突时以增强说明为准。验收证据见 [实施进度](engine-enhancement-progress.md)。

> 2026-10-22 更新：本轮已增加字段按落点拖入、模型独立菜单/链接菜单，以及流程“发布新版本 / 修订原版本”。原版本修订通过不可变技术修订快照与 Flowable 迁移应用于兼容的未完成实例；已完成历史不变。最新语义与边界见 [建模菜单与流程修订](studio-and-workflow-revisions.md)，下文一期“未开放链接”“始终固定原版本”等描述仅为历史基线，不再作为当前限制。


基线日期：2026-10-20。项目为全新开发，未复用同级早期源码。

## 请求内授权快照（2026-10-22）

权限查询仅在同一次 HTTP 请求内复用，不跨请求缓存。业务共享锁获取后清空此前快照，配置独占锁获取后该请求禁用复用，后台任务仍实时读取。该优化保留锁后授权复核、事务内最后管理员保护及撤权生效；6 项单元测试、撤权/组织/竞争写回归和 50 活跃身份短测均有单独证据。见 [本次验收](verification/engine-enhancement/delivery.md)。

## 同名工程重建与界面基准

按用户要求，旧 `xhc-platform` 目录已整棵删除，独立开发的技术底座统一迁入 `xhc-platform`，当前不再保留第二个开发工程。迁入时同步修正本地工具路径，保留新底座自己的数据库和随机初始化凭据，没有迁移旧工程的数据或源码。

界面以 `../方案/芯华超-企业协同平台-产品原型.html` 和 `../方案/芯华超-企业协同平台-后台管理.html` 为准。`packages/shared/theme` 保存原型 CSS 和静态 SVG 图标，Vue 实现导航、登录及真实接口交互。员工门户与管理后台分别运行，业务助手采用独立侧栏工作区。

原型中的销售额、客户项目、人员、通知和 AI 回复不作为业务数据导入。已经接通的组织、申请、待办、表单和审计读取 PostgreSQL；其余模块显示空状态。门户草稿、不可变发布和人群分配已落库；设计器预览仅展示布局，运行时组件查询当前员工授权数据。Agent 执行保持未连接，输入框只用于体验工作区与准备任务文本。

## 运行拓扑

```text
员工门户 :5173 ─┐
移动门户 :15175 ─┤  /m/ 独立 H5 界面
                ├─ /api 反向代理 → Java :18080 → PostgreSQL :15432
管理后台 :15174 ─┘                    │
                                     ├─ Spring Security → Redis 会话 / 登录限流 :16379
                                     ├─ 组织 / 表单 / 审计
                                     ├─ Flowable 8（同数据源、同事务）
                                     └─ AgentRuntime 接口（未连接）
```

电脑门户、移动门户与管理后台共用 API 契约，不重复维护账号、流程和业务权限。移动端新增本机入口 `:15175/m/`，与电脑端共用 `packages/shared/workflow-api.ts`、鉴权及界面审计；它不加载 Element Plus 与表单设计器。管理页面的可见性只是第一层，后端 `/api/admin/**` 还会校验管理员身份；组织写入和审批另有方法权限校验。

## 与方案相比的工程决策

1. **保留 Java 21 + Spring Boot 4.1.1 + Flowable 8.0.0。** 已实际编译、启动并跑通审批。MyBatis 4.0.1 在组织查询中使用；其他简单持久化暂用 Spring JDBC，二者使用同一连接池、事务，不引入第二套 ORM。
2. **PostgreSQL 从规划的 17 改用 18.3。** 本机已有 18.3 程序。此次只复用可执行程序，另建 `.local/postgres-data`，监听 `127.0.0.1:15432`，采用独立用户和数据库；没有连接、修改、停止原有 5432 服务。Flyway、MyBatis、Flowable 和 Session 已在 18.3 实际验证。
3. **使用项目内 Node 24、Java 21、Maven 3.9。** 本机全局 Node 25 / Java 17 保持原样。工具下载来源与哈希在 `tool-checksums.json`。
4. **Spring Security + Redis 服务端 Session。** 浏览器不存 JWT 或模型密钥，使用 HttpOnly、SameSite=Lax Cookie 和 CSRF token。每个已登录请求重新读取用户状态、auth_version 与权限，停用/改密/撤权下一请求生效。Spring Session 已从 JDBC 切换为 Redis，旧会话表保留但不再使用；Redis 共享会话、登录限流及异常策略见 [redis-implementation.md](redis-implementation.md)。HTTPS 环境必须启用 Secure Cookie。当前没有接 SSO。
5. **保留流程 XML 校验，采用标准类路径运行。** 本机在包含中文路径的 Boot 嵌套 JAR 启动中，Flowable 的 BPMN XSD 相对资源解析失败。开发启动器将当前构建按 SHA-256 分目录展开 classes/lib 后运行；容器模板也使用平铺 classes/lib。没有关闭 XML 校验。该决策仅记录实际故障现象，不宣称已覆盖全部 OS/JDK 组合。
6. **开发自动建表与生产升级分开。** 业务及 Session 表由 Flyway 管理。Flowable 自动升级默认关闭，本地启动脚本显式打开；上线需按锁定版本准备官方升级脚本，不使用开发参数直接升级生产。
7. **保留初始固定流程兼容基础申请。** `foundationApproval` 负责提交、指定管理员审批、通过/拒绝终结；新增台账流程采用 V9 受控配置并映射至 Flowable。流程任务、业务状态和业务审计共用数据库事务。
8. **模型发布使用封闭 schema。** JSONB 保存 schema/options，使用版本乐观锁；发布快照不可变，员工表单只渲染受支持的类型。任意 HTML、脚本、远程组件和接口配置不会被执行。具体能力见 [model-engine.md](model-engine.md)。
9. **AI 默认不可执行。** `AgentRuntime` 为可替换边界，`UnconfiguredRuntime` 明确返回未连接。当前不创建共享 Hermes owner，不加载插件，不使用已有模型凭据，不把员工标识作为授权依据。
10. **飞书采用本系统主导的集成。** 本系统是组织与人员主源，单向同步到飞书；飞书提供移动网页入口、账号关联和机器人通知，本系统保留全部业务权限与安全等级判断。拟用 PostgreSQL outbox 可靠记录组织同步/通知任务，Redis 缓存应用 token 和限流。当前仅完成方案及待接入展示，没有真实连接；具体方案见 [feishu-integration.md](feishu-integration.md)。
11. **电脑与手机分别设计界面，共用业务能力。** 用户已确认；保留现有电脑门户和独立后台，新增 `apps/mobile`（Vue 3 + TypeScript + Vant 4.10.2）移动 H5 入口。现已接通登录、授权菜单、基础申请、发布模型记录、可配置台账待办与历史查询；电脑/手机共享 schema、版本、授权、业务状态和服务端审计，允许客户端采用独立布局。飞书可分别配置桌面与移动主页，链接入口不依赖免登、机器人或通讯录 API 接通。详见 [mobile-architecture.md](mobile-architecture.md)。

## 数据与模块所有权

| 模块 | 当前拥有的数据 | 约束 |
|---|---|---|
| identity | app_user、app_role、user_role、access_resource、access_rule、user_position；Redis 会话与限流 | 六类授权对象、等级和父子菜单；旧 role_permission 为历史迁移输入，旧 spring_session 已停用 |
| org | org_unit、app_position | 公司/分部/部门类型、岗位所属组织；新增必须引用已有组织 |
| forms | form_definition | 管理员草稿，JSONB、版本检查 |
| workflow | business_request、workflow_design/release/run/decision/action、model_record.approval_status、Flowable ACT_* 引擎表 | 基础申请与台账流程并行保留；新流程/表单版本不可变绑定；审批和状态只由授权命令在共享事务中推进 |
| audit | audit_event | ATTEMPT/RESULT 独立事务；BUSINESS 与业务同事务；权限分离；只追加触发器 |
| agent | 当前无持久化任务表 | 运行时未配置，不能执行业务工具 |

`audit_event` 已通过 V2 增加只追加触发器，拦截 UPDATE/DELETE/TRUNCATE；运行角色仍为库 owner，owner 可以绕过该约束，不宣称数据库管理员无法篡改。租户字段没有被当成多租户实现；本阶段明确单公司。

## 下一阶段开发顺序

**2026-10-27 用户纠正：文档中心已交付，当前主线回到营销管理（业务员）、人事管理（HR，含培训）、研发项目管理等实际业务功能。知识库、AI 助手、专家技能及 Agent 底层接入放最后。** 这替代早期先验证 Hermes 再建设业务模块的顺序；三类业务之间的具体次序按后续用户指令，不把建议当作已确认。

0. 全员操作留痕：先建立统一审计基础与审计中心，再随人员、权限、门户、流程和 Agent 模块同步扩展覆盖。用户已明确员工与管理员所有操作必须可追踪，设计及验收规则见 [audit-design.md](audit-design.md)。一期已覆盖现有 API、安全事件和界面报告，并上线独立审计中心；实测范围及剩余能力见 [audit-implementation.md](audit-implementation.md)。新模块必须同步补充业务语义，不能仅依赖通用接口日志。
1. 人员、岗位、角色授权与数据范围；组织调整及权限回归。六类对象/安全等级、两级菜单授权及组织人员岗位角色基础管理已落地，见 [access-control.md](access-control.md) 和 [directory-management.md](directory-management.md)。V7 增加目录状态/版本及维护权限，已有会话每请求刷新授权；改密/启停通过 auth_version 撤销旧会话。停用员工与流程发起共用授权事务锁，检查未完成事项后再停用。离职转交、首次改密和业务数据范围仍需建设。
2. V12 已完成浏览框、明细、附件、关联引用、列表视图、部门数据范围与字段权限；后续按真实业务确认专属约束，保持受控 schema 和不可变发布版本。
3. 门户配置已实现：按六类人群与等级匹配发布模板，自由页面/组件布局、受控数据来源、手机显隐与排序；继续按需要登记新组件。
4. 继续公司实际业务模块：营销管理复用 CRM；人事管理包含培训并复用组织权限；研发项目管理复用流程、建模和文档。模块保持菜单挂载、独立后台、统一权限审计、真实分页及 PC/H5；具体范围在相应业务批次确认。
5. 知识库、AI 业务助手、专家/技能和 Agent 执行框架最后推进；运行时保留适配边界，尚未确定的 Hermes/DeepSeek 选择不得写成已接入或当前优先任务。

销售、库存、财务等权威数据口径和 ERP 接口尚未确认，因此没有造假业务统计或连接生产系统。

## 建模与表单一期（2026-10-21）

V8 新增 business_model、model_release 和 model_record。已实现草稿/不可变发布版本、封闭字段 schema、本人台账、模型级操作授权及业务审计。后台发布工作台采用平台受控字段编辑器；独立 FormCreate 草稿保留，不执行任意 HTML/脚本/远程数据配置。PC 与移动端共用受控 schema 和服务端规则。记录以 JSONB 保存并由服务端类型校验，不宣称动态物理建表。详细范围见 [model-engine.md](model-engine.md)。

## 流程引擎一期（2026-10-22）

V9 新增流程设计草稿、不可变发布快照、运行实例、节点决定及内置动作执行记录，并为 `model_record` 增加审批状态。后台流程设计器将封闭 JSON 定义编译成 Flowable BPMN；运行时继续使用嵌入式 Flowable、同一 PostgreSQL 数据源、Spring 事务、授权事务锁及业务审计。流程启动固定已发布的模型和流程版本。支持顺序审批、数字条件、四类目录审批对象、节点字段权限及退回修改重提；配置不执行任意 BPMN XML、脚本、流程表达式或 HTTP action。详细边界见 [workflow-engine.md](workflow-engine.md)。

## V12 业务单据、审批操作与站内通知

新增 models 模块数据：model_browser/release、model_scope_rule、model_field_policy、business_file、record_file；新增 workflow_transfer/copy/operation，保留不可变历史；新增 messages 模块 notification_rule/job 与 inbox_message。V12 是追加迁移，已运行后禁止修改，后续变更增加新迁移。

业务写使用 AccessPolicy.lockUse 的共享 PostgreSQL 事务 advisory lock（键 82745109）；配置/授权/目录停用使用同键 lockChanges 独占锁。所有写在取得锁后复查授权，互斥关系保留撤权/停用一致性，同时允许不同单据并行。lockCommand 用独立命令键锁保护创建/发起幂等，单据与流程更新继续行锁、版本冲突和事务审计。不得把共享锁改为无锁，也不得在读取权限后等待锁而不再次验证。

候选任务读取采用限量查询、运行快照批量读取和同请求候选条件复用，避免任务×候选人的 N+1。列表中的瞬时任务可能已被另一员工处理，后续办理以事务内任务及版本为准，预期 404/409 必须单列统计。

通知当前为本地同步事务投递；notification_job 是持久记录，不是已接通外部 worker 的证明。飞书连接器后续扩展独立渠道和可靠外部投递，不改变本系统主数据与权限权威。

本机生产构建验收预览：`python scripts/dev.py preview`，端口 portal 15176、admin 15177、mobile 15178/m/。使用 gzip 静态文件与 API 代理，进程由同一生命周期管理；这是验收工具，不是生产部署方案。测量说明见 `docs/verification/performance/`。


## V29 门户正式配置与分类

门户分类复用 `engine_category` 的独立 `portals` 类型，与模型/流程类型隔离；五个门户通过审计初始化命令持久化并发布。当前员工首页来自正式默认门户，支持范围内手动切换与自动匹配，PC/H5 同步。旧无配置兜底继续保留，任何启动不重置用户配置。详见 [portal-presets.md](portal-presets.md)。

## V31 表单业务历史

`workflow_form_event` 保存不可变表单快照、前后数据、节点／任务／版本／实际执行人／触发人和可信来源；`form_extension_execution.form_context` 固定脚本下发上下文。`model_record` 触发器覆盖持久化字段变更及归档，Java `FormTrace` 使用事务局部上下文关联节点与规则，嵌套动作恢复上下文。事件与业务共用 PostgreSQL 事务；通用审计仍脱敏。读取通过独立监控历史 API 逐次授权，列表不读取大 JSON，快照详情按需加载。详见 [workflow-form-history.md](workflow-form-history.md)。

## V32 文档与同步、V33 审计计数

文档复用统一身份、六类范围、分类树与 business_file 存储；DOCUMENT 与 BUSINESS 用途在后端隔离。不可变文档版本、发布记录和事件配合乐观锁与事务审计，手机独立布局但共享领域接口。

同步计划复用已发布业务动作和连接器执行器；计划扫描与入队共事务，网络派发在事务外，当前权限复查与版本去重保持。每次尝试持久化，真实远端集成仍需实际配置验证。

V33 对审计精确计数拆分互斥结果/待定分支，并增加窄覆盖索引与追加表自动维护频率；保留快照边界、不采样、不缓存权限或省略审计。下一迁移 V34。

## V34–V37 在线文档

原生内容存 PostgreSQL，不可变 revision + epoch/version + ProseMirror steps。Tiptap 是编辑 UI；独立 Node 18181 只做有界结构验证与步骤运算，没有身份/业务存储。Java 在运算前后鉴权，事务提交正文快照、步骤、版本和审计；不是 Yjs/Hocuspocus 架构。

Office 独立 Docs 10.0.0 处理 OOXML；平台签发特定文件的短期会话票据，HS256 回调验证并有界取件。保存请求关联 userdata 回执，只有文件和审计提交才确认，精确回调重复幂等；内容回退不能被历史文件哈希误当作重复。服务端定时复核当前授权并调用 drop，取件/回写始终现查权限。只读发布版本与编辑草稿独立 key。服务 URL 和加密密钥的会话快照用于配置变更后的旧会话断开。

V35 区分主动上传与生成快照；V36 记录服务端断开；V37 保存回执。迁移保留追加式历史，下一版 V38。运行与许可证边界见 [cloud-document-operations.md](cloud-document-operations.md)。


## V38 通用配置应用

增加通用 MODEL/CRM/DOCUMENT 关联、固定文档版本引用、反向子台账与权限内汇总，数据范围支持人员字段及关联参与人。模型 workspace 配置驱动 PC 列表/看板/日期排期与 H5 卡片/全页详情；应用视图以稳定 page_key 挂载菜单，不能跳过祖先授权。

CREATE_BUNDLE 使用既有 Flowable 事务、命令幂等和业务审计，按有界配置循环明细，创建关联记录。日期/数值/状态迁移/引用一致性/当前人员约束在服务端统一执行。引用的归档保护使用策略变更独占锁，避免并发产生悬空关系。

研发的 9 个模型、17 类逻辑动作、立项流程、角色菜单及门户仅为受审计后台配置；Java/Vue 没有 rd_project/rd_task 特例。升级保留原发布快照，运行中的旧 hook 可用原目标版本并重新检查当前权限；不把 UI 升级当成旧记录迁移。

ReadRequestMemo 只在单次 GET 中复用模型/范围元数据；取得策略锁立即清空并永久禁用本请求复用，与 AccessPolicySnapshot 相同边界。禁止跨请求缓存授权以换性能。

V1–V38 已运行且不可修改，下一迁移 V39。详见 [实现与边界](configured-workspaces.md) 和 [本批验证](verification/configured-workspaces/delivery.md)。

## V39 测试配置生命周期

模型/流程定义及流程实例增加删除标记，保留发布快照、表单事件与审计。活跃目录、发起候选、菜单候选和流程列表排除删除对象。测试夹具按明确 ID 清单清理，禁止启动重置与删库。见 [清理规则](test-data-cleanup.md)。下一迁移 V40。

## V40 通用记录完整性与人事财务配置

model_unique_value 维护配置业务键的数据库唯一约束，记录固定发布版本驱动不可变状态保护。现有事务、策略锁、业务历史及审计不变。通用精确公式、限定来源的动作建账、模型查询批量生成及关联快照校验服务 HR/薪酬配置，无业务模型 ID 特判。正式配置、操作与边界见 [people-finance.md](people-finance.md)。V1–V40 已执行，下一迁移 V41。

## V41 期间取数、批次核对与审批后办理

通用 RecordSources/RecordSourceService 在既有授权和事务内执行有界来源查询、期间转换、唯一/最近取值、聚合与空集断言。模型字段决定匹配和带出，不含业务名称分支；来源固定发布版本、实时数据/字段范围及完整范围要求。共享领域锁串行相关写入，审批重算发现与已提交来源值不同则拒绝，保证审批依据一致。FIELD_COMPARE 用于人数等精确跨字段校验。

configured_change_job 保存通过流程动作登记的生效日期、来源审批快照、目标记录版本和目录权限版本。调度器在排他策略锁下重新授权；档案、可选组织变更及审计同事务提交。原办理人可按权限重试/取消，冲突不会通过重试自动覆盖。默认正式 HR 配置只自动更新档案，目录变更单独配置授权。

当前通用能力及 12 模型/7 流程 V2 升级详见 [人事与工资](people-finance.md)、[验收](verification/people-finance-continuity/delivery.md)。V1–V41 已执行不可修改，下一迁移 V42。使用代码构建成功、短 API 压测或模板税表不等同生产薪税/容量签收。


## V45 营销配置与完整 CRM 审批

营销业务使用通用配置模型、流程、业务动作、门户和菜单，见 [营销协同](marketing-collaboration.md)。ModelEntryService/ModelReferenceService/ModelConstraints 通过现有 CRM 适配查询实时可见数据；月/季转换和归属投影供通用 RecordSources 聚合，保存或显式核对取数，不运行营销专用引擎。

CRM 提交在既有事务中存完整 source_snapshot、源版本、指纹、只读表单投影和附件关联，随后启动 Flowable；数据库触发器保护快照身份，旧运行保留原发布。新的映射配置由后台 CRM 管理维护，扩展字段不完整映射时拒绝提交，敏感来源要求等价目标字段授权。已审批原单商业字段锁定。

通用 SET_FIELDS 动作可显式配置 afterApprovalFields，最终实际差异也必须落在白名单，不能借派生/联动改写审批金额。授权附件映射只允许真正的附件来源字段、当前可读且目标可编辑，不使用全局文件绕过开关。所有操作保留实时授权、版本和审计。V1–V45 已执行不可修改；下一迁移 V46。金蝶、飞书和 Agent 继续未连接。


## V46 企业品牌配置

基础设置增加版本化品牌配置和静态图片资产，使用既有权限、配置锁和审计。公开端点只显示当前品牌信息，历史图标不可按任意资源 ID 公开读取；上传统一重绘 PNG。三端同用 favicon，员工助手徽标位置与菜单授权继续保留。详见 [企业品牌](branding.md)。V1–V46 不可修改，下一 V47。
