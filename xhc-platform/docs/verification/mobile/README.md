# 移动端基础一期验收

日期：2026-10-20。独立移动 H5 位于 `apps/mobile`，复用已运行的 Java、PostgreSQL、Redis 与 Flowable。

- `python scripts/dev.py frontend-build` 通过 TypeScript 校验及电脑门户、管理后台、移动门户三端生产构建。电脑端仍存在既有大包提示；移动端不引入 Element Plus 或 FormCreate 设计器。
- `python tests/mobile_browser.py` 的 27 项检查通过，见 `result.json`。覆盖手机提交、通过/拒绝与取消、电脑共享结果、匿名及越权拦截、申请人不能自审批、业务审计、界面报告及退出共享会话失效。
- 最终首页调整后的导航授权与 320/390/768px 布局、后台集成页和 HTML 方案检查通过，见 `delivery.json`。
- 保留两条带 MOBILE 前缀的测试申请及其审计证据；申请 ID 记录于结果文件，没有清空业务数据。
- `home-final.png` 为最终手机首页视口截图；`login.png`、`new-request.png`、`approval.png`、`requests.png` 展示主要操作界面。

这些检查使用 Chromium 的移动视口与触屏模拟，未完成 iOS/Android 真机或飞书客户端验证。飞书网页应用、免登、消息、目录同步尚未配置。Docker/Nginx 部署模板已更新移动入口，未在容器中运行验证。
