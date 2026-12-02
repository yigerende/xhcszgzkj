"""Render the engineering delivery note into a self-contained local HTML guide."""
from pathlib import Path
import html,re

ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'docs/engine-enhancement.md').read_text(encoding='utf-8')
def inline(value):
    value=html.escape(value)
    value=re.sub(r'`([^`]+)`',r'<code>\1</code>',value)
    value=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',value)
    def link(match):
        label,target=match.groups()
        if not target.startswith(('https://','http://','#')):target='../xhc-platform/docs/'+target
        return '<a href="'+target+'">'+label+'</a>'
    return re.sub(r'\[([^\]]+)\]\(([^)]+)\)',link,value)

parts=[];navigation=[];lines=source.splitlines();i=0;section=0
while i<len(lines):
    line=lines[i]
    if not line.strip() or line.startswith('# '):i+=1;continue
    if line.startswith('## '):
        if section:parts.append('</section>')
        section+=1;title=line[3:];navigation.append(f'<a href="#section-{section}"><span>{section:02d}</span>{html.escape(title)}</a>')
        parts.append(f'<section id="section-{section}"><div class="eyebrow">IMPLEMENTATION / {section:02d}</div><h2>{html.escape(title)}</h2>');i+=1;continue
    if line.startswith('```'):
        code=[];i+=1
        while i<len(lines) and not lines[i].startswith('```'):code.append(lines[i]);i+=1
        parts.append('<pre>'+html.escape('\n'.join(code))+'</pre>');i+=1;continue
    if line.startswith('|'):
        rows=[]
        while i<len(lines) and lines[i].startswith('|'):
            if not re.match(r'^\|[\s:|\-]+\|$',lines[i]):rows.append([inline(c.strip()) for c in lines[i].strip('|').split('|')])
            i+=1
        parts.append('<div class="table-scroll"><table>'+''.join('<tr>'+''.join(('<th>' if n==0 else '<td>')+c+('</th>' if n==0 else '</td>') for c in row)+'</tr>' for n,row in enumerate(rows))+'</table></div>');continue
    if line.startswith('- '):
        items=[]
        while i<len(lines) and lines[i].startswith('- '):items.append('<li>'+inline(lines[i][2:])+'</li>');i+=1
        parts.append('<ul>'+''.join(items)+'</ul>');continue
    parts.append('<p>'+inline(line)+'</p>');i+=1
