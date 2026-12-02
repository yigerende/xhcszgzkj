> 2026-11-17（v1.80）：流程管理显示绑定建模名称／准确版本，独立完整单据预览与隔离流程测试上线。测试使用独立内存 Flowable，不生成正式记录／待办／消息；外部动作、JS、数据联动不实际执行。见 [使用说明](../方案/流程测试与真实单据预览-使用说明.md) 与 [验收记录](docs/verification/flow-test-workbench-20261117/delivery.md)。

## 客户权限、业务审批与部门配置（2026-11-20）

总手册 v1.87。CRM 权限覆盖业务对象、数据范围、字段、交接及协作。6 类交易审批从来源单据启动，正式营销主管由用户在后台指定。工作台、任务依赖、工资核对与通讯录继续使用后台配置。V1–V66 已执行，新增迁移从 V67 开始。[配置与本地验收](docs/verification/system-ux-optimization-20261119/delivery.md)

> 2026-11-17（总手册 v1.78，无新迁移）：申请/归档节点操作组可配，默认所有人/发起人；通用表单新增10套可预览、一键替换的样式模板，PC与手机共用同一套。见[模板库说明](../方案/表单样式模板库-配置使用说明.md)、[模板验收](docs/verification/form-style-library-20261117/delivery.md)与[操作组验收](docs/verification/flow-terminal-groups-20261117/delivery.md)。

> 2026-11-17（V55–V56）：流程高级设置统一功能管理、联动、子流程与流程转数据；操作人逐条处理方式／条件／批次，整流程撤回与逐节点查看前／查看后收回独立执行。主子流程独立办理，转换支持插入／更新／批量／插入并更新及字段映射。见[配置使用说明](../方案/流程高级设置-子流程与流程转数据使用说明.md)和[本轮验证](docs/verification/flow-operator-reclaim-20261117/delivery.md)。总约束手册 v1.77，旧正文中的“只有首次撤回／未支持子流程”为历史状态。

> 2026-11-16（V53–V54）：建模、台账、流程配置职责已独立。基础表单在建模管理，列表/统计/页签/按钮在台账管理，节点/动作/发起绑定在流程管理；均引用同一模型与数据权限。修复了模型升级后原发布流程无法发起的问题，研发立项归档建账已验证。48 个迁入草稿仍需完成审批来源及字段等核对，不能当作已启用。详情见 [职责拆分记录](docs/engine-workbench-20261116-progress.md) 与 [使用说明](../方案/建模台账流程-职责拆分与使用说明.md)。

> 2026-11-10（v1.71）：公司门户V20经后台配置改为420px轮播＋右侧快捷操作、公共资讯与资源、可切换年份大事记；移除个人待办/日程列表。其他13门户保持。见 [配置说明及官方参考](../方案/公司门户-公共内容与配置说明.md)。

> 2026-11-10（总手册 v1.70）：公司门户四图轮播、真实历程、独立手机布局、本人营销与五端主题已完成；用户否决的全局视觉改版已恢复，仅更新轮播三个控制按钮。勿重启已禁用的 refined 安装脚本。见 [配置使用说明](../方案/公司门户轮播与个人经营工作台-配置使用说明.md) 与 [验收记录](docs/verification/flow-density-research/delivery.md)。保留 v1.69 研发归档建账及模型页签。

> 2026-11-10（v1.67）：发起申请按完整分类展示、后台分页，分类内流程独立分页；迁入48条草稿按11业务分类向有权人员提供只读表单/流程图预览，正式发布保护保持。PC新标签、H5完整单据。见 [分类目录验收](docs/verification/flow-category-preview/delivery.md)。

> 2026-11-10：旧 OA 今年创建过的48种业务流程已迁入后台，48表单/1664字段/265节点/242连线；流程保持待关联草稿，原业务配置保留，旧OA全程只读。见 [清单与使用说明](../方案/旧OA在用流程迁移-清单与使用说明.md) 和 [验证边界](docs/verification/oa-workflows-20261110/delivery.md)。

> 2026-11-10：流程发起/详情改为独立完整单据，共享表单、流程图、审批记录、流程状态四页签；选择弹框整行可选。企业通讯录通过后台配置改为组织树与人员查询页面。V47 查看回执已执行，下一 V48。见 [本批交付与边界](docs/verification/workflow-document/delivery.md)，总手册 v1.59。

> 2026-11-02：后台「Agent 管理」顶部新增「部门赋能目标」，新窗口打开 [岗位赋能与专家创建手册](../方案/芯华超Agent-全部门岗位赋能目标与验收方案.html)。11 类部门职责、47 个岗位目标和专家创建模板，支持搜索、复制、TXT/JSON 下载及打印。结合方案目录与「Agent专家理解」会话，区分指令、Skill、工具/MCP、流程、知识与记忆。本次是文档及入口交付，未接真实 Agent、未发布专家，也未更改业务配置与数据。

