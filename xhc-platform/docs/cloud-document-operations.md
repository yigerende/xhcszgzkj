# 在线文档运行与维护

2026-10-27。当前本地开发环境已真实运行原生计算服务和 ONLYOFFICE Docs Community 10.0.0；Linux Compose 是待部署模板，未在本机执行。

## 本地入口与生命周期

员工 http://127.0.0.1:5173/documents，后台 http://127.0.0.1:15174/documents，H5 http://127.0.0.1:15175/m/documents。新建可选云文档、Word、Excel、PPT、上传文件。后台「在线文档服务」配置地址、JWT 密钥、启停与健康检查；普通员工不可读取配置密钥。

`python scripts/dev.py start/stop/status` 统一管理已登记的项目服务。start 包含原生计算服务与已安装 Office，stop 先停 Office 再停项目 API。只识别本项目进程和安装目录，不按端口杀进程。

- 原生计算：127.0.0.1:18181，Node 无状态 ProseMirror 步骤验证，不保存身份、正文或权限。调用凭据由 `.local/credentials.json` 生成并通过环境变量传递；Java 负责身份、文件、历史与审计。
- Office 前端：127.0.0.1:18180；内部 DocService 18182；API 回调 18080。目录 `.tools/onlyoffice`，Windows 手动服务 DsConverterSvc、DsDocServiceSvc、DsProxySvc；DsExampleSvc 保持停止，示例路由禁用。
- Nginx 不支持当前 Unicode 安装路径，已登记 `D:\xhc-office-dev` 目录联接到本项目 `.tools/onlyoffice`。配置脚本验证真实目标，存在其他目标时拒绝覆盖。不能自行删掉正在使用的联接。
- `python scripts/dev.py office-configure` 停止已登记 Office，重复应用回环监听、ASCII 代理路径、18182 上游、手动启动和示例禁用；随后运行 `office-start`。该命令不改平台数据库中的 JWT。访问日志关闭，凭据不输出；Office 错误日志仍可能含带票据的回调地址，因此 `.tools/onlyoffice/Log` 和所有运行日志属于私密数据。

原始安装包 `.tools/downloads/onlyoffice-documentserver-10.0.0.exe` 来自官方发布，SHA-256：`5106656fe128828f17d636bd784c2a24ae1be5d95563635df7fcce1e531d1cc5`，签名 Ascensio System SIA。`office-install` 校验摘要且拒绝覆盖已存在的非项目 Office 服务，不要求重启电脑。

## 保存、发布和权限

原生云文档约 900ms 防抖保存，前台可见时每 3 秒同步步骤、每 10 秒更新协作在线信息。每次成功保存提交完整不可变修订与操作步骤；多人冲突使用 ProseMirror 步骤重排。恢复旧版创建新修订和协作 epoch，旧页面停止提交，提示保留未保存内容后重开。补同步超过 2 MB 或 2000 步会要求保留未保存文字后重新打开；当前正文快照仍可读取。离线不是完整离线编辑模式。

Office 使用签名配置、专用取件票据和 HS256 回调；文件下载有来源、大小、超时和并发界限。保存请求附唯一回执 ID，签名回调成功落库后才确认当前编辑批次保存。未完成时保持未保存提示；不要把 ONLYOFFICE 内部的“所有更改已保存”单独当作本平台文件已回存的证据。发布当前草稿是独立显式操作；普通查看人员只拿已发布快照，使用与可编辑草稿不同的文档 key。

撤权立即阻断新的平台读取、取件和保存回调。正常页面最多约 5 秒轮询后关闭编辑器；服务端每 5 秒分批复核会话并发送签名 drop，远端不可用时保留拒绝写入并重试，不承诺零延迟撤回已经发送到浏览器的内容。drop 禁止继续编辑，不是对已缓存内容的 DRM。配置更换后旧会话使用加密保存的原服务信息断开。

正文、评论及原件留在授权的业务存储与历史中，不进入通用审计。生成的编辑快照不消耗主动文件上传配额；主动上传含图片仍按账号限制。备份必须包含 PostgreSQL、凭据加密密钥与 Office 持久卷，恢复演练和生产备份仍须单独执行。

## 后续 Linux 部署

`deploy/compose.documents.yml` 叠加在既有 Compose 上；固定 ONLYOFFICE 10.0.0，计算服务与 API 共用网络命名空间并仅监听回环。模板已做静态检查，未执行镜像构建或上线。所有新密钥填写本地忽略的 `.env`，不要提交仓库。

平台后台配置：浏览器来源填 HTTPS Office 独立域名；内部来源 `http://office`；回调来源 `http://server:18080`；JWT 与 Office 环境一致。正式反向代理需要 HTTPS/WebSocket、受控网络访问和合适的请求体/超时配置；不能沿用开发回环地址给其他员工。平台允许来源由 `XHC_OFFICE_ALLOWED_ORIGINS` 明确登记，后台不能任填服务地址。

## 版本与许可边界

2026-10-27 核对官方 [版本对比](https://www.onlyoffice.com/compare-editions)：Community 为 AGPL v3，官方标明“up to 20 recommended”，移动网页编辑器列为不支持；该推荐用户数不是本项目实测并发数，也不能擅自改写成准确的 20/40 并发连接硬限制。

当前原生云文档 PC/H5 可编辑；Office 在 PC 完整编辑，H5 提供在线查看。若要求 50 人同时编辑 Office 或完整 Office 手机编辑，应单独确定合适的商业授权及服务容量，不能把本平台 50 人混合业务验收当成 Office 授权或 50 人 Office 协作验收。

官方 [Windows 安装要求](https://helpcenter.onlyoffice.com/docs/installation/docs-community-install-windows.aspx) 为 Windows Server 2016+；本机 Windows 10 的成功运行仅作为开发验证。生产系统推荐部署到独立受支持服务器，不将此开发电脑当正式可用性承诺。

接口参考：[回调](https://api.onlyoffice.com/docs/docs-api/usage-api/callback-handler/)、[断开编辑](https://api.onlyoffice.com/docs/docs-api/additional-api/command-service/drop/)。
