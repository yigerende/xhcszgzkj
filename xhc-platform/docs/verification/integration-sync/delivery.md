# 受控同步计划验收

2026-10-27。当前构建实测 `tests/integration_sync_acceptance.py`：**58 项通过**，详见 `acceptance.json`。

使用隔离本地 HTTP 接收端 18190，验证授权记录发现、固定发布映射、手动幂等、相同记录版本去重、竞争扫描只入队一次、真实调度、暂停、远端成功回执、执行尝试记录、审计失败回滚、撤权阻断、真实分页 10/50/100/1000。没有向公司 ERP、飞书或外部 Agent 发送业务。

修复列表中的发布表字段错误：映射名称取计划固定的 `business_action_release`，模型身份从 `business_action` 关联读取；不将新发布的动作名称冒充旧版本。保留 `acceptance-before-list-fix.json` 失败证据，修复后完整接口检查通过。

实际 UI 回归在 [document-center/browser.json](../document-center/browser.json)，覆盖后台横向页签、映射选择、字段映射预览及真实运行历史；对应截图 `integration-sync-1366.png`、`sync-mapping-1366.png`。

能力仍是“已发布建模台账 → 受控接口”的增量版本同步；入队不等于远端完成，未知副作用需人工核对。配置与工作身份按现行权限复核，所有记录留审计。专用 ERP/飞书主数据/Agent 接入未声称完成。


完整性能长测已将同步计划列表纳入五名后台用户工作负载，列表读取 P95 为 219ms，结果与边界在最新性能报告单独列出。仅证明本机已授权列表访问，不代表外部 ERP 同步容量。
