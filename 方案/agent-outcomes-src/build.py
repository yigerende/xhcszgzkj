"""Build a self-contained, offline company Agent plan and expert design library."""
import hashlib
import html
import json
from pathlib import Path
from roles import DEPARTMENTS, get_roles
from experts import build_expert, CREATION_RULE

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / '芯华超Agent-全部门岗位赋能目标与验收方案.html'
esc = html.escape

def para(label, text):
    return f'<div class="fact"><h4>{esc(label)}</h4><p>{esc(text)}</p></div>'

def table(headers, rows):
    return '<div class="table-wrap"><table><thead><tr>' + ''.join('<th>'+esc(x)+'</th>' for x in headers) + '</tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in r)+'</tr>' for r in rows) + '</tbody></table></div>'

def build():
    departments=[];templates=[];nav=[];options=[];number=0
    for dept in DEPARTMENTS:
        key,name,goal,owner,basis,refs=dept
        role_cards=[]
        for index,role in enumerate(get_roles(key)):
            number+=1
            expert=build_expert(dept,role,index)
            templates.append({k:v for k,v in expert.items() if k not in ('instructions','creation_request')})
            expert_id=expert['template_id']
            skill_table=table(['建议 Skill','负责的方法','状态'],[(s['id'],s['name'],s['state']) for s in expert['skills']])
            tool_table=table(['建议工具适配标识','能力与操作','接入状态'],[(t['name']+' / '+t['id'],t['operations'],t['state']) for t in expert['tools']])
            memory=''.join(para(k,v) for k,v in expert['knowledge_memory'].items())
            search=' '.join([name,*role.values(),expert['name'],expert['flow_candidates'],expert['knowledge_memory']['知识范围']])
            role_cards.append(f'''<article class="role-card" id="role-{number}" data-dept="{key}" data-search="{esc(search)}" data-template="{expert_id}">
<div class="role-heading"><span class="role-number">{number:02}</span><div><h3>{esc(role['role'])}</h3><p>{esc(role['problem'])}</p></div><span class="badge">待 AI 试点</span></div>
<div class="role-summary">{para('想解决什么',role['work'])}{para('最终拿到什么',role['deliver'])}</div>
<blockquote><span>员工可以这样提需求</span>{esc(role['prompt'])}</blockquote>
<details class="outcome"><summary>目标、效果与验收要求 <span>查看岗位落地标准</span></summary><div class="detail-content"><div class="two-col">{para('价值与衡量',role['effect'])}{para('专项验收样本',role['accept'])}{para('由谁决定',role['human'])}{para('实际验收结果','尚未接入真实 Agent 执行。这里是目标及建议验收标准，不是已达成收益；完成试点后填写证据、差异、签收人和日期。')}</div></div></details>
<details class="expert"><summary><span class="expert-mark">X</span> {esc(expert['name'])} · 创建模板 <span>指令 / 技能 / 工具 / 流程 / 知识记忆</span></summary><div class="detail-content">
<div class="template-toolbar"><div><b>{esc(expert['name'])}</b><small>{expert_id} · v1.0 设计稿</small></div><div class="actions"><button type="button" data-action="copy">复制创建指令</button><button type="button" data-action="txt">下载 TXT</button><button type="button" data-action="json">下载 JSON</button></div></div>
<p class="note">复制后可交给具备专家管理能力的 AI 协助创建；本页不安装工具、不发布专家。下列 Skill 和工具标识均为建议名称，实际绑定前须检查平台能力。</p>
<div class="two-col">{para('01 · 做什么',role['work'])}{para('岗位边界',expert['human_boundary'])}</div>
<h4 class="subhead">02 · 怎么做</h4><ol class="steps">{''.join('<li>'+esc(x)+'</li>' for x in expert['steps'])}</ol>{para('判断标准',expert['judgment'])}
<h4 class="subhead">03 · 用什么</h4>{skill_table}{tool_table}{para('关联业务流程',expert['flow_candidates']+'。这是流程候选名称；请在后台选择并绑定已发布流程及版本，实际 ID 留空。没有对应定义时先用通用配置补齐。')}
<h4 class="subhead">04 · 交付什么</h4>{para('格式与详细程度',expert['output'])}{para('岗位验收要求',expert['acceptance'])}
<h4 class="subhead">05 · 知识与记忆</h4><div class="two-col">{memory}</div>
<details class="prompt-detail"><summary>查看完整专家系统指令 <span>可复制、可选中文字</span></summary><pre class="prompt" tabindex="0">{esc(expert['instructions'])}</pre></details>
<p class="note">还需填写：真实知识范围、模型/流程版本、可用工具、允许操作、审核负责人、记忆保留策略。凭据仅选后台安全引用；模板不携带密钥。</p>
</div></details></article>''')
        ref_links=' '.join(f'<a href="#source-{n}">[{n:02}]</a>' for n in refs)
        departments.append(f'''<section class="department" id="dept-{key}" data-department="{key}"><div class="section-heading"><div><span class="eyebrow">DEPARTMENT PLAYBOOK</span><h2>{esc(name)}</h2><p>{esc(goal)}</p></div><span class="count-pill">{len(role_cards)} 个岗位模板</span></div><div class="department-note"><p><b>业务基础：</b>{esc(basis)}</p><p><b>验收负责人：</b>{esc(owner)} <span class="refs">依据 {ref_links}</span></p></div>{''.join(role_cards)}</section>''')
        nav.append(f'<a href="#dept-{key}" data-pick="{key}"><span>{esc(name)}</span><b>{len(role_cards)}</b></a>')
        options.append(f'<option value="{key}">{esc(name)}</option>')
    assert number==47 and len({t['template_id'] for t in templates})==47
    sources=json.loads((HERE/'sources.json').read_text('utf-8'))
    source_items=[]
    for item in sources:
        n=item['no']; path=item['path']
        note=''
        if n==7: note=' · 非业务示例，排除业务结论'
        elif n in (4,11): note=' · 同源原型'
        elif n in (6,28): note=' · 历史方案，有后续规则覆盖'
        elif n in (30,31): note=' · 同一设计的 HTML / Markdown 版本'
        elif n in (8,9): note=' · 历史验证范围，非当前 Agent 实测'
        source_items.append(f'<li id="source-{n}"><span>{n:02}</span><div>{esc(path)}<small>{esc(note or "方案或交付说明；按正文注明的日期与范围解释")}</small></div></li>')
    source_items.append('<li id="source-dialogue"><span>59</span><div>会话「Agent专家理解」<small>2026-11-02，已完整读取全部 5 个回合及回合内追加消息；专家配置、对话创建、反馈沉淀、新会话验证。会话里的第三方说明不是本轮重新联网实测。</small></div></li>')
    data=json.dumps(templates,ensure_ascii=False).replace('<','\\u003c')
    content=(HERE/'page.html').read_text('utf-8')
    for key,value in {'STYLE':(HERE/'style.css').read_text('utf-8'),'SCRIPT':(HERE/'app.js').read_text('utf-8'),'NAV':''.join(nav),'OPTIONS':''.join(options),'DEPARTMENTS':''.join(departments),'SOURCES':''.join(source_items),'DATA':data,'CREATION_RULE':esc(CREATION_RULE)}.items():
        content=content.replace('@@'+key+'@@',value)
    assert '@@' not in content
    OUTPUT.write_text(content,'utf-8')
    print(json.dumps({'output':str(OUTPUT),'departments':len(DEPARTMENTS),'roles':number,'expert_templates':len(templates),'source_files':len(sources),'bytes':OUTPUT.stat().st_size,'sha256':hashlib.sha256(OUTPUT.read_bytes()).hexdigest()},ensure_ascii=False))

if __name__=='__main__':build()
