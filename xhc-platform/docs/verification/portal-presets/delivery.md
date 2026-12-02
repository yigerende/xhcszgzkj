# V29 门户预置与分类验收

日期：2026-10-23。本机隔离开发数据库 `xhc_enterprise:15432`，Redis 16379；实际权限、审计、Flowable 保持启用。没有外部消息、生产部署或数据库重置。

## 结果

员工、营销、研发、运营、CEO 全公司驾驶舱已经通过正式审计命令创建并发布；员工首页使用真实默认配置。后台有门户分类树、必选分类新建、调整归属、设计与分配；PC/H5 有授权门户切换。重启后仍为 5 个启用的预置门户，重复初始化不新增或覆盖。

详情与当前口径边界见 [portal-presets.md](../../portal-presets.md)。数据库只追加 V29；原有数据、配置、发布与审计历史保留。

## 验证证据

| 项目 | 结果 | 证据 |
|---|---|---|
| Java 构建 | 成功，10 项现有单元测试通过 | `backend-build`；最终 JAR 标识见 `source-manifest.json` |
| 三个前端 | TypeScript 与 portal/admin/mobile 生产构建成功 | `frontend-build`；仍有既有大 chunk 提示，不宣称已完成首屏优化 |
| 门户、分类 API | 125 项通过 | [acceptance.json](acceptance.json) |
| 原门户来源与范围 | 44 项通过 | [portal-flex.json](portal-flex.json) |
| 建模/流程分类回归 | 112 项通过，含审计失败回滚与运行流程不变 | [categories/acceptance.json](categories/acceptance.json) |
| 新门户真实浏览器 | 7 组通过，页面无 JS 异常 | [browser.json](browser.json) |
| 自由设计器回归 | 4 组通过：拖入、尺寸、复制、来源、发布、精确 CRM 跳转、H5 | [flex-browser/portal-flex-browser.json](flex-browser/portal-flex-browser.json) |
| 原导航与分类界面 | 14 组通过，含快速连续点击、过期请求丢弃、PC/H5 | [navigation/browser.json](navigation/browser.json) |
| 最终构建重启 | API、三个客户端、PostgreSQL、Redis 正常；V29 已执行；无效门户 ID 返回 400 | [restart.json](restart.json) |

125 项覆盖五个数据库门户、自动/手动分配、员工无权打开 CEO、分类环/跨类型/非空删除拦截、真实分页、搜索路径、并发保存、旧版本冲突、分类移动不发布、范围撤销与功能撤销立即生效，以及审计证据。初始化在手工修改草稿后再次执行，验证原修改不被覆盖。

浏览器覆盖后台 1366、员工 1366/1920、H5 390；实际通过界面创建分类与门户、改横幅并发布，在员工运行页确认改变。CEO CRM 指标能够下钻，财务/研发/供应链显示待接入。截图保存在本目录，包含 `admin-categories-1366.png`、`designer-1366.png`、五个门户电脑图和 `ceo-mobile-390.png`。

## 响应测量与边界

本次最后一次单会话门户切换测量，在目标门户名称与组件加载完成后计时：392.7–866.4ms，共 5 次；不是 50 人压测。CRM 原导航 6 次列表就绪 296.6–446.1ms，反馈 7.1–21.5ms；后台建模/流程 3 次就绪 390.9–486.1ms。使用本机 Chromium/Vite，测量范围、样本量和波动不能外推为生产容量。

此前 V28 的 50 人短测仍未达 500/800ms API 目标，未在本批重新做 30 分钟长测。没有关闭权限/审计或使用跨请求权限缓存来换取速度。

原始调试记录保留：首次新浏览器脚本最后一步使用了错误的员工登录按钮文案，修正后完成；自由设计器脚本增加分类步骤时未等待登录结束，补充页面就绪等待后完成。首次移动截图等待条件过早，曾捕获切换中的旧页面；最终脚本等待目标门户标题与导航完成并重拍。对应 `browser-first-attempt.json`、`browser-before-mobile-capture-fix.json`、`flex-browser/first-attempt.json` 保留，不混入最终通过证据。

最终后端 JAR SHA256：`d15019bf0c8bb402cdc8ea608564ef1446d73f73871c7194f0fc87ecb553a8ea`。最终新增无效 UUID 参数保护后定向验证 400、重启持久化和完整新门户浏览器场景；其余 API 回归在该参数保护前完成。
