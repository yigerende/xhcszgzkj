> 2026-10-29 最终样式：SPARK_X 蓝色四角星芒中间加 X，CSS 呼吸与小星光动态；顶部入口和助手页面左上角共用配置。中心 X 不动，尊重减少动态效果。本机已通过审计品牌 API 从 V11 保存到 V12，favicon 配置不变；恢复默认使用 SPARK_X。历史 V46 迁移不改，启动不重置管理员选择。新一轮结果见 [导航与品牌验收](verification/brand-portal-navigation/delivery.md)，下方 branding/ 中图片为早期芯片样式证据。

# 企业品牌图标配置

2026-10-29，用户要求助手标识突出芯华超品牌、浏览器标签补图标，并要求后台可配置且提供默认方案。V46 新增 platform_branding、platform_branding_revision、platform_brand_asset 和 branding:write 权限。V1–V46 不可修改，下个迁移 V47。

后台基础设置复用 Settings 页面；BrandingSettings 提供名称、4 个内置标识、3 套配色、独立助手/标签图片、动效开关、即时预览、恢复默认和保存。保存用当前版本与独占配置策略锁，锁后实时授权；数据、配置历史和业务审计同事务。普通员工默认无写权限，管理页挂载继续走闭集 management/pages.json 的 branding 路由，不全局放行 admin API。

## 展示与图片边界

- GET /api/branding 仅返回公开展示字段、版本及当前两个图片槽位地址，不返回创建者、历史资源或业务数据。GET /api/branding/favicon 在登录前提供当前 SVG 内置标识或 PNG 自定义图标；GET /api/branding/images/{assistant|favicon}.png 仅公开当前生效的图片，没有按任意 hash 公开历史文件的入口。
- PUT /api/admin/branding 限 branding:write，同时检查 platform:read。前端处理 PNG/JPG/WebP 后提交 PNG；服务端在解码前检查尺寸，重绘成 256×256 PNG 并丢弃元数据，原文件/任意 SVG/外链/HTML 不执行。自定义图片按 hash 去重，设置只能通过本次上传使用，不接受客户端指定历史 hash。
- branding:read/image/save 显式进入审计目录；图片二进制不进入泛审计，配置变化记录字段/资源指纹。历史配置和已替换图片保留供运维追溯，但不在当前公开图片端点按历史查询串返回旧图片。只有指定 GET 公开，写接口保留 CSRF 和实时授权。
- marks.json 是前端 SVG 与服务器 favicon 的共用内置标识/色板。BrandBadge 只做 CSS transform/opacity 装饰动效，不轮询、不新增图像依赖；减少动态效果关闭动画。入口依旧从当前已授权 assistant 页面解析，位置在搜索框左侧。
- 三端 HTML 都带 favicon 链接，启动时非阻塞读取品牌配置；返回页面时有间隔刷新展示配置，没有每次菜单切换都重复请求。不缓存权限，也不阻塞登录/菜单导航。配置页保存后更新本页 favicon，其他标签刷新或重新激活后更新。

用户确认的顶部顺序通过现有 menu:move 接口及完整版本快照保存，保持菜单身份、页面绑定与授权。当前顺序及使用说明见 [方案](../../方案/企业品牌图标与菜单排序使用说明.md)。今后菜单拖动不被程序启动重置。

## 验证

后端 31 单测通过，三端构建通过。tests/branding_acceptance.py 验证公开展示、权限/CSRF、拒绝伪造资源与 SVG、上传重绘、过期版本冲突、审计失败事务回滚和原配置恢复。tests/branding_browser.py 验证后台真实保存/回显、上传、员工入口、顶部顺序、多尺寸和三端标签图标。具体结果见 docs/verification/branding/ 下 JSON 与截图。

验收使用短暂品牌配置变更并恢复，未创建业务夹具；保留配置版本和审计，替换后的测试图不再由公开端点提供。本批属于展示与配置增强，不代表 Agent 接入，也不要求重跑营销或 50 人全业务容量测试。
