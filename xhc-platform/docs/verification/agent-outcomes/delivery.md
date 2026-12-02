# 部门赋能目标与专家创建手册交付记录

日期：2026-11-02。

## 交付

- 方案/芯华超Agent-全部门岗位赋能目标与验收方案.html：11 类部门职责、47 个岗位目标、效果、验收标准与专属专家创建模板。每份覆盖做什么、怎么做、判断依据、Skill、MCP/连接器/工具、候选业务流程、交付格式、验收、知识和记忆。
- 专家模板可复制，剪贴板受 sandbox 限制时提供可全选文本；可下载 TXT、单份或全部 JSON。JSON 是设计格式，未绑定真实资源、未创建或发布专家。
- 后台 Agent 管理顶部，在 Agent 方案左侧新增“部门赋能目标”，新窗口 `/agent?view=outcomes`。复用 HtmlGuide，保留登录、ADMIN、管理页授权及界面审计。内容异步加载，不在普通业务页预载整个手册。
- 阅读范围：方案目录58份HTML/Markdown文本及主要原型业务场景；会话“Agent专家理解”全部5个回合及其追加消息。历史第三方能力引用未在本轮联网复验。

## 验证

- `python -X utf8 ../方案/agent-outcomes-src/build.py`：47个专家、唯一ID、8列岗位字段校验；内部锚点完整，无外部脚本/字体/样式依赖。单文件约1.10MB（UTF-8）。
- `python scripts/dev.py frontend-build`：Vue 类型检查及员工、后台、H5、独立助手PC/H5五应用生产构建通过。
- 真实Chromium已登录后台联调通过；结果见 browser-checks.json。包含点击入口新窗口、原Agent方案、无登录拦截、sandbox隔离、部门/关键词筛选、无结果、复制备用、TXT与JSON实际下载内容、批量47份完整性、展开收起、来源定位、打印展开及恢复、390/768/1440布局、手机展开状态、file离线浏览。
- 打印验证为CSS与beforeprint/afterprint行为检查，未进行整本PDF逐页人工审阅。手机为浏览器尺寸模拟，不是真机验收。未进行50人或AI执行容量测试。
- 浏览器CLI切换sandbox iframe存在工具限制，采用同一隔离浏览器会话的Playwright CDP完成iframe联调。
- 开发服务曾缓存HTML生成前的不存在路径；校验工程归属后，通过dev.py的进程状态与launch机制仅重启admin服务，已恢复；其他服务未重启。

## 当前边界

本批只增加文档与入口，没有业务数据、门户发布、流程模型定义、权限策略或数据库迁移变更。未接入模型/Hermes、持久专家管理、MCP、金蝶云星空、飞书、本机执行或安装包；没有把测试目标说成实际业务收益。现有后台专家配置仍为临时前端草稿。岗位是职责映射，并非公司真实编制名单。

截图：`admin-entry.png`、`desktop-overview.png`、`desktop-role-template.png`、`mobile-overview.png`、`mobile-role-template.png`。下载校验临时文件位于`.local/agent-outcomes-review/downloads/`，均为模板，无密钥和真实人员数据。
