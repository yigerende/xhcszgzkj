"""Write local-only access instructions without printing passwords."""
from pathlib import Path
from dev import credentials,ROOT
c=credentials()
text=f'''# 芯华超 · 本地开发环境访问说明

此文件包含本机开发账号，仅保存在 .local（已被 Git 忽略）。

| 入口 | 地址 | 账号 | 初始密码 |
|---|---|---|---|
| 员工门户 | http://127.0.0.1:5173 | employee | `{c['employee']}` |
| 移动门户 | http://127.0.0.1:15175/m/ | employee | `{c['employee']}` |
| 管理后台 | http://127.0.0.1:15174 | admin | `{c['admin']}` |

管理员也可以登录电脑或移动员工门户处理分配给自己的审批。三个端口同属本机，浏览器默认共享登录会话；需要同时使用两种身份时，请分别使用普通窗口和无痕窗口。当前地址仅本机可访问，尚未开放给手机或接入飞书。

- 启动：双击根目录 start.cmd，或 `python scripts/dev.py start`
- 状态：`python scripts/dev.py status`
- 停止：双击根目录 stop.cmd，或 `python scripts/dev.py stop`
- API 文档：管理员登录后打开 http://127.0.0.1:18080/api/docs
- Redis：127.0.0.1:16379，项目独立 Memurai 实例，密码保存在 .local/credentials.json 的 redis 字段
- 日志：.local/server.log、.local/portal.log、.local/admin.log、.local/mobile.log、.local/postgres.log、.local/redis.log

数据库和表单持久保存在 .local/postgres-data。Redis 会话与限流状态保存在 .local/redis-data。停止服务不会清空数据。
Redis 首次接入后需要重新登录；旧 JDBC 会话表保留但不再使用。
账号维护与密码修改页面尚未建设；初始凭据仅用于本地开发验收。
'''
(ROOT/'.local/开发环境访问说明.md').write_text(text,encoding='utf-8')
print('Local access instructions written.')
