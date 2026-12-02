# Redis 接入与运行说明

日期：2026-10-20。范围：共享登录会话、登录限流、异常审计、项目启停与开发部署模板。组织人员和角色维护模块保持待建设。

## 已接入的职责

- PostgreSQL：人员与授权真相、业务单据、表单、Flowable 引擎和审计记录。
- Redis：Spring Session 会话与原子登录限流计数。没有将权限真相、业务数据或审计搬进 Redis，也未为了“有缓存”而提前缓存尚未建设的业务模块。
- Spring Security：每次请求重新读取数据库中的账号状态、认证版本和角色权限。权限撤销不依赖缓存过期。

后端依赖为 Spring Boot 4.1.1 的 `spring-boot-starter-data-redis` 和 `spring-boot-starter-session-data-redis`，Lettuce 版本随 Boot 管理。移除 JDBC Session 运行依赖；V1 的旧会话表保留不删，但不再写入或用于认证。首次切换需要重新登录。

注意 Boot 4 的实际配置前缀为 `spring.session.data.redis`；通过真实 Redis key 和 TTL 验证生效，不能仅以能登录推断配置正确。

## 本机运行

本机使用已安装的 **Memurai Developer 4.1.2，兼容 Redis API 7.2.5**，由项目独立启动，不使用、不改动已存在的系统 Memurai 服务。

Redis 官方 Windows 安装说明列出 Memurai 合作方案：https://redis.io/docs/latest/operate/oss_and_stack/install/archive/install-redis/install-redis-on-windows/

| 配置 | 当前值 |
|---|---|
| 地址 | 127.0.0.1:16379，仅监听本机 |
| 密码 | 项目随机生成，保存在 `.local/credentials.json` 的 redis 字段；不显示在启动命令、文档或审计 |
| 数据目录 | `.local/redis-data` |
| 配置 / 日志 | `.local/redis.conf` / `.local/redis.log`，均被 Git 忽略 |
| 命名空间 | `xhc:dev`；会话键位于 `xhc:dev:sessions:sessions:*`，限流在 `xhc:dev:login:*` |
| 会话期限 | 8 小时无操作过期；按请求刷新，不是永不过期 |
| 持久化 | AOF，每秒同步；正常停止执行 SHUTDOWN SAVE |
| 容量策略 | 128 MB，noeviction；不以淘汰登录会话来腾空间 |
| 超时 | 连接及命令均为 2 秒 |

```text
python scripts/dev.py start         # PostgreSQL → Redis → 后端及前端
python scripts/dev.py status        # 包含密码认证后的 Redis 健康检查
python scripts/dev.py stop          # 先停应用，再正常关闭项目 Redis 和数据库
python scripts/dev.py redis-start   # 仅启动项目 Redis
python scripts/dev.py redis-stop    # 仅停止项目 Redis（会短暂影响登录与已登录请求）
```

启动器校验进程 PID、启动时间和项目路径；遇到外部进程占用 16379 会停止执行，不会按端口杀进程。可通过 `XHC_REDIS_EXECUTABLE` 指定 Memurai 可执行文件。配置采用相对数据目录，避免 Windows 中文路径在 Memurai 配置解析中的编码错误；进程工作目录固定为项目根目录。

当前 Memurai 是开发版，**禁止用于生产，运行满 10 天会自动停止**。开发期间可用项目脚本正常重启。生产应部署受支持的 Linux Redis 或适当授权的服务，不能直接把开发实例作为生产实例。

## 会话、密码与权限

- 两个前端共用 Redis 会话；多个 Java 后端只要使用同一 Redis、命名空间及兼容代码版本，即可读取同一登录状态。浏览器仍只保存 HttpOnly 会话 Cookie。
- 使用 Spring Session 默认的服务端序列化。已登录 principal 的明文密码及密码哈希在认证后擦除，验收检查 Redis 中不保留它们。Redis 的会话内容仍属于敏感认证数据，生产必须限制访问。
- V3 增加 `app_user.auth_version`：密码哈希或启用状态发生变化时数据库触发器递增。已登录 principal 保存当时版本，每次请求核对。即使停用后立即重新启用，旧会话也不能复活。
- 重置密码的管理页面尚未建设。本期验证的是数据库凭据变更后的会话撤销机制，不将其描述为已实现完整密码重置功能。
- 登录会话在应用中即时写入 Redis；登出删除对应会话。权限继续每请求从 PostgreSQL 读取，撤权下一请求生效。
- 正常 Redis 重启可恢复未过期会话，但 AOF everysec 不等于无损高可用。进程异常、电源故障、丢失持久卷或 Redis 清库可能导致重新登录。