if section:parts.append('</section>')
gallery=''.join(f'<figure><img loading="lazy" src="../xhc-platform/docs/verification/engine-enhancement/{name}" alt="{caption}"><figcaption>{caption} · 本机实际运行页面，数据为验收夹具</figcaption></figure>' for name,caption in [('node-hooks-1366.png','流程节点与独立动作'),('script-studio-admin.png','版本化脚本工作台'),('action-studio-1366.png','业务按钮与条件配置'),('form-tabs-pc.png','员工表单页签与明细')])
document='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>芯华超 · 引擎增强落地与使用说明</title><style>
:root{--blue:#385fba;--ink:#223955;--muted:#71839e;--line:#e1e8f2}*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:30px}body{overflow-wrap:anywhere;margin:0;background:#f3f6fb;font:14px/1.95 "Microsoft YaHei",system-ui,sans-serif;color:var(--ink)}aside{position:fixed;inset:0 auto 0 0;width:260px;background:#15243c;color:#b8c7e0;padding:34px 22px;overflow:auto}aside strong{color:white;font-size:22px;letter-spacing:2px}aside small{display:block;font-size:11px;color:#8299bd;margin:4px 0 34px;letter-spacing:2px}aside a{display:flex;gap:12px;padding:10px 8px;font-size:12px;color:#c4d0e2;text-decoration:none;border-bottom:1px solid #ffffff0a}aside a:hover{color:white;background:#ffffff09}aside span{color:#6a86b2;font-size:10px}main{margin-left:260px;padding:36px 42px 70px;max-width:1510px}.hero{padding:36px 40px;background:#fff;border:1px solid var(--line);border-top:4px solid var(--blue);border-radius:10px}.eyebrow{font-size:10px;color:#7b97bc;letter-spacing:2px}.hero h1{font-size:30px;margin:12px 0 14px;letter-spacing:1px}.hero p{color:var(--muted);max-width:850px;margin:0}.badge{display:inline-block;background:#edf5f0;color:#53846a;font-size:11px;padding:4px 11px;border-radius:20px;margin:18px 8px 0 0}.badge.blue{background:#edf2fc;color:#5d7caf}.summary{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:22px 0}.summary article{padding:20px 22px;background:white;border:1px solid var(--line);border-radius:8px}.summary b{display:block;font-size:22px;color:#355584}.summary span{font-size:12px;color:var(--muted)}section{padding:32px 38px;background:white;border:1px solid var(--line);border-radius:10px;margin:22px 0;scroll-margin-top:28px}h2{font-size:21px;margin:8px 0 22px}p{margin:12px 0}li{padding:5px 0}ul{padding-left:20px}a{color:var(--blue)}code{font:12px Consolas,monospace;color:#50698d;background:#f2f5fa;padding:2px 5px;border-radius:4px;overflow-wrap:anywhere}pre{font:12px/1.8 Consolas,monospace;color:#dae7fa;background:#17283f;padding:24px;border-radius:8px;white-space:pre-wrap;overflow-wrap:anywhere}.table-scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:12px}td,th{padding:13px 15px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}th{background:#f2f6fc;color:#6b83a5}td:first-child{width:30%;font-weight:600}figure{margin:24px 0 36px}figure img{width:100%;border:1px solid var(--line);border-radius:8px}figcaption{font-size:11px;color:#91a1b9;margin-top:9px}.foot{color:#91a1b9;font-size:11px;text-align:center}.links{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}.links a{padding:8px 15px;border:1px solid #dce5f2;text-decoration:none;border-radius:5px;font-size:12px}.callout{border-left:3px solid #7090c8;background:#f4f7fc;padding:15px 20px;margin:16px 0;color:#60799b;font-size:12px}@media(max-width:1000px){aside{width:210px;padding:25px 16px}main{margin-left:210px;padding:22px}.summary{grid-template-columns:repeat(2,1fr)}section,.hero{padding:25px}}@media(max-width:700px){aside{position:static;width:auto;padding:20px}aside nav{display:none}aside small{margin-bottom:0}main{margin:0;padding:16px}.hero h1{font-size:24px}section,.hero{padding:20px}.summary{gap:10px}.summary article{padding:16px}td:first-child{width:35%}}@media print{aside,.links{display:none}main{margin:0;padding:0}section{break-inside:auto;border:0}body{background:white}figure{break-inside:avoid}}
</style></head><body><aside><strong>芯华超</strong><small>ENGINEERING DELIVERY</small><nav>'''+''.join(navigation)+'''<a href="#screens"><span>UI</span>实际运行页面</a></nav></aside><main><header class="hero"><div class="eyebrow">XHC / ENTERPRISE PLATFORM / 2026.10.22</div><h1>流程与建模引擎<br>增强落地与使用说明</h1><p>从动态审批人、节点独立模板，到条件联动、隔离脚本和可靠接口动作。员工电脑端、移动端与管理后台共享同一份业务规则和审计体系。</p><span class="badge">实际工程功能</span><span class="badge blue">V14–V19 追加迁移</span><span class="badge blue">PC / H5 共用引擎</span><div class="links"><a href="http://127.0.0.1:15174/workflows">打开流程管理 ↗</a><a href="http://127.0.0.1:15174/models">打开建模管理 ↗</a><a href="http://127.0.0.1:5173/">打开员工门户 ↗</a><a href="../xhc-platform/docs/engine-enhancement-progress.md">验收与实施记录</a></div></header><div class="summary"><article><b>18 类</b><span>审批来源与组织关系</span></article><article><b>3 种</b><span>或签 / 会签 / 依次办理</span></article><article><b>17 类</b><span>表单与按钮生命周期</span></article><article><b>统一审计</b><span>配置、授权、操作与执行</span></article></div>'''+''.join(parts)+'''<section id="screens"><div class="eyebrow">ACTUAL APPLICATION</div><h2>实际运行页面</h2><p>以下截图来自生产构建的本机验收页面，保持已确认的企业蓝白样式。</p>'''+gallery+'''</section><p class="foot">芯华超自研 Agent 全供应链系统 · 本地工程交付说明 · 生产上线与外部系统接入另行验收</p></main></body></html>'''
output=ROOT.parent/'方案/引擎增强落地与使用说明.html'
output.write_text(document,encoding='utf-8')
print(output)
