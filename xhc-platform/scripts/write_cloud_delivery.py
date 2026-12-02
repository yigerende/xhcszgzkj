"""Generate a local, inspectable delivery page from retained verification evidence."""
from pathlib import Path
import json,html,sys
ROOT=Path(__file__).resolve().parents[1]

def main():
    perf=ROOT/'docs/verification/performance'/sys.argv[1]/'summary.json'
    result=json.loads(perf.read_text('utf8'))
    if result['measurementSeconds']<1800:raise RuntimeError('Use the retained full duration report')
    def e(v):return html.escape(str(v))
    labels={'documents':'文档列表','native-save':'云文档保存','list':'台账列表','save':'单据保存','submit':'流程提交','approve':'流程审批','admin-audit':'后台审计'}
    rows=''.join('<tr><td>'+label+'</td><td>'+e(result['metrics'][key]['p95_ms'])+' ms</td><td>'+e(result['metrics'][key]['count'])+'</td></tr>' for key,label in labels.items() if key in result['metrics'])
    evidence=[]
    for file,label in [('api.json','在线文档接口'),('native-browser.json','原生协作与移动端'),('office-browser.json','Office 真实编辑'),('office-publication.json','发布隔离与手机查看'),('native-boundaries.json','客户端身份与图片范围'),('native-catchup.json','大文档离线补同步保护'),('office-callback-contract.json','Office 回调一致性')]:
        d=json.loads((ROOT/'docs/verification/cloud-documents'/file).read_text('utf8'));checks=d if isinstance(d,list) else d['checks']
        if any(isinstance(c,dict) and not c.get('passed') for c in checks):raise RuntimeError('Failed evidence: '+file)
        evidence.append('<li>'+label+'：'+str(len(checks))+' 项检查通过</li>')
    image='../xhc-platform/docs/verification/cloud-documents/'
    page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>芯华超 · 在线文档交付说明</title><style>
    *{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#233854;font:15px/1.8 "Microsoft YaHei",sans-serif}header{background:#fff;border-bottom:1px solid #e1e8f1;padding:28px max(6vw,24px)}header strong{font-size:21px}header span{color:#7b8ca2;margin-left:20px;font-size:13px}main{max-width:1160px;margin:34px auto;padding:0 24px}h1{font-size:32px;line-height:1.4;margin:10px 0}h2{font-size:20px;margin:0 0 12px}h3{font-size:16px;margin:0 0 6px}.muted{color:#75879d}.intro{margin:0 0 24px}.pills{display:flex;gap:10px;flex-wrap:wrap;margin:20px 0}.pills span{border:1px solid #dce6f5;color:#3568b7;background:white;padding:5px 14px;border-radius:5px}.cards{display:grid;grid-template-columns:1fr 1fr;gap:20px}section,.card{background:#fff;border:1px solid #e0e7f0;border-radius:9px;padding:26px;margin-bottom:20px}p{margin:8px 0}a{color:#3568b7;text-decoration:none}a:hover{text-decoration:underline}.button{display:inline-block;color:white;background:#356bc3;border-radius:5px;padding:9px 19px;margin-right:10px}.button:hover{color:white}img{display:block;width:100%;border:1px solid #e1e7ef;border-radius:6px;margin-top:18px}table{width:100%;border-collapse:collapse}th,td{padding:11px 14px;border-bottom:1px solid #e7edf4;text-align:left}th{background:#f4f7fb;color:#72839a;font-size:13px}.note{background:#f5f8fd;border-left:3px solid #9ab7e4;padding:14px 18px;color:#627792}ul{padding-left:20px}footer{font-size:12px;color:#8a99ac;padding:16px 0 35px}@media(max-width:700px){.cards{grid-template-columns:1fr}main{padding:0 14px}h1{font-size:26px}section,.card{padding:20px}header span{display:block;margin:0}}
    </style><header><strong>芯华超 · 企业协同平台</strong><span>在线文档 / 本地开发交付 · 2026-10-27</span></header><main><p class="muted">DOCUMENT WORKSPACE</p><h1>云文档和 Office，统一进入文档中心</h1><p class="intro muted">保留独立员工门户和管理后台，共用分类、权限、版本与审计。</p><div class="pills"><span>原生云文档</span><span>Word / Excel / PPT</span><span>实时协作</span><span>权限与审计</span><span>PC + 独立 H5</span></div>
    <section><h2>直接体验</h2><p>文档中心点击「新建文档」，选择云文档、Word、Excel、PPT 或上传文件。新建默认本人私有，设置范围并发布后，同事才能看到正式内容。</p><p><a class="button" href="http://127.0.0.1:5173/documents">员工文档中心</a><a class="button" href="http://127.0.0.1:15174/documents">后台文档管理</a><a href="http://127.0.0.1:15175/m/documents">手机布局 ↗</a></p><p class="muted">以上地址是当前电脑的本地开发入口；其他设备访问需要正式服务器地址与 HTTPS。</p></section>
    <div class="cards"><div class="card"><h3>原生云文档 · Tiptap</h3><p>标题、列表、待办、图片、表格、目录和评论，支持双人同时编辑与自动合并。电脑和手机可编辑，历史修订只追加；恢复形成新草稿。</p></div><div class="card"><h3>Office · ONLYOFFICE Docs</h3><p>完整编辑 Word、Excel、PPT。真实保存回调生成系统文件版本，下载的是实际 Office 文件。当前社区版电脑编辑，手机在线查看。</p></div></div>
    <section><h2>企业文档工作区</h2><p class="muted">以下为运行系统截图，验收内容为明确标记的测试文档，不是公司经营数据。</p><img src="'''+image+'''native-pc-1366.png" alt="原生云文档编辑界面"><img src="'''+image+'''office-docx-saved.png" alt="Word 真实在线编辑"></section>
    <section><h2>权限和保存规则</h2><ul><li>查看、编辑、下载分开授权，管理员也不能跳过文档范围。</li><li>未发布修改保持草稿，普通同事继续看到已发布版本。</li><li>撤权后平台读取与保存被拒绝，编辑页面停止，并向 Office 服务发送停止编辑命令。</li><li>版本、发布、评论与管理操作留痕，通用审计不存正文或凭据。</li><li>「已保存到系统」以真实文件回传提交为依据；发布是单独操作。</li></ul></section>
    <section><h2>验证证据</h2><ul>'''+''.join(evidence)+'''</ul><p>另有文档中心 122 项、同步计划 58 项接口检查，PC/H5 文档及集成界面 15 项回归。</p><p><a href="../xhc-platform/docs/verification/cloud-documents/delivery.md">查看工程验收记录 ↗</a></p></section>
    <section><h2>50 人持续业务测量</h2><p>50 个独立账号，5 分钟预热 + 30 分钟测量。包含查询、真实保存、审批、消息、审计、同步计划和 5 名云文档编辑用户，权限与审计保持开启。</p><table><thead><tr><th>操作</th><th>P95</th><th>测量请求数</th></tr></thead><tbody>'''+rows+'''</tbody></table><p>意外错误：'''+e(len(result['unexpectedErrors']))+'''；正式测量吞吐：'''+e(result['throughputMeasured'])+''' 请求/秒。</p><p class="note">这是本机混合业务负载测量，不代表 50 人同时编辑 Office，也不代表真实手机或飞书环境。各性能目标、未达项、修复后的构建差异和复测以工程报告为准。</p><a href="../xhc-platform/docs/verification/performance/cloud-documents-report.md">完整性能报告与限制 ↗</a></section>
    <section><h2>部署边界</h2><p>ONLYOFFICE Community 采用 AGPL v3，官方推荐最多 20 名用户、移动网页编辑器不包含。正式 50 人同时 Office 协作或手机完整 Office 编辑，需要单独确定商业授权和服务容量。原生云文档的手机编辑不依赖该授权。</p><p>ERP、飞书专用同步/消息、Agent 执行、生产备份恢复和真机验收保持后续独立建设；文档中心之后继续营销管理（业务员）、人事管理（HR，含培训）、研发项目管理等业务模块；知识库、AI 助手、专家技能与 Agent 接入放最后（2026-10-27 用户纠正）。</p><a href="../xhc-platform/docs/cloud-document-operations.md">运行维护说明 ↗</a></section><footer>长期规则入口：<a href="项目总约束手册.md">项目总约束手册</a> · 工程 xhc-platform · 历史证据保留</footer></main></html>'''
    target=ROOT.parent/'方案/在线文档与集成中心-交付说明.html';target.write_text(page,'utf8');print(target)

if __name__=='__main__':main()
