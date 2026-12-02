# 流程与建模引擎增强 · 本机交付验收

2026-10-22。V14–V19 已落入运行工程。本文区分功能回归、短时容量结果与未完成的生产签收；不将已知限制改写为全量泛微能力。

## 交付能力

18 类审批来源、或签/全部会签/依次审批、节点独立模板、布局与条件规则、17 类事件和 QuickJS 隔离脚本、浏览框带出、打印、业务按钮、节点前后动作、版本化连接器与可靠任务。后台 PC、员工 PC、独立 H5 已接真实 API。使用方式见 [工程说明](../../engine-enhancement.md) 和 [HTML 说明](../../../../方案/引擎增强落地与使用说明.html)。

## 构建与功能证据

- 最终 Java 构建与三端 TypeScript/Vite 构建通过。6 项 AccessPolicySnapshotTest 通过，覆盖请求隔离、共享锁后重读、配置事务内变化、嵌套锁与后台任务。
- 最终后端 15 组通过：access_acceptance、directory_acceptance、revocation、business_concurrency_acceptance、engine_participants_acceptance、engine_views_acceptance、engine_extensions_acceptance、engine_actions_acceptance、engine_mapping_acceptance、engine_deep_acceptance、studio_acceptance、flow_acceptance、flow_edge_acceptance、business_enhancement_acceptance、audit。详见 final-regressions.json。
- 六组引擎专项断言：participants 179、views 48、extensions 40、actions 135、mappings 56、deep-edges 51；均通过。
- 3 组生产构建浏览器回归通过：隔离脚本/工作台、按钮/连接器/打印/带出、快速编辑/明细结构/审批生命周期。具体数量与断言见 extensions-browser.json、studio-browser.json、deep-browser.json。
- 管理后台 1366/1920px、H5 390px 实际截图已检查；HTML 说明三个宽度、图片与锚点检查通过。测试名称与数据不是正式经营配置。

本轮发现并修复：只读计算结果误判；重提历史轮次混淆；结束事件失去授权；快速输入事件丢失；关闭详情被旧请求重开；明细删除与异步脚本行号争用；删除行响应对象无法传入 Worker。失败记录保留，修复后另有通过证据。

## 50 活跃身份短时测量

两次均为 50 个独立会话、60 秒预热 + 300 秒测量，真实 HTTP、PostgreSQL、Redis、Flowable、权限与审计开启。不是最终构建 30 分钟长测。首次额外预载 1 万台账 / 5 万历史决定 / 10 万审计；复测复用同一组夹具、保留新增历史，不删除数据。

前轮代码在单次业务请求内重复解析完整权限。优化只在一个 HTTP 请求内复用结果，获取共享业务锁后立即清空旧快照；配置变更请求始终重读，后台任务不复用。撤权排队、最后管理员保护与审计故障回滚重新通过，没有删除策略锁或关闭审计。

| 端点 | 优化前 P95 ms | 优化后 P95 ms | 初始目标 ms | 本次短测 |
|---|---:|---:|---:|---|
| list | 2969.0 | 110.0 | 500 | 达到 |
| search | 2672.0 | 109.0 | 500 | 达到 |
| detail | 2187.0 | 94.0 | 500 | 达到 |
| save | 2609.0 | 172.0 | 800 | 达到 |
| submit | 4032.0 | 563.0 | 1500 | 达到 |
| approve | 2344.0 | 468.0 | 1500 | 达到 |
| task-detail | 2438.0 | 109.0 | 500 | 达到 |
| tasks | 1015.0 | 94.0 | 500 | 达到 |
| messages | 1015.0 | 94.0 | 500 | 达到 |
| page-read | 1562.0 | 219.0 | 500 | 达到 |
| admin-org | 969.0 | 94.0 | 500 | 达到 |
| admin-access | 1953.0 | 235.0 | 500 | 达到 |
| admin-messages | 1313.0 | 140.0 | 500 | 达到 |
| admin-audit | 3296.0 | 735.0 | 500 | 未达到 |

优化前/后测量吞吐为 14.673 / 22.867 请求/秒；意外错误为 0 / 0。集中突发峰值在途 50；正式阶段不等同于始终 50 个请求同时在途。

容量测量后仅调整了后台动作配置的固定值类型控件宽度，重新构建并回归界面；PC/H5 应用源码未再修改，后端 JAR 与容量测量一致。

任务竞争产生的 404/409 单列保留，不能算成功审批。各端点 P50/P95/P99、状态分布、真实样本、资源采样、构建哈希在原始 summary.json、requests.jsonl、resources.json。Hikari 队列等待未精确测量；不能把端到端延迟当排队时长。

## 浏览器实验

| 指标 | 优化后 | 条件 |
|---|---:|---|
| PC 冷首屏 LCP P75 | 836 ms | 12 个冷新 context |
| H5 冷首屏 LCP P75 | 1884 ms | 12 个冷新 context，CPU 4 倍、4/1 Mbps、80ms 延迟 |
| 消息页切换 P95 | 919.99 ms | 24 次 |
| 门户切换 P95 | 930.78 ms | 24 次 |

上述实验在 50 人后端负载期间使用压缩生产静态包与本机回环网络；H5 为桌面 Chromium 模拟。Event Timing 代理指标不是真实 INP，未做生产真手机或飞书 WebView 验收；设计器、大量脚本并发/复杂明细不是该混合负载覆盖内容。

## 完整性与清理

7 项数据库一致性检查通过，覆盖 1141 条本组实际创建的压测记录：创建/发起审计唯一，审批有对应任务审计，无重复决定/请求键，单据与流程状态一致。

通过正式 API 结束 10 条剩余测试待办、停用 50 个测试账号、恢复共享授权，关闭容量模型/流程资源。保留记录、决定、配置与审计历史。

## 限制与后续签收

功能回归通过不代表生产签收。表中未达到项继续优化；最新构建完整 30 分钟压力测试、实际部署网络、手机/飞书、连接池排队和复杂设计器专项尚未完成。早期完整长测中的 8 次连接异常仍保留，不因短测零错误而删除。

外部连接器 SUCCESS 当前只代表 HTTP 2xx 或人工确认；没有通用业务码解析/返回字段自动回写。ERP、财务库存过账、飞书与 Agent 尚未接入。自由 BPMN、并行分支/子流程、委托升级、任意 HTML/网络脚本、无限批量、明细逐行数据授权和多租户不属于本轮已实现范围。

## 证据索引

- final-regressions.json、delivery-browser.json、各专题 JSON 与页面 PNG：功能证据。
- ../performance/20261022-155939/：V19 增强后优化前短测。
- ../performance/20261022-162809/：请求快照优化后短测、完整性与清理。
- browser-lab/、browser-lab-optimized/：前后浏览器原始采样。
- source-manifest.json：最终源码与构建产物 SHA256；server/target 的产物哈希必须与复测 summary 一致。

复现先用 scripts/dev.py 启动及 preview，运行最终回归；容量测试用 performance_prepare.py（新夹具）或 performance_reactivate.py（已清理夹具）→ performance_load.py → performance_integrity.py → performance_cleanup.py。共享策略/审计故障验收不能与容量负载同时执行。