## 登录限流

服务端在 CSRF 检查之后、密码认证之前执行 Redis Lua，原子递增两个固定窗口计数：

- 同一连接 IP：5 分钟 120 次登录尝试，防止只切换账号绕过。
- 同一连接 IP + 账号：5 分钟 20 次；登录成功清除此账号组合的计数，IP 总计数不清除。
- 超限返回 429 和 Retry-After，审计记录 `LOGIN_RATE_LIMITED`。不同后端实例共享计数。
- Redis key 使用连接 IP、账号的 SHA-256 标识，记录不包含密码。所有计数设置 TTL，不永久锁号。
- 不信任任意 X-Forwarded-For。本地 Vite 代理下多名用户会共享回环地址；正式反向代理部署必须设置受信代理边界、容量和阈值，再按实际客户端 IP 限流。

环境变量：`XHC_LOGIN_LIMIT_WINDOW_SECONDS`、`XHC_LOGIN_LIMIT_ACCOUNT_ATTEMPTS`、`XHC_LOGIN_LIMIT_IP_ATTEMPTS`。这只是登录保护，不等于已完成网关抗攻击、全 API 限流或设备风控。

## Redis 异常与审计

在 Spring Session 外层增加响应缓冲和 Redis 异常边界。Redis 读取或写入会话失败时返回明确的 503，不降级成不校验身份的访问。请求尚未识别身份时记为匿名/身份不可确认，不猜测 Cookie 对应的员工。

Redis 中断仍使用 PostgreSQL 写审计尝试及失败结果，原因码 `REDIS_UNAVAILABLE`。若业务已经提交、随后会话/响应写入出错，明确提示业务已保存、需核对勿重复提交；不伪造业务回滚。数据库也不可用时仍遵循审计一期限制，不能承诺全链路无损保存。

Lettuce 断开时拒绝新命令，重连退避限制在 100 ms 至 2 秒，避免在长时间离线期间积累操作；同步会话与响应式健康检查使用不同连接，因此健康恢复后仍需验证业务会话请求。

健康检查包含 Redis，故障时 `/actuator/health` 返回 503；恢复连接后应用自动恢复，无需手工重启 Java。

## 部署模板与后续边界

`deploy/compose.yml` 增加独立 Redis 服务、认证、AOF 数据卷、健康检查和后端启动依赖；未将 Redis 端口发布到宿主机。模板锁定官方 Redis **7.2.16**（同 7.2 API 系列的已发布补丁），不把 Memurai API 版本号等同于上游 Redis 补丁版本。

部署密码须为高强度 URL-safe 随机字符串（字母、数字、下划线、连字符），由环境注入，容器内写入临时配置，不拼入 redis-server 的进程参数。本机无 Docker，此模板仅做结构校验，尚未在 Docker 内运行。

后续按实际场景引入业务缓存及失效策略；生产需要容量评估、受限运行账号/ACL、TLS 或私网边界、监控和备份恢复，以及高可用设计。本期未交付 Sentinel/Cluster，也没有引入通用分布式锁或把 Redis 当可靠业务任务队列。

## 验证记录

专项脚本 `tests/redis_acceptance.py` 对本机 16379 / 15432 实例验证认证、命名空间、TTL、会话敏感内容、双后端共享登录与登出、会话到期、改密/停用版本撤销、跨实例撤权、Redis 停止时 503 和审计、重启恢复及共享限流。运行中会短暂停止项目 Redis，并在 finally 恢复；不允许用于外部或生产环境。

结果保存到 `docs/verification/redis-acceptance.json`。原有业务/审计验收和浏览器检查同时回归；最终检查数量见交付说明。

本次验收通过：Redis 专项 57 项、业务接口 34 项、审计 86 项、浏览器 24 项、重启持久化 7 项。计数为断言或场景数量，包含重复登录等前置检查；没有将其解释为不同功能数量。前后端构建通过，前端已有组件体积提示仍存在。Compose 通过 YAML 结构校验，HTML 说明已检查手机布局；Docker 模板未实跑。
