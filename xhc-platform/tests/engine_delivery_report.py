"""Summarize persisted engine acceptance evidence without overwriting historical capacity reports."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/verification/engine-enhancement'
PERF=ROOT/'docs/verification/performance'

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def main():
 before=read(PERF/'20261022-155939/summary.json');after=read(PERF/'20261022-162809/summary.json')
 regressions=read(OUT/'final-regressions.json');browsers=read(OUT/'delivery-browser.json')
 assert len(regressions)==15 and all(r['exit']==0 for r in regressions)
 assert len(browsers)==3 and all(r['exit']==0 for r in browsers)
 checks={name:read(OUT/(name+'.json')) for name in ['participants','views','extensions','actions','mappings','deep-edges']}
 assert all(all(c['passed'] for c in rows) for rows in checks.values())
 integrity=read(PERF/'20261022-162809/integrity.json');cleanup=read(PERF/'20261022-162809/cleanup.json')
 assert all(c['passed'] for c in integrity['checks'])
 browser=read(OUT/'browser-lab-optimized/results.json');assert not browser['errors']
 rows=[
 '# 流程与建模引擎增强 · 本机交付验收', '',
 '2026-10-22。V14–V19 已落入运行工程。本文区分功能回归、短时容量结果与未完成的生产签收；不将已知限制改写为全量泛微能力。', '',
 '## 交付能力', '',
 '18 类审批来源、或签/全部会签/依次审批、节点独立模板、布局与条件规则、17 类事件和 QuickJS 隔离脚本、浏览框带出、打印、业务按钮、节点前后动作、版本化连接器与可靠任务。后台 PC、员工 PC、独立 H5 已接真实 API。使用方式见 [工程说明](../../engine-enhancement.md) 和 [HTML 说明](../../../../方案/引擎增强落地与使用说明.html)。', '',
 '## 构建与功能证据', '',
 '- 最终 Java 构建与三端 TypeScript/Vite 构建通过。6 项 AccessPolicySnapshotTest 通过，覆盖请求隔离、共享锁后重读、配置事务内变化、嵌套锁与后台任务。',
 '- 最终后端 15 组通过：'+ '、'.join(r['suite'] for r in regressions)+'。详见 final-regressions.json。',
 '- 六组引擎专项断言：'+ '、'.join(name+' '+str(len(items)) for name,items in checks.items())+'；均通过。',
 '- 3 组生产构建浏览器回归通过：隔离脚本/工作台、按钮/连接器/打印/带出、快速编辑/明细结构/审批生命周期。具体数量与断言见 extensions-browser.json、studio-browser.json、deep-browser.json。',
 '- 管理后台 1366/1920px、H5 390px 实际截图已检查；HTML 说明三个宽度、图片与锚点检查通过。测试名称与数据不是正式经营配置。', '',
 '本轮发现并修复：只读计算结果误判；重提历史轮次混淆；结束事件失去授权；快速输入事件丢失；关闭详情被旧请求重开；明细删除与异步脚本行号争用；删除行响应对象无法传入 Worker。失败记录保留，修复后另有通过证据。', '',
 '## 50 活跃身份短时测量', '',
 '两次均为 50 个独立会话、60 秒预热 + 300 秒测量，真实 HTTP、PostgreSQL、Redis、Flowable、权限与审计开启。不是最终构建 30 分钟长测。首次额外预载 1 万台账 / 5 万历史决定 / 10 万审计；复测复用同一组夹具、保留新增历史，不删除数据。', '',
 '前轮代码在单次业务请求内重复解析完整权限。优化只在一个 HTTP 请求内复用结果，获取共享业务锁后立即清空旧快照；配置变更请求始终重读，后台任务不复用。撤权排队、最后管理员保护与审计故障回滚重新通过，没有删除策略锁或关闭审计。', '',
 '| 端点 | 优化前 P95 ms | 优化后 P95 ms | 初始目标 ms | 本次短测 |',
 '|---|---:|---:|---:|---|']
 budgets={'list':500,'search':500,'detail':500,'save':800,'submit':1500,'approve':1500,'task-detail':500,'tasks':500,'messages':500,'page-read':500,'admin-org':500,'admin-access':500,'admin-messages':500,'admin-audit':500}
 for key,budget in budgets.items():
  metric=after['metrics'][key];rows.append(f"| {key} | {before['metrics'][key]['p95_ms']} | {metric['p95_ms']} | {budget} | {'达到' if metric['p95_ms']<=budget else '未达到'} |")
 rows+=['',f"优化前/后测量吞吐为 {before['throughputMeasured']} / {after['throughputMeasured']} 请求/秒；意外错误为 {len(before['unexpectedErrors'])} / {len(after['unexpectedErrors'])}。集中突发峰值在途 {after['peakInFlight']}；正式阶段不等同于始终 50 个请求同时在途。",'',
 '容量测量后仅调整了后台动作配置的固定值类型控件宽度，重新构建并回归界面；PC/H5 应用源码未再修改，后端 JAR 与容量测量一致。', '',
 '任务竞争产生的 404/409 单列保留，不能算成功审批。各端点 P50/P95/P99、状态分布、真实样本、资源采样、构建哈希在原始 summary.json、requests.jsonl、resources.json。Hikari 队列等待未精确测量；不能把端到端延迟当排队时长。', '',
 '## 浏览器实验', '',
 '| 指标 | 优化后 | 条件 |','|---|---:|---|',
 f"| PC 冷首屏 LCP P75 | {browser['metrics']['portal']['lcpP75ms']} ms | 12 个冷新 context |",
 f"| H5 冷首屏 LCP P75 | {browser['metrics']['mobile']['lcpP75ms']} ms | 12 个冷新 context，CPU 4 倍、4/1 Mbps、80ms 延迟 |",
 f"| 消息页切换 P95 | {browser['metrics']['switch-messages']['p95ms']} ms | 24 次 |",
 f"| 门户切换 P95 | {browser['metrics']['switch-home']['p95ms']} ms | 24 次 |", '',
 '上述实验在 50 人后端负载期间使用压缩生产静态包与本机回环网络；H5 为桌面 Chromium 模拟。Event Timing 代理指标不是真实 INP，未做生产真手机或飞书 WebView 验收；设计器、大量脚本并发/复杂明细不是该混合负载覆盖内容。', '',
 '## 完整性与清理', '',
 f"7 项数据库一致性检查通过，覆盖 {integrity['liveRecordsAcrossPilotsAndFullRun']} 条本组实际创建的压测记录：创建/发起审计唯一，审批有对应任务审计，无重复决定/请求键，单据与流程状态一致。",'',
 f"通过正式 API 结束 {cleanup['closedPendingTestFlows']} 条剩余测试待办、停用 50 个测试账号、恢复共享授权，关闭容量模型/流程资源。保留记录、决定、配置与审计历史。", '',
 '## 限制与后续签收', '',
 '功能回归通过不代表生产签收。表中未达到项继续优化；最新构建完整 30 分钟压力测试、实际部署网络、手机/飞书、连接池排队和复杂设计器专项尚未完成。早期完整长测中的 8 次连接异常仍保留，不因短测零错误而删除。', '',
 '外部连接器 SUCCESS 当前只代表 HTTP 2xx 或人工确认；没有通用业务码解析/返回字段自动回写。ERP、财务库存过账、飞书与 Agent 尚未接入。自由 BPMN、并行分支/子流程、委托升级、任意 HTML/网络脚本、无限批量、明细逐行数据授权和多租户不属于本轮已实现范围。', '',
 '## 证据索引', '',
 '- final-regressions.json、delivery-browser.json、各专题 JSON 与页面 PNG：功能证据。',
 '- ../performance/20261022-155939/：V19 增强后优化前短测。',
 '- ../performance/20261022-162809/：请求快照优化后短测、完整性与清理。',
 '- browser-lab/、browser-lab-optimized/：前后浏览器原始采样。',
 '- source-manifest.json：最终源码与构建产物 SHA256；server/target 的产物哈希必须与复测 summary 一致。', '',
 '复现先用 scripts/dev.py 启动及 preview，运行最终回归；容量测试用 performance_prepare.py（新夹具）或 performance_reactivate.py（已清理夹具）→ performance_load.py → performance_integrity.py → performance_cleanup.py。共享策略/审计故障验收不能与容量负载同时执行。']
 (OUT/'delivery.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
 files=[]
 for folder in ['apps','packages','server/src','tests','scripts','contracts','dist']:
  for path in (ROOT/folder).rglob('*'):
   if path.is_file() and '__pycache__' not in path.parts and path.suffix not in ['.png','.jpg']:
    files.append({'path':path.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
 for name in ['server/target/xhc-server.jar','package-lock.json','server/pom.xml']:
  path=ROOT/name;files.append({'path':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
 assert next(f['sha256'] for f in files if f['path']=='server/target/xhc-server.jar')==after['serverJarSha256']
 (OUT/'source-manifest.json').write_text(json.dumps({'date':'2026-10-22','performanceRun':after['stamp'],'files':files},indent=2),encoding='utf-8')
 print('Engine delivery report and final source manifest written.')

if __name__=='__main__':main()
