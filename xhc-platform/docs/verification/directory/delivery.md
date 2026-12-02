# 组织人员岗位角色管理验收记录

日期：2026-10-21。环境：本机独立开发库 xhc_enterprise / PostgreSQL :15432、项目 Redis :16379、Java API :18080。

| 检查 | 结果 |
|---|---|
| backend-build | 通过，34 个 Java 源文件编译及打包；不包含独立 Java 单元测试 |
| frontend-build | TypeScript 检查、电脑门户/后台/移动端构建通过 |
| directory_acceptance.py | 64 项通过 |
| access_acceptance.py | 91 项通过，临时授权及人员属性已恢复 |
| directory_browser.py | 17 项通过，无浏览器 JavaScript 错误 |
| mobile_browser.py | 27 项通过，手机申请/审批与电脑数据共享回归 |
| 最终页面检查 | 长组织树在面板内滚动，桌面页面无水平溢出 |
| HTML 落地说明 | 6 个章节，桌面/390px 窄屏检查通过 |
| OpenAPI | 从已鉴权的 /api/openapi 更新 contracts/openapi.json，包含新增目录接口 |
| 服务状态 | portal/admin/mobile/server/Redis 正常，PostgreSQL 正在监听 |

关键验证包括角色/岗位停用即时撤权、组织移动改变下级授权、原会话身份刷新、改密/停启撤销旧会话、并发更新只有一个成功、根组织/循环保护、有未办事项禁止停用、最后授权管理员保护，以及审计故障触发的完整回滚。

浏览器脚本曾遇到 Element Plus 隐藏输入被可见控件遮挡，已改为点击可见选择框/开关后完成验收。移动端首次回归曾在提交后出现 Failed to fetch，随后服务状态正常，重跑全部 27 项通过；中断前带 MOBILE 标签的测试申请保留，不静默删除业务或审计历史。

验收使用带 DIR/UI/ACCESS/MOBILE 标签的测试数据，不代表真实公司组织与单据。新增浏览器测试账号、角色、岗位与部门最终停用；接口验收员工、岗位及子部门停用，部分无业务权限的父部门和测试角色保留。结果文件不含测试密码。

仍有已知前端构建大包提示（Element Plus、表单设计器），构建成功。正式业务能力边界见 ../../directory-management.md；本次没有连接飞书、ERP 或 Agent，也没有实现离职任务转交。

截图：organization-final.png、employee-dialog.png、employee-narrow.png、offboarding-check.png、roles-desktop.png。每次测试运行生成的结果见 acceptance.json、browser.json；前次失败截图仅为诊断记录。
