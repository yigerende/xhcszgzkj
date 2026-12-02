# V23 交付验收

日期：2026-10-23；环境为本项目本机独立 PostgreSQL 15432、Redis 16379、Java 后端 18080、三个 Vite 客户端。权限与审计保持启用，没有重置开发库。

## 已交付

1. 员工流程中心的我的已办，按本人实际办理决定分页展示，办理时只读快照与当前字段/意见/附件授权。
2. 新申请、运行表单、台账与已办中的审批图及节点人员，支持条件和并行；基础事项也有固定真实审批图。
3. 后台任意菜单可新增下级，支持多级树、整棵子树移动、PC/H5 导航、祖先授权与无环校验。
4. 数据列表统一数据库分页：10／50／100／1000，默认 10，保留真实总数、筛选及稳定排序。范围与兼容接口见 [模块说明](../../workflow-center-and-pagination.md)。

## 实际通过的检查

| 检查 | 结果及证据 |
|---|---|
| 最终后端构建 | BUILD SUCCESS，10 个 JUnit 测试通过 |
| 最终前端构建 | TypeScript 与 portal/admin/mobile 三端生产构建通过；仍有既有大包体积警告 |
| V23 主验收 | 48 项：[acceptance.json](acceptance.json)，分页四种大小/非法参数/第二页去重、六层菜单及循环/撤权、实际候选人/分支、已办与附件权限、审计 |
| 补充接口 | 31 项：[supplement.json](supplement.json)，基础流程图及审计、本人接口任务分页与归属、其他管理分页计划、实际返回条数 |
| 预览边界回归 | 10 项：[preview-edges.json](preview-edges.json)，保留已存只读值、不能伪造只读/隐藏字段、外人记录不可访问、无流程副作用、未填条件待确定、跳过分支人员可预览 |
| 原流程回归 | 113 项：[flows/acceptance.json](../flows/acceptance.json)，含审批/退回/重提、版本与权限、审计失败回滚 |
| 原节点配置回归 | 82 项：[node-configuration/acceptance.json](../node-configuration/acceptance.json)，含意见可见范围、并行同节点隐私、节点赋值与事务 |
| 原菜单移动回归 | 59 项：[menu-move-acceptance.json](../menu-move-acceptance.json)，含完整快照冲突、跨层级授权、审计故障整批回滚、原布局恢复 |
| 浏览器功能 | 12 项：[browser.json](browser.json)，真实第二页与四档请求/行数，PC 已办只读，发起预览，390px H5 无整体溢出，六级入口与新增下级 |
| 实际鼠标拖动 | [drag.json](drag.json)：把一个子菜单拖入另一个子菜单形成第三级，读取数据库接口确认父级持久化 |

脚本：`tests/workflow_center_acceptance.py`、`tests/workflow_preview_edges.py`、`tests/workflow_center_browser.py`、`tests/workflow_nested_drag.py`。浏览器使用 agent-browser；1366×768、1920×1080 与 390×844。验收使用带标签的测试流程和业务记录；临时菜单已删除，临时共享授权已恢复，流程及审计证据保留。

最后一次预览边界修复后，后端/三端重新构建成功，定向 API 回归通过；浏览器另行打开含隐藏/只读字段的申请表单，展开后实际显示待确定分支与人员。服务已用 `scripts/dev.py` 重启，三个前端、后端健康、PostgreSQL 和 Redis 均正常。

## 页面证据

- [PC 已办列表](handled-pc.png)、[PC 审批图](route-preview-pc.png)、[1920px 审批图](route-preview-wide.png)
- [发起表单的审批预览](start-preview.png)、[最终构建的隐藏/只读字段预览](start-preview-final.png)
- [H5 已办](handled-mobile.png)、[H5 审批图](route-preview-mobile.png)
- [六级菜单管理](nested-menu-admin.png)、[员工六级入口](nested-portal.png)、[末级新增下级](add-submenu.png)、[实际拖入子菜单](nested-drag.png)
- [数据库第二页展示](models-page-two.png)

## 具体修正与边界

- 修复 PostgreSQL JSONB 存在性运算符被 JDBC 当作占位符导致的待办 500，改用 `jsonb_exists`。
- 修复条件字段为 null 时误判断默认分支；预览保留已保存记录的只读值，台账入口按申请节点可见字段构造请求。
- 修复分页初始定时加载重复请求、菜单移动后刷新、已办结果被流程总体状态掩盖、递归导航文字换行及流程分类激活样式。
- 已办快照上线前的旧决定只有历史摘要。转办是流转记录，暂不计入审批决定列表。办理时流程图是当时快照，不是后续最新流程的展示。
- 浏览器脚本曾因未先滚动到屏幕下方按钮以及浮点鼠标坐标导致操作未完成；改为显式滚入视野、整数坐标后通过，未将这些工具操作失败伪记成产品验证通过。
- 本轮未进行新的 50 人长时间负载测试，不能据功能通过宣称全系统容量达标；此前联动延迟未达标项仍保留在项目手册。H5 为桌面浏览器视口验证，飞书真机验收尚未完成。

已更新方案目录的项目总约束手册至 1.11、工程 AGENTS、README、菜单与流程说明以及 OpenAPI 契约；用户最新的多级菜单和统一分页要求覆盖早期两级约束。
