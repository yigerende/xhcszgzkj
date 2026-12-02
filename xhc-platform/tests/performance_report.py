"""Render retained capacity evidence without disguising errors or short retests."""
import json,hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/verification/performance'

def percentile(values,p):
    return round(sorted(values)[int((len(values)-1)*p)],2) if values else None

def main():
    full=json.loads((OUT/'20261022-130231/summary.json').read_text())
    fixed=json.loads((OUT/'20261022-134320/summary.json').read_text())
    browser=json.loads((OUT/'browser-lab/results.json').read_text())
    integrity=json.loads((OUT/'integrity.json').read_text())
    cleanup=json.loads((OUT/'cleanup.json').read_text())
    lines=['# 50 人活跃并发 · 实测与限制','',
      '2026-10-22。V12 业务增强与 V13 审计查询优化，本机隔离开发库。', '',
      '**结论：核心业务接口及实验室首屏指标在本次测量中满足初始预算；不能宣称整个系统已完成正式容量验收。** 完整长测保留 8 次连接异常，后台混合查询 P95 超过 500ms。修复后 5 分钟测量未再出现连接异常，后台 P95 改善为 750ms；最终 V13 构建尚未重做完整 30 分钟测量，真实手机/飞书与生产环境也未验收。','',
      '## 条件与数据','',
      '- Intel Core i7-9750H，6 核 / 12 逻辑核，15.84 GiB RAM，Windows 10。宿主同时运行其他应用；曾采样到总 CPU 100%、内存约 88%，没有停止用户其他程序。不能将全部异常据此归因外部应用。',
      '- Java 21 最大堆 768 MB；Hikari 配置上限 12；PostgreSQL18 端口15432，Redis/Memurai端口16379；真实鉴权、事务、审计和 Flowable 均开启。',
      '- Vue 三端生产构建，经本地 gzip 预览代理访问。该代理仅用于验证，不是生产服务。网络为 loopback，不能外推公网/企业 VPN 延迟。',
      '- 50 个独立身份/会话，5 部门及不同安全等级，40 普通用户、5 审批人、5 管理员。20 列表、10 搜索/详情、10 保存/提交、5 审批、5 后台读取，操作间隔2–8秒。',
      '- 预置1万业务记录、1万完成运行、5万决定、10万审计为明确标记的 SQL 合成容量数据，未伪称真实 Flowable 历史。测量期创建/审批通过真实 HTTP 执行。',
      '- 本轮额外进行50人集中登录及门户核心 API 突发；它不等同50个浏览器同时渲染首页。浏览器实验单独报告。','',
      '## API 指标','',
      '耗时为客户端观测，单位 ms；分位数只统计 HTTP 200，所有非200、预期竞争和连接异常另列。','',
      '| 操作 | 完整长测 P50 / P95 / P99 | V13 短测 P50 / P95 / P99 | 初始 P95 目标 |',
      '|---|---:|---:|---:|']
    names={'list':('台账列表',500),'search':('搜索',500),'detail':('单据详情',500),'save':('保存（新增/编辑合并）',800),'submit':('流程提交',1500),'approve':('流程审批',1500),'tasks':('审批待办',500),'task-detail':('审批详情',500),'messages':('消息查询',500),'admin-read':('后台混合查询（含审计统计）',500)}
    for key,(label,budget) in names.items():
        values=[]
        for report in [full,fixed]:
            m=report['metrics'][key];values.append(' / '.join(str(m['p'+p+'_ms']) for p in ['50','95','99']))
        lines.append(f'| {label} | {values[0]} | {values[1]} | {budget} |')
    lines+=['','后台混合查询含组织、资源、消息管理和审计，原脚本没有逐端点拆分，不能将这个 P95 直接当成单独审计 API 的 P95。执行计划独立确认审计重复聚合和宽行读取是瓶颈之一。','',
      '| 测量 | 预热 / 正式测量 | 正式请求数 | 请求/秒 | 意外错误 |',
      '|---|---:|---:|---:|---:|']
    for label,r in [('完整长测',full),('V13定向复测',fixed)]:
        n=sum(m['count'] for m in r['metrics'].values());errors=len(r['unexpectedErrors'])
        lines.append(f'| {label} | {r["warmupSeconds"]}s / {r["measurementSeconds"]}s | {n} | {r["throughputMeasured"]} | {errors}（{errors/n*100:.4f}%） |')
        events=[json.loads(l) for l in (OUT/r['stamp']/'requests.jsonl').read_text().splitlines()]
        measured=[x for x in events if x['phase']=='measured'];points=[]
        for x in measured:points.extend([(x['at'],1),(x['at']+x['ms']/1000,-1)])
        current=peak=0
        for _,delta in sorted(points,key=lambda x:(x[0],-x[1])):current+=delta;peak=max(peak,current)
        r['_derived']={'steadyPeakInFlightApprox':peak,'burstLoginP95':percentile([e['ms'] for e in events if e['phase']=='burst' and e['kind']=='login'],.95),'expected404':sum(e['status']==404 for e in measured),'expected409':sum(e['status']==409 for e in measured),'maxSuccessfulMs':max(e['ms'] for e in measured if e['status']==200)}
    lines+=['','完整长测8次均为列表/搜索的 `ConnectionError`，请求耗时0–610ms；没有记录底层异常链，无法事后证实每次的确切断连原因，不能写成8次超时或服务器500，也不能删掉。整体错误率低于0.1%目标但仍需跟踪。已修正预览代理逐跳连接头转发和空闲超时，后续脚本增加不含凭据的异常类型链；复测没有重现并不证明根因彻底消除。','',
      f'完整长测预期任务竞争：404 共 {full["_derived"]["expected404"]} 次、409 共 {full["_derived"]["expected409"]} 次，单列，未当成成功。V13 短测相应为 {fixed["_derived"]["expected404"]} / {fixed["_derived"]["expected409"]}。', '',
      f'完整长测每个用户完成 {min(full["cyclesPerUser"])}–{max(full["cyclesPerUser"])} 轮操作；集中突发峰值50在途，正式阶段按请求起止估计峰值 {full["_derived"]["steadyPeakInFlightApprox"]} 在途（时间记录精度限制）。集中登录 P95 为 {full["_derived"]["burstLoginP95"]}ms；最大成功请求耗时 {full["_derived"]["maxSuccessfulMs"]}ms。没有单独测连接池排队时间，不能把端到端最大耗时当最大排队时间。','',
      '## 服务资源与正确性','',
      '| 测量 | Java CPU P95（单核100%口径） | Java RSS 峰值 MB | DB连接峰值 | 采样锁等待最长s | Redis ping P95 ms |',
      '|---|---:|---:|---:|---:|---:|']
    for label,r in [('完整长测',full),('V13定向复测',fixed)]:
        samples=json.loads((OUT/r['stamp']/'resources.json').read_text());valid=[s for s in samples if 'monitorError' not in s]
        lines.append(f'| {label} | {percentile([s["cpu_percent"] for s in valid],.95)} | {max(s["rss_mb"] for s in valid)} | {max(s["connections"] for s in valid)} | {max(s["max_lock_wait_seconds"] for s in valid):.3f} | {percentile([s["redis_ping_ms"] for s in valid],.95)} |')
        r['_derived']['monitorErrors']=sum('monitorError' in s for s in samples)
        gcs=[s['gc'] for s in valid if s.get('gc') and s['gc'].get('GCT')]
        r['_derived']['sampledGcSecondsDelta']=round(float(gcs[-1]['GCT'])-float(gcs[0]['GCT']),3) if gcs else None
    lines+=['',f'采样间隔约10秒，短暂锁等待可能漏采；监控错误次数长测/短测为 {full["_derived"]["monitorErrors"]}/{fixed["_derived"]["monitorErrors"]}，采样窗口 GC 累计时间增量为 {full["_derived"]["sampledGcSecondsDelta"]}/{fixed["_derived"]["sampledGcSecondsDelta"]}秒。DB连接不是Hikari实际借出/等待队列；Redis ping不是会话操作端到端耗时。', '',
      f'完整长测期间审计总量从 {full["before"]["audit"]} 到 {full["after"]["audit"]}，增加 {full["after"]["audit"]-full["before"]["audit"]} 行；记录/决定/投递任务精确计数见原始 summary。期间有明确的浏览器验收，计数增量含这些额外操作，不全归属于压测脚本。', '',
      f'压测前后全部 {integrity["liveRecordsAcrossPilotsAndFullRun"]} 条实际压测记录已核对，{len(integrity["checks"])} 项完整性检查通过：每条创建和流程发起只有一条成功业务审计、实际审批有任务审计、无重复任务决定/请求键、单据与流程状态一致。并发授权专项另测撤权排队、锁后重鉴权、幂等和同版本竞争编辑。', '',
      f'已通过正式 API 关闭 {cleanup["closedPendingTestFlows"]} 条剩余容量测试待办、停用50个测试账号、恢复共享权限、关闭容量模型/流程运行资源。记录、配置及审计保留。没有删除公司数据。', '',
      '## 浏览器实验','',
      f'- PC门户冷新context12次：LCP P75 {browser["metrics"]["portal"]["lcpP75ms"]}ms，CLS最大 {browser["metrics"]["portal"]["clsMax"]:.4f}。',
      f'- H5冷新context12次：LCP P75 {browser["metrics"]["mobile"]["lcpP75ms"]}ms，CLS最大 {browser["metrics"]["mobile"]["clsMax"]}。390px桌面Chromium模拟、CPU4倍减速、下行4Mbps/上行1Mbps、80ms延迟。',
      f'- 常用切换各24次：消息 P95 {browser["metrics"]["switch-messages"]["p95ms"]}ms，门户 P95 {browser["metrics"]["switch-home"]["p95ms"]}ms。',
      f'- Event Timing实验记录P75 {browser["interactionEventDurationP75ms"]}ms，是代理观测，**不是真实用户 INP**；未做真手机或飞书WebView。',
      '- 生产静态构建、后端50人负载期间测量；受控样本量较小。设计器初开专项、大明细连续拖拽和生产跨网部署仍待专项。','',
      '## 证据与复现','',
      '- `20261022-124739/`：首轮失败证据；共享策略锁/任务候选N+1/结束任务竞争修复前。',
      '- `20261022-130049/`：修复后70秒预跑，不代表长测。',
      '- `20261022-130231/`：300秒预热+1800秒测量；原始summary、requests.jsonl、resources.json。',
      '- `20261022-134320/`：V13及代理修复后60秒预热+300秒测量；不可改名为完整验收。',
      '- `browser-lab/`：浏览器指标、原始采样及截图；`integrity.json`、`cleanup.json`为完整性和清理证据。',
      '- `source-manifest.json`：交付源码与构建产物SHA256；两个测量版本JAR哈希分别在原始summary。',
      '- 安装开发依赖，使用 `scripts/dev.py start` 与 `preview`；执行 `performance_prepare.py` → `performance_load.py` → `performance_integrity.py` → `performance_cleanup.py`。凭据仅存.local，不写命令行。禁止同跑修改共享授权或注入审计故障的验收。', '',
      '后续正式容量签收需在最终构建复做完整时长、拆分后台各端点、继续优化审计统计、收集真实连接池排队及生产手机/网络指标。保留本轮结果，不能通过放宽阈值或忽略异常替代验证。']
    (OUT/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    files=[]
    for folder in ['apps','packages','server/src','tests','scripts','contracts','dist']:
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.png','.jpg']:
                files.append({'path':p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    for name in ['server/target/xhc-server.jar','package-lock.json','server/pom.xml']:
        p=ROOT/name;files.append({'path':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    (OUT/'source-manifest.json').write_text(json.dumps({'date':'2026-10-22','files':files},indent=2),encoding='utf-8')
    print('Performance report and source manifest written')

if __name__=='__main__':main()