> 2026-10-30：人事管理新增配置式绩效管理：16模型、8流程、8动作、岗位目标模板及领导绩效门户。使用 [绩效指南](../方案/人事绩效管理-配置与使用说明.md)，实现与边界见 [模块说明](docs/performance-management.md)。

> 2026-10-30（总手册 v1.55）：独立助手 PC :15179/assistant、H5 :15180/m/assistant 已落地，PC/H5 顶部动态 X、后台配置草稿和下载中心已做。用户确认自有 Vue 前端 + Hermes 能力，安装包后做；真实任务、设备控制、配置持久化尚未接入。见[前端说明](../方案/芯华超助手-前端使用与运行说明.md)与[完整方案](../方案/芯华超Agent-云端与员工电脑完整建设方案.html)。以下旧“仅原型 / AI 最后做”不覆盖本批已授权前端范围。

> 2026-10-30：手机改为顶部应用目录；后台新增 [移动端预览](http://127.0.0.1:15174/mobile-preview)，可操作真实 H5。通用手机卡片配置、列表返回、附件保存、全页审批与消息跳转已增强。见 [使用说明](../方案/手机端办事与后台移动预览使用说明.md) 和 [本批验收](docs/verification/mobile-business/delivery.md)。正式门户/研发配置及 33 个演示对象保留；本批无迁移，下一 V47，总手册 v1.52。

> 2026-10-29：全部门户通过后台配置优化内容主次，员工先待办、研发先任务、CEO 先指标与风险；统一顶部及权限保持，门户切换旧版闪屏已修复。见 [内容排版与验收](docs/verification/portal-focus/delivery.md) 和 [配置指南](../方案/门户内容排版优化与配置指南.md)。

> 2026-10-29 最新：全部 12 门户通过配置优化，顶部按确认截图统一标准蓝色；CEO 授权入口已在首页明显展示，新增可配置图表。见 [当前交付](docs/verification/all-portals/delivery.md) 和 [使用说明](../方案/全部门户优化与CEO驾驶舱配置说明.md)，总手册 v1.49。下方“其他门户未改”为旧批次历史。

> 2026-10-29 门户修正：只配置并发布目标门户，能力不足增强可视化通用引擎，局部图标不能修改全局菜单。员工门户当前 V4，其他 11 个门户配置/发布未变。见 [修正说明](docs/verification/portal-configuration-correction/delivery.md)，总约束手册 v1.48。

> 2026-10-29：员工门户已改为后台可配置的现代工作台，提供带明确标记的 2026-10-30 演示基础资料（用户要求保留，不自动清理）。见 [改版与验收](docs/verification/employee-portal-redesign/delivery.md) 和 [演示指南](../方案/员工门户改版与2026-10-30演示指南.md)。保留权限、审计、默认本人范围与真实后端分页，未连接外部系统。

> 2026-10-29：后台「基础设置 → 企业品牌与图标」可配置助手名称/标识/图片/动效与三端浏览器标签图标，默认芯华超 XHC 方案；顶部顺序已按用户确认保存。见 [使用说明](../方案/企业品牌图标与菜单排序使用说明.md) 与 [实现边界](docs/branding.md)。V46 已执行，下一 V47；总手册 v1.45。

> 2026-10-29 最新：营销协同工作台、客户需求到研发、送样/检验/寄送/反馈/改版闭环、个人/部门月季目标已通过后台配置安装；CRM 交易审批升级完整产品/税折扣/附件快照。9 模型、3 协同流程、15 类动作、2 门户，详见 [模块说明](docs/marketing-collaboration.md)、[使用说明](../方案/营销协同-工作台送样与销售目标使用说明.md) 与 [验收](docs/verification/marketing/delivery.md)。本批覆盖下文历史营销待办；V1–V45 不可修改，下一 V46，总手册 v1.44。金蝶仍未连接。

> 2026-10-29：采购仓库批次增加可配置来源前置、分批累计防超额、来源带值、确认锁定和业务预警；32 模型/15 流程/44 类动作已受控升级。金蝶云星空仍未连接。见 [实现说明](docs/supply-operations.md) 与 [验收证据](docs/verification/supply-operations/delivery.md)。V1–V44 已执行，下一 V45；总约束手册 v1.41。

> 2026-10-29：建模引擎新增可配置顶部卡片及 PC/H5 独立行数/自适应宽度；列表字段可选点击打开本条详情，列表/详情共用统一字段权限；扫码经后台配置并接入字段联动。真实保存发布、移动照片识别、权限/导出/统计验证见 [本批验收](docs/verification/scan-metrics/delivery.md)，[操作说明](../方案/建模台账-统计卡片扫码与统一字段权限使用说明.md)。V42 已执行，下一 V43；金蝶云星空实际对接仍未实施，采购/营销整批待办见进度文档。

> **永久开发原则（v1.40）：业务统一通过后台菜单、门户、权限、流程与建模配置搭建；能力或效果不足先增强通用引擎，不写专属业务特例。用户明确的特殊要求方可例外。** 见 [总手册 §2.0](../方案/项目总约束手册.md)。

员工流程中心与模板布局已更新（2026-10-29）：发起申请仅分类卡片，待办/已办按后台分类树筛选；PC 点击流程名称新窗口申请，H5 完整页面导航。具体申请页去掉业务/基础事项切换与返回目录按钮。建模及节点模板支持 PC/手机独立设置对称留白，手机沿用 PC 列数、占列与排列。见 [使用与验收](docs/verification/inbox-categories-spacing/delivery.md)。

人事与财务连续核算配置已升级（2026-10-29，V41）：25 个正式模型、13 个流程；新增整月标准取数、跨月累计、补发追扣、批次汇总关账，以及审批后按日期更新档案。流程节点表单已改善左右留白并做真实浏览器检查。仍由通用菜单/流程/建模/权限/门户搭建。详见 [实现说明](docs/people-finance.md)、[使用步骤](../方案/人事与工资连续核算-使用与验收说明.md) 和 [本批验收](docs/verification/people-finance-continuity/delivery.md)。外部系统、公司生产薪税政策、年中迁入/分段计薪及生产容量仍有明确边界。测试后清理业务夹具，正式页面不留演示工资。

> 2026-10-28（V39）：历史测试流程、测试模型、台账记录及关联入口已清理；测试结束不得保留验收样例，详见 [清理规则与回执](docs/test-data-cleanup.md)。正式研发配置保留。该记录为当时的清理批次；人事/工资最新状态见本文首段。

> 2026-10-27（V38）：研发管理已通过后台建模、流程、动作、菜单、权限及门户配置安装运行，没有研发专属业务代码。包含一主多任务、立项分派、工时确认、交付/返工、看板/排期及底部全局项目管理；所有人先进入员工门户，再切换有权研发门户。飞书考勤、HR 工资和金蝶仍待接入。见 [配置引擎](docs/configured-workspaces.md)、[使用说明](../方案/研发管理-后台配置与使用说明.md) 和 [本批验收与性能边界](docs/verification/configured-workspaces/delivery.md)。

> 2026-10-23：新增真实[文档中心](docs/document-center.md)（分类、版本、发布、范围、预览、收藏、回收站、业务关联，PC/H5）和[集成同步计划](docs/integration-sync.md)（映射、调度、去重、重试与尝试日志）。后台文档管理可挂载到员工菜单，管理页增至 19 项。V33 优化精确审计计数；最新容量结论以本批实测报告为准。当时未纳入本批的营销管理、人事与培训、研发项目管理，现在按 2026-10-27 用户纠正继续推进，AI 放最后。

> 2026-10-23：CEO 经营驾驶舱已改为 6 页签、32 个配置组件；后台增加 6 类分析组件和 33 个指标模板，支持 CRM/已发布建模台账、真实聚合和权限。详见 [配置说明](docs/executive-dashboard.md) 与 [验收](docs/verification/executive-dashboard/delivery.md)。未接入财务/采购/库存/薪酬等来源保持待接入。

> 2026-10-23：流程监控与真实干预、18 项后台管理页授权挂载已接入；新增 V31 节点表单历史及 PC 独立流程窗口。使用与边界见 [流程监控](docs/workflow-monitoring.md)、[管理页挂载](docs/management-page-mounts.md)、[表单追溯](docs/workflow-form-history.md)。实际验收以各模块交付记录为准。

# 芯华超 · 企业协同平台

> 2026-10-27（V34–V37）：文档中心增加 **Tiptap 原生云文档 + ONLYOFFICE Word/Excel/PPT 在线编辑**，包含协作自动保存、评论、不可变版本、发布与恢复、图片/表格、PC/H5、实时权限和审计。入口仍为员工/后台「文档中心」。ONLYOFFICE 已在本地真实运行；Office 手机端为在线查看。详见 [使用说明](docs/document-center.md)、[运行部署](docs/cloud-document-operations.md)、[本批验收](docs/verification/cloud-documents/delivery.md) 和 [50 人持续测量](docs/verification/performance/cloud-documents-report.md)。文档中心交付后继续营销管理（业务员）、人事管理（HR，含培训）、研发项目管理等实际业务功能；知识库、AI 助手、专家技能及 Agent 底层接入放最后，见[手册 2.1](../方案/项目总约束手册.md)。


> 2026-10-23 更新：流程运营新增真实[流程监控与干预](docs/workflow-monitoring.md)；后台管理功能可[挂载到员工自定义菜单](docs/management-page-mounts.md)，按菜单及功能授权给非 ADMIN 用户使用。下文早期“全部管理接口必须 ADMIN”的描述以此次有界授权入口为准。独立后台、领域权限、数据范围与审计继续保留。

> V29（2026-10-23）：员工、营销、研发、运营、CEO 全公司驾驶舱已作为正式配置发布；后台门户分类树、先选分类新建、调整归属、PC/H5 授权切换及幂等预置。CEO 先读授权 CRM，其他权威指标待接入。见 [使用说明](docs/portal-presets.md) 与 [验收](docs/verification/portal-presets/delivery.md)。

> V28（2026-10-23）：可配置门户、公告、日程、消息增强与流程运营已接真实后端，PC/H5 同步；门户按用户追加要求支持多页签、自由列数/拖拽尺寸、图文/台账/CRM 数据组件和独立范围。见 [协同模块说明](docs/collaboration-workspace.md)、[泛微门户参考](../方案/门户配置-泛微参考与本系统实现.md) 与 [本批验收](docs/verification/collaboration/delivery.md)。50 人短测不等于完整容量签收。

> V27（2026-10-23）：建模／流程采用左侧多级分类树，菜单按目录独立分页；路由一次实时鉴权、设计器按需加载、CRM 并行读取。使用与实测见 [目录树与导航修复](docs/verification/navigation-tree/delivery.md)。

> V26（2026-10-23）：建模／流程独立分类、必选校验与调整归属已接入。后台菜单支持按目录查看全部后代，CRM 优化即时筛选、详情加载反馈与按需关联查询。见 [分类说明](docs/engine-categories.md)。

> CRM（V24–V25，2026-10-23）：20 个可挂载页面、17 类业务对象、独立管理配置和 H5 已接真实接口；客户公海、报价到合同订单、审批与回款链路、审计及统一分页见 [实施说明](docs/crm-implementation.md) 与 [验收](docs/verification/crm/delivery.md)。员工 PC 侧栏按最新确认模板展开为 190px。高级 CRM 规则和外部集成边界详见实施说明；不把本次短测当作完整容量签收。

> V23（2026-10-23）：员工「我的已办」、审批路径与节点人员预览、任意层级菜单及统一后端分页（10／50／100／1000，默认 10）。PC/H5 共用授权与审计。见 [功能说明](docs/workflow-center-and-pagination.md) 和 [本批验收](docs/verification/workflow-center/delivery.md)。

> V22（2026-10-23）：后台高德配置、服务端坐标转换与地址解析已接通，PC/H5 定位自动填地址并保存；Key 加密且不回显。见 [地图与定位地址](docs/map-address.md) 与 [验收](docs/verification/map-address/delivery.md)。

> V21 更新：节点信息直达操作人/前后赋值与接口/签字意见；节点模板右键字段权限和直接插入 JS 代码块；字段联动分步骤配置。见 [节点配置说明](docs/node-configuration.md) 与 [验收记录](docs/verification/node-configuration/delivery.md)。

> 2026-10-22 节点编排与通用联动：申请/审批/归档节点信息、五类插入项与拖拽、真实条件/并行路径、每节点独立可视化模板、自由配置跨台账带出（含附件）和定位已接入。使用与边界见 [节点编排与数据联动](docs/workflow-routing-and-data-links.md)，验收见 [本批报告](docs/verification/routing-linkage/delivery.md)。

> 2026-10-22 引擎增强：动态审批来源、真实会签/依次审批、节点独立模板与条件联动、隔离 JavaScript 生命周期、浏览框字段带出、业务按钮、节点前后动作、版本化连接器与可靠任务已进入实际工程。使用入口、约束和验证见 [引擎增强说明](docs/engine-enhancement.md) 与 [实施进度](docs/engine-enhancement-progress.md)。下文早期“仅内置动作/不支持会签/未开放脚本”等描述以这份最新说明为准。

> 开发与跨会话交接先读 [项目总约束手册](../方案/项目总约束手册.md)。它统一规定整个项目的产品方向、技术架构、企业视觉、50 人活跃并发、权限与审计、流程建模、Agent 及集成边界。50 人完整长测及修复后定向复测已有 [实测报告](docs/verification/performance/report.md)，旧报告仅代表其测量版本；引擎增强混合短测见 [引擎验收](docs/verification/engine-enhancement/delivery.md)，V20 联动的最新集中访问与功能验证见 [本批验收](docs/verification/routing-linkage/delivery.md)。集中联动延迟仍未达到目标，不能宣称全面达标。

这是在 `xhc-platform` 同名目录重建的全新开发项目。原有 `xhc-platform` 工程已完整删除；独立搭建并验证过的 Java / Vue 技术底座已统一移入当前目录，前后台按已确认的 HTML 原型重新实现。没有复制旧项目源码，也没有接入泛微、金蝶或现有 Agent 服务。当前交付是可运行的基础工程 v0.1.0。

## 业务单据与审批增强（V12）

- 自定义浏览框管理：引用其他已发布建模台账，设置显示/查询列和固定条件，表单支持单选、多选及明细内选择。
- 表单新增人员、部门、附件、分组、明细、乘法/明细合计；台账支持列配置、筛选排序、CSV 导出、数据范围与字段可见/只读权限。
- 员工可直接填单发起、暂存草稿、拒绝终结、受控撤回、转办、抄送，PC/H5 共用真实审批状态与历史。
- 员工消息中心；独立后台管理通知规则、投递记录、重试和工作通知。当前渠道是站内消息，飞书未接通。
- 销售订单、研发申请、采购申请及来源示例曾用于验收，已于 2026-10-28 按用户要求清理，不再提供“业务示例”菜单。
- 使用与验收：[业务增强交付记录](docs/business-enhancement-progress.md)、[建模](docs/model-engine.md)、[流程](docs/workflow-engine.md)、[消息](docs/message-center.md)。
- 用户追加的动态选人、独立节点模板、联动与模板 JS 需求见 [泛微对照与增强设计](../方案/流程与建模引擎-泛微对照与增强设计.md)；已按 [引擎增强说明](docs/engine-enhancement.md) 落地；历史设计稿中的基线描述不代表现状。

## 建模与流程更新（2026-10-22）

- 建模表单支持自定义每行列数（输入 1–40）与字段拖动调宽，PC/手机台账与审批共用发布列数、占列及排列，左右留白分端配置，超宽表单局部滚动；旧记录布局不变。

- 字段组件可拖到表单指定位置，点击插入选中字段后；发布模型可通过“挂到菜单”直接生成独立台账入口，PC 和移动共用真实 CRUD、权限、归属与审计。
- 菜单新增“网页链接”，支持受校验的 HTTP/HTTPS 和已登记站内页面；外链新窗口打开，不执行任意脚本或 iframe。
- 流程发布可选“新版本”或“原版本修订”。新版本不改变旧实例；原版本预检后迁移所选版本的未完成实例，刷新候选人与字段权限、使用新后续路径，保留已办历史。删除当前节点或改变已经过的结构会阻止直接修订。
- 说明：[docs/studio-and-workflow-revisions.md](docs/studio-and-workflow-revisions.md)；[本轮验收与截图](docs/verification/studio/delivery.md)。下方一期快照的固定版本限制由该说明更新；性能以本轮实测报告的范围及限制为准。

## 本机访问

| 服务 | 地址 |
|---|---|
| 员工门户 | http://127.0.0.1:5173 |
| 移动门户 | http://127.0.0.1:15175/m/ |
| 独立电脑助手 | http://127.0.0.1:15179/assistant |
| 独立手机助手 | http://127.0.0.1:15180/m/assistant |
| 独立管理后台 | http://127.0.0.1:15174 |
| 后端健康检查 | http://127.0.0.1:18080/actuator/health |
| API 文档 | http://127.0.0.1:18080/api/docs （需管理员登录） |

本机测试管理员账号/密码为 **admin / admin**，电脑门户、移动门户和后台共用。其他测试凭据见 [.local/开发环境访问说明.md](.local/开发环境访问说明.md)。所有开发服务仅监听本机地址。

```text
python scripts/dev.py start           # 启动 PostgreSQL、项目 Redis、后端、五个前端
python scripts/dev.py status          # 查看运行状态
python scripts/dev.py stop            # 只停止此项目管理的进程和数据库
```

也可以双击 `start.cmd` / `stop.cmd`。首次启动约需 10–20 秒，`start` 输出的是启动调度结果，是否可用以 `status` 和健康检查为准。关掉终端不会停止服务；重启电脑后需要再次启动。

三个前端共享同一套登录身份与 Cookie。同一浏览器需要同时体验员工与管理员时，请分别使用普通窗口和无痕窗口。移动门户地址当前只供本机浏览器预览，尚未部署到手机可访问的环境，也未接入飞书。

## 技术基线

| 层 | 实际采用 |
|---|---|
| 前端 | Vue 3.5.44、TypeScript 5.9.3、Vite 8.3.4、Element Plus 2.14.7、Pinia 3、Vue Router 4 |
| 移动端 | 独立 Vue H5 应用、Vant 4.10.2；共用账号、菜单权限、业务接口和审计 |
| 表单 | FormCreate Designer 3.5.0；Element Plus 渲染器 3.3.5 |
| 后端 | Java 21 / Temurin 21.0.12.1、Spring Boot 4.1.1 |
| 数据访问 | MyBatis Starter 4.0.1 + Spring JDBC；共享数据源和事务 |
| 身份 | Spring Security、BCrypt、Spring Session Redis、CSRF；每请求刷新权限与认证版本 |
| Redis | 本机独立 Memurai 4.1.2（Redis API 7.2.5），共享会话及登录限流，端口 16379 |
| 流程 | Flowable 8.0.0，嵌入同一 Java 应用 |
| 数据库 | PostgreSQL 18.3 独立开发实例；Flyway 业务迁移 |
| 构建 | 项目内 Node 24.22.0、Maven 3.9.11，前端 package-lock.json |
| Agent | Java `AgentRuntime` 适配接口，当前未连接运行时 |

实际版本与方案差异及原因见 [docs/architecture.md](docs/architecture.md)。这是模块化单体，三个前端独立构建，共用一个业务后端和数据库。

## 工程目录

```text
xhc-platform/
  apps/
    portal/                 员工门户，独立入口与构建产物
    admin/                  管理后台，独立入口与构建产物
    mobile/                 移动员工端，独立 H5 布局与构建，入口 /m/
  packages/shared/          统一样式、登录、API 客户端
  server/
    src/main/java/com/xinhuachao/platform/
      identity/             登录、初始化账号、当前权限刷新
      org/                  组织、人员、岗位与角色生命周期
      forms/                JSONB 表单草稿与乐观锁
      models/               建模、浏览框、字段与范围、附件及台账
      messages/             站内投递、收件箱、通知规则与工作通知
      workflow/             申请、Flowable 待办与审批
      audit/                安全链采集、事务审计、审计中心、界面报告
      agent/                执行底层适配边界
      platform/             管理概览、角色、人员查询
      common/               统一错误处理
    src/main/resources/
      db/migration/         Flyway 业务表与会话表
      processes/            版本化 BPMN 文件
  scripts/                  工具安装、构建、启停
  tests/                    真实 HTTP / 数据库 / 浏览器验证
  deploy/                   Docker / Nginx 开发部署模板
  docs/                     架构、运行说明、验证记录
  .tools/                   项目专属 Java、Node、Maven（不进 Git）
  .local/                   数据库、凭据、日志、进程状态（不进 Git）
```

## 已经可以操作

- 登录员工门户和独立后台，退出后会话失效。
- 后台维护组织树：新增分部/部门、编辑名称、调整上级、停启；岗位新增、编辑、调整所属组织、停启。
- 新增员工、编辑姓名/组织/角色/岗位/安全等级、重置密码、启停账号；停用前检查未办任务及审批中申请，未完成时阻止停用。
- 角色新增、重命名、用途说明与停启；停用保留成员及授权规则，当前角色/岗位状态参与实时权限计算。
- 按部门、分部、所有人、指定员工、角色、岗位配置真实菜单/功能授权，结合 0–100 安全等级区间与父子菜单校验；维护人员等级/组织/现有角色/岗位并预览实际权限。
- 后台拖拽设计表单、预览、保存和重新加载草稿；版本冲突返回 409。
- 员工提交基础申请 → 管理员处理待办 → 员工查询通过或拒绝结果。
- 后台 `/workflows` 配置业务审批流程：绑定已发布模型版本，维护顺序节点、用户/角色/岗位/部门审批人、数字条件、节点字段权限和平台内置动作；保存、校验、发布后可在台账发起审批。
- 业务台账流程使用嵌入式 Flowable BPMN；退回修改、按原版本重新提交、节点推进、完成状态和业务审计共用事务，电脑与手机员工端处理同一审批任务。
- 手机界面独立呈现登录、工作门户、授权应用入口、基础申请、待办审批及历史记录；审批增加确认，离开未提交申请有提示。电脑/移动端操作同一份业务数据，沿用现有审计。
- 后端限制员工访问后台、审批人访问待办和本人申请数据。
- 账号停用、密码重置对已登录会话的下一次请求生效；重新启用不能恢复旧会话。调岗、角色/岗位状态变化和权限撤销按下一次请求重新计算。
- 登录会话及限流使用 Redis，可跨后端共享登录与退出；Redis 不可用时拦截相关请求并尽可能在 PostgreSQL 留痕，恢复后自动重连。
- 登录/退出、访问查询、失败/越权、组织新增、表单保存、流程提交和审批接入服务端审计；业务成功记录与业务事务一起提交。
- 独立审计中心支持时间/分类/账号/组织/结果/来源/关键词筛选、分页、详情、字段差异和关联历史；员工可查本人有权访问申请的业务历史。
- 界面导航、点击、输入调整、预览与取消补充前端报告，不收集输入值；同步失败有提示及重试。
- 重启后保留数据，初始化账号和流程部署不重复创建。
- 员工门户、独立后台和业务助手复用确认原型的配色、导航、图标与布局；入口搜索、申请筛选可操作。
- 门户配置已保存到 PostgreSQL，支持自由布局、内容来源、适用范围、草稿发布及历史恢复；操作详见 docs/collaboration-workspace.md。

## 当前边界

这是开始业务开发的底座，不是已经完成的企业管理系统。

- 全员操作留痕是后续模块的强制要求。已完成现有功能的审计基础一期，范围及实测结果见 [docs/audit-implementation.md](docs/audit-implementation.md)。归档/导出、可靠备用通道、数据库角色分离、Agent 委托审计与部门级审计数据范围仍待实施。浏览器关闭、断网及被拦截的纯前端事件不能保证送达；没有录屏或键盘监控。
- 组织、人员、岗位和角色基础管理已落地，见 [docs/directory-management.md](docs/directory-management.md)。停用替代物理删除，历史保留；离职任务转交、首次登录强制改密、批量导入/导出尚未实现。测试环境允许短密码，生产密码策略另行实施。
- 建模与表单一期已接通：`/models` 配置受控字段、布局、草稿及发布版本，电脑 `/records` 和手机 `/m/records` 按当前授权维护台账。每模型单独授权、数据校验、乐观锁、请求幂等和审计已接入，详见 [docs/model-engine.md](docs/model-engine.md)。独立 FormCreate `/forms` 仍为草稿设计器，其上传/脚本/远程组件不直接发布。
- 流程引擎一期已接入业务台账：配置及版本规则见 [docs/workflow-engine.md](docs/workflow-engine.md)，验收结果见 [docs/verification/flows/delivery.md](docs/verification/flows/delivery.md)。
- 可配置台账流程已扩展多人审批、条件/并行、退回/拒绝/撤回/转办/抄送、节点独立模板、受控脚本和接口任务；V28 增加催办、节点时限督办和审批委托。新版本保留旧实例，原版本修订经预检迁移兼容的未完成实例；任意 BPMN、自动超时审批/转交未提供。旧基础申请保留 `foundationApproval`。
- V12 已有模型数据范围与字段权限，管理员不绕过。审批委托已按 V28 实现；项目/仓库专属策略、多租户隔离及通用业务委托授权仍未实现。
- 员工门户读取当前人员匹配的已发布模板，后台可配置页面/组件/来源/范围。顶部和左侧导航按真实授权动态展示；后台支持菜单树查询/搜索、新增、编辑、排序、移动、绑定页面和逻辑删除，并保留六类授权与等级规则。新栏目可绑定“栏目首页”、已发布模型台账或受校验网页链接；非模型的专业业务功能仍需代码注册。说明见 [docs/menu-management.md](docs/menu-management.md)。
- 组织范围与安全等级授权见 [docs/access-control.md](docs/access-control.md)。运行时使用 access_resource/access_rule，旧 role_permission 仅保留为迁移历史。部门授权选择使用者，不自动授予部门全部单据数据。
- 公告、日程已接真实接口；项目、知识中心与尚未建设的业务应用保持明确空状态。
- Agent 为明确的未连接状态；Hermes、专家/技能授权、模型与知识库、ERP/飞书接入均待建设。
- 飞书接入范围已确认：工作台打开移动门户、身份关联、应用机器人通知，以及本系统向飞书同步组织/人员。本系统是组织主源，权限与安全等级不由飞书决定；目前为待接入说明，实施设计见 [docs/feishu-integration.md](docs/feishu-integration.md)。
- 移动端基础一期已建成，范围与扩展约束见 [docs/mobile-architecture.md](docs/mobile-architecture.md)。V12 受控动态字段、业务审批与消息已接入独立 H5；销售/采购为可配置示例，扫码上传、完整 ERP 业务、知识与 Agent 尚未接入；飞书自建应用可分别配置电脑/移动主页，先使用本系统登录，免登、通知和目录同步分别接入。
- 当前表单设计器与 Element Plus 存在构建包较大的提示；管理路由已懒加载，后续再做组件按需引入。

## 重建开发环境

本机已有 Python 3.11 和 PostgreSQL 18 程序。`bootstrap.py` 将下载校验过的 Java/Node/Maven 到 `.tools`，不修改系统 PATH、旧 Java 或现有 PostgreSQL 服务。

```text
python -m pip install -r requirements-dev.txt
python scripts/bootstrap.py
python scripts/dev.py npm-install
python scripts/dev.py build
python scripts/write_access.py
python scripts/dev.py start
```

Redis 首次接入后需要重新登录。运行说明见 [docs/redis-implementation.md](docs/redis-implementation.md)。本机 Memurai Developer 仅用于开发，运行满 10 天会自动停止，可通过项目脚本正常重启；生产使用受支持的 Linux Redis 或适当授权的服务。

其他 Windows 机器需安装 Memurai（或设置 `XHC_REDIS_EXECUTABLE` 指向其程序），以及 PostgreSQL 18 程序，或设置 `XHC_PG_BIN` 指向其 bin 目录。开发数据由项目自己初始化，端口为 `15432`，与本机原有 `5432` 实例分离。

正常重装前端依赖建议使用项目内 Node 执行 `npm ci`。`resolve_frontend.py` 仅用于本次初始版本选择，不要在日常构建中执行。

后端代码修改后先停止服务、重新构建再启动；前端 Vite 支持热更新。`.local/postgres-data` 是实际数据，不能删除后期待自动恢复。

## 验证

```text
python tests/model_layout_acceptance.py # 列数/字段宽度校验、旧版兼容、发布/台账/审批布局与审计
python tests/studio_acceptance.py # 台账菜单权限、链接校验、流程修订/迁移及审计回滚；仅隔离本机库
python tests/model_acceptance.py # 模型发布、记录归属、旧版本、幂等并发及审计回滚；仅本机隔离库
python tests/flow_acceptance.py # Flowable BPMN、条件/节点权限/退回重提、实时撤权、并发与审计回滚；仅本机隔离库
python tests/flow_edge_acceptance.py # 流程表达式拒绝、发布回滚、审批人解析与撤权边界；仅本机隔离库
python tests/smoke.py          # 34 项真实接口验证，会创建带 SMOKE 标签的测试记录
python tests/browser.py        # 浏览器验证及截图，需要 Playwright Chromium
python tests/mobile_browser.py # 手机提交/审批、电脑共享数据、权限拦截及审计；运行前补齐 finally 清理，不保留验收申请
python tests/directory_acceptance.py # 组织人员岗位角色生命周期、会话撤销、未办拦截、并发和审计回滚
python tests/directory_browser.py # 后台真实新增/编辑/改密/停启和布局验收；保留停用的 UI 标签夹具
python tests/audit.py          # 本机隔离库审计验收、临时故障注入，finally 清理
python tests/audit_browser.py  # 审计中心、申请历史和前端报告的浏览器验收
python tests/redis_acceptance.py # 双后端共享会话、撤销、限流及 Redis 故障恢复；仅本机隔离库
python tests/access_acceptance.py # 六类对象、等级、父子菜单、原会话撤权、并发及审计回滚
python tests/menu_acceptance.py # 菜单 CRUD、换绑、删除、并发及审计回滚
python tests/menu_browser.py    # 后台菜单操作与员工动态栏目页的浏览器验收
python tests/menu_move_acceptance.py # 菜单拖动排序、跨层级、权限、并发和事务审计回滚
python tests/menu_move_browser.py # 实际鼠标拖动、前台升降级入口、键盘与移动端验收
python tests/access_browser.py    # 后台真实授权编辑、人员等级、员工导航差异及移动端
python tests/revocation.py     # 在独立开发库临时停用账号/撤销权限，finally 恢复
python tests/persistence.py    # 在 smoke 后停止再启动服务，再验证持久化
```

结果位于 `docs/verification/`。测试记录保留以供核对，不会静默清空数据库。Maven 构建当前仅验证编译与打包；业务验证由上述真实 PostgreSQL/HTTP 测试完成，没有用 H2 替代。

本次同名重建与原型对齐的验收结果见 [docs/verification/rebuild.md](docs/verification/rebuild.md)。

Docker 文件是 Linux 开发/测试部署模板，本机没有 Docker，尚未实跑。正式部署还需要独立环境、TLS、身份接入、权限验收、数据库升级与备份恢复演练，不能直接把当前本地配置视为生产配置。
