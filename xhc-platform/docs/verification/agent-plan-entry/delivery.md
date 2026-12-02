# 后台 Agent 方案入口 · 2026-10-30

入口为管理后台「Agent 管理」右上角 **Agent 方案**，新窗口打开 `/agent?view=plan`。仍使用 `/agent` 的现有登录、管理角色与功能权限判定；此查询视图才隐藏后台外壳，普通 Agent 配置页保持原样。

内容直接使用方案目录的 `芯华超Agent-云端与员工电脑完整建设方案.html`。异步加载到可复用 HtmlGuide 展示组件，保留13节正文、目录、场景切换和打印入口；同源构建资产提供4个关联资料链接，不使用本机 file:/// 或硬编码 D盘链接。修改原方案后，开发环境自动更新，部署需重新构建管理前端。这里只是方案查看入口，不增加 Agent 运行能力。

文档采用无 allow-same-origin 的隔离 iframe，局部样式不影响管理后台；目录锚点在文档内滚动，避免 srcdoc 相对地址导航离开方案。限定消息来源窗口、opaque origin和控件枚举后接入已有有界审计队列，只上报控件类型，不上报文档正文。按钮打开、页面访问和文档目录点击已查到实际审计记录，见 audit-sample.json；仍标记为前端报告。

验证：vue-tsc 与管理端生产构建通过；实际点击按钮打开新标签，完整13节载入，无额外管理侧栏；目录跳转和手机控制电脑的场景切换通过；未登录直接访问显示登录页；1366管理页按钮无横向溢出。生产预览15177可打开，4个构建关联资料请求均200，浏览器错误列表为空；1440电脑/390手机截图可见。本批没有业务数据夹具、数据库迁移或真实模型/设备调用。

证据：checks.json、build.log、audit-sample.json、agent-plan-button.png、agent-plan-desktop.png、agent-plan-scene.png、agent-plan-local-scene.png、production-plan.png、agent-plan-mobile.png。

关联前一请求：CEO 财务页配置优化交付见 `../ceo-finance-layout/delivery.md`，最新发布 V11。
