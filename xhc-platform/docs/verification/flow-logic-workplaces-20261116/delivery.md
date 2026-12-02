# 流程统一联动、岗位门户与销售入口交付

日期：2026-11-16。员工 5173、后台 15174、H5 15175。以下只描述本轮本地交付，不代表生产部署或新的并发容量验收。

## 实际修改

- 流程设计器新增会话内撤销／重做，端点四边比例附着，结构化同节点调整、串行跨节点显式转换及单步撤销，条件／并行结构继续保护。
- FlowFormLogic 验证封闭的 rules/dataLinks；申请、保存、联动解析、审批、归档都按工作流统一规则执行。节点保留布局／权限／事件，旧发布缺省保持兼容。
- 门户后台凸显每组件权限，台账组件增加服务端 SELF 过滤；可见组件及页签过滤进一步校验领域与视图权限，拒绝通过备用接口绕过归属过滤。
- 七个部门门户经审计 API 发布员工工作台；按用户后续要求改成无内部页签的单页、卡片常用办理和单一待办模式。最终版本：研发 V22，营销／财务／人事／采购／仓库 V14，运营 V13。公司、CEO 等另外七个门户未改。
- 七个部门挂载菜单范围对齐门户范围，新增部门／岗位条件，不自动给真实人员分配业务角色。
- 销售统一到现有客户管理入口。原营销顶层停用；需求送样合并分类，业绩目标归并，原 ID／地址／真实数据／业务动作保留。仅透明目录授权调整，所有原叶子功能规则逐项核对未变化。
- HR_OPERATOR／HR_REVIEW 可通过员工端人事管理内的 management:notices 使用现有公告编辑器，独立后台仍为管理员维护。没有发布公告、发送消息或修改公告正文。
- 委外方案独立 HTML，离线支持三条路径切换、打印与手机阅读；只是业务方案，没有委外模块实施或金蝶调用。
- 父目录 AGENTS、项目 AGENTS、整个项目约束手册均更新到 v1.75。

## 验证结果

| 验证 | 证据 | 结果 |
|---|---|---|
| Java 单测与打包 | `.local/flow-workplaces-backend-final.log` | 64 项通过 |
| 五端类型检查／构建 | `.local/flow-workplaces-frontend-final.log` | 全部通过；保留既有体积警告 |
| 统一联动实际流转、画布、岗位组件、本人分页、撤权 | `checks.json` | 24 项通过 |
| 七门户部门菜单与 PC/H5、360/390px、无页签／卡片、后台权限入口 | `department-review-checks.json` | 47 项通过 |
| CRM 五种角色、非管理员 HR 公告与撤权 | `crm-hr-navigation-checks.json` | 13 项通过 |
| 结构化串行／并行与原编辑器回归 | `../ledger-flow-canvas-20261116/structured-checks.json` | 7 项通过 |
| 正式门户记录来源只读检查 | `department-source-checks.json` | 40 个记录组件端点返回成功 |
| 委外 HTML | `outsourcing-desktop.png`、`outsourcing-mobile.png` | 三条路径交互、离线打开、两端无页面横向溢出 |

浏览器最终截图等待数据请求结束；包含 pc-research／pc-finance、mobile-research／mobile-finance、admin-widget-permissions、workflow-designer、node-form-shared-logic、hr-announcement-entry。初次菜单调整期间的并行页面等待出现超时，最终在配置稳定后逐项重跑通过；公告页面测试使用实际标题“公告资讯管理”。不把这些过程中的失败当作通过证据。

测试临时模型、流程、14 条单据和运行实例按登记 ID 清理／归档，临时授权撤回、菜单删除、身份停用，审计及不可变历史保留。CRM／HR 入口复核没有写真实业务数据；公告写权限通过无效载荷返回 400 与撤权后 403 验证，没有产生测试公告。

## 配置与恢复边界

审计安装器：`configure_department_workplaces_20261116.py`、`configure_department_single_page_20261116.py`、`consolidate_crm_navigation_20261116.py`、`configure_hr_notice_entry_20261116.py`。前两个为先后配置批次，最新来源为 `configurations/department-workplaces-single-page-20261116.json`；最终发布回执为 `.local/department-portals-20261116/single-page-receipt.json` 的 compactPublished。历史版本不覆写。

配置基线、并发比较和回执只在 `.local`。禁止作为启动初始化重跑旧脚本；已有回执跳过已完成动作，发现不相符的版本应先复核管理员修改。恢复使用配置历史或经过复核的 API 修改，不能重置数据库／源码来覆盖其他业务。

无新迁移，V1–V54 保持不变；金蝶云星空／飞书真实连接仍未启用。用户要求的 50 人容量目标继续保留，此轮属于功能及权限回归，没有做新的生产负载验收。
