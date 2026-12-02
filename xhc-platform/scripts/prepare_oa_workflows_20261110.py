"""Offline conversion of reviewed, read-only OA snapshots. Never contacts the old OA."""
import base64
import collections
import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.local/oa-workflow-import-20261110'

def load(name):
    return json.loads((OUT / (name + '.json')).read_text('utf-8'))

def text(value):
    value = str(value or '')
    if value.startswith('base64_'):
        value = base64.b64decode(value[7:]).decode('utf-8')
    return html.unescape(re.sub(r'<[^>]*>', '', value)).strip()

def field_key(fid):
    return 'f' + str(fid)

def make_field(raw, mappings, pending):
    fid, ht, ty = raw['id'], raw['fieldhtmltype'], raw['type']
    kind = {'1':'text','2':'textarea','4':'boolean','5':'select','6':'attachment','7':'section','9':'location'}.get(ht, 'browser')
    if ht == '1' and ty != '1': kind = 'number'
    if ht == '5' and ty == '3': kind = 'multiselect'
    if ht == '3': kind = {'1':'person','4':'department','2':'date','19':'time','403':'month','290':'datetime'}.get(ty, 'browser')
    f = dict(key=field_key(fid), label=text(raw['fieldlabelspan']), type=kind, required=False, width=2 if kind in ('textarea','attachment','section') else 1, options=[])
    if kind == 'browser':
        f['config'] = {'unbound':True, 'multiple':ty in ('17','37','152','162','170')}
        pending.append(f"{f['label']}：{text(raw['typespan'])}浏览来源待关联")
    if kind in ('select','multiselect'):
        options = load('field-'+fid+'-select')['datas']
        names = {}
        for o in options:
            label = text(o['option'])
            if not label: label = '未命名选项（源ID '+o['id']+'）'
            if label in names.values(): label += '（源ID '+o['id']+'）'
            names[o['id']] = label
            # Existing definitions retain disabled options in source metadata; new forms cannot select them.
            if str(o.get('unuse','0')) != '1': f['options'].append(label)
        mappings[fid]['options'] = names
        if not f['options']:
            f['config'] = {'unbound':True}
            pending.append(f"{f['label']}：源系统未配置有效选项")
    mappings[fid].update(key=f['key'], type=kind, label=f['label'])
    return f

def expr(raw, mappings, owners):
    if raw.get('childrens'):
        return {'match':'ANY' if raw.get('relationString','').strip()=='OR' else 'ALL', 'conditions':[expr(x,mappings,owners) for x in raw['childrens']]}
    fid = str(raw.get('datafield'))
    if fid not in mappings or mappings[fid]['table']!='main':
        return {'pending':'源条件引用系统/明细字段：'+str(raw.get('datafieldlabel',fid))}
    f = mappings[fid]
    if raw.get('valuetype',1)!=1 or raw.get('elementvalue2'):
        return {'pending':'源条件涉及动态取值或双边比较：'+str(raw.get('datafieldlabel',fid))}
    op = {1:'GT',2:'GE',3:'LT',4:'LE',5:'EQ',6:'NE',7:'IN',8:'NOT_IN'}.get(raw.get('compareoption1'))
    if not op:return {'pending':'源比较方式待确认：'+str(raw.get('datafieldlabel',fid))}
    value = raw.get('elementvalue1','')
    if f['type'] in ('select','multiselect'):
        ids = value.split(',')
        if any(i not in f.get('options',{}) for i in ids):return {'pending':'源选项已不可用：'+f['label']}
        values=[f['options'][i] for i in ids];value=values if op in ('IN','NOT_IN') else values[0]
    elif f['type'] in ('number','money'):
        try:value=float(value)
        except ValueError:return {'pending':'源数值条件待配置：'+f['label']}
    elif f['type']=='boolean':value=value=='1'
    elif f['type']=='person':
        ids=value.split(',')
        if any(i not in owners for i in ids):return {'pending':'源人员条件尚未关联：'+f['label']+' '+str(raw.get('elementtext1',''))}
        values=[owners[i] for i in ids];value=values if op in ('IN','NOT_IN') else values[0]
    elif f['type'] in ('browser','department'):
        return {'pending':'源浏览对象条件尚未关联：'+f['label']+' '+str(raw.get('elementtext1',''))}
    elif op in ('IN','NOT_IN'):value=value.split(',')
    return {'field':f['key'],'op':op,'value':value}

def mode(row):
    yes=lambda k:str(row.get(k)) in ('1','3')
    return 'HIDDEN' if not yes('isView') else ('REQUIRED' if yes('isMandatory') else 'EDIT') if yes('isEdit') else 'READ'

def main():
    owners=json.loads((ROOT/'.local/oa-crm-import-20261110/owner-map.json').read_text('utf-8'))['mapping']
    plan={'source':'weaver_oa','period':{'from':'2026-01-01','to':'2026-11-10','basis':'request creation date'},'excludedWorkflowIds':['1','140'],'preserveExisting':True,'items':[]}
    for w in load('selected-workflows'):
        wid=w['randomFieldId'];fid=w['formId'];name=w['workflowname'];g=load('wf-'+wid+'-graph');xml=ET.fromstring(load('wf-'+wid+'-xml')['xml']);rows=load('form-'+fid+'-fields')
        mappings={f['id']:{'sourceId':f['id'],'sourceName':f['fieldName'],'table':'main' if f['viewtype']=='0' else 'detail'+re.search(r'\d+',f['viewtypespan']).group()} for f in rows}
        fields=[];tables=collections.OrderedDict();pending=[]
        for r in rows:
            f=make_field(r,mappings,pending)
            table=mappings[r['id']]['table']
            if table=='main':fields.append(f)
            else:tables.setdefault(table,[]).append(f)
        fields.insert(0,dict(key='request_title',label='流程标题',type='text',required=True,width=2,options=[]))
        for table,children in tables.items():fields.append(dict(key=table,label='明细表 '+table[6:],type='subtable',required=False,width=2,options=[],config={'fields':children}))
        presentation={'title':name,'columns':2,'horizontalPadding':32,'mobileHorizontalPadding':12,'density':'comfortable','labelPosition':'top','fields':{},'groupDisplay':'tabs'}
        for r in rows:
            f=mappings[r['id']]
            if f['table']=='main':presentation['fields'][f['key']]={'group':text(r.get('groupname')) or '业务信息','help':'源字段：'+r['fieldName']+' · '+text(r['typespan'])}
        schema={'titleField':'request_title','columns':2,'fields':fields,'presentation':presentation}
        node_types={x.get('nodeId'):x.get('nodeType') for x in xml.iter('mxCell') if x.get('nodeId')}
        node_map={nid:'napplication' if ty=='0' else 'narchive' if ty=='3' else 'n'+nid for nid,ty in node_types.items()}
        d={'modelId':'oa_form_'+wid,'modelVersion':1,'nodes':[],'connections':[],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS'],'preparation':[]}
        def issue(key,detail):
            d['preparation'].append({'id':key,'detail':detail[:2000].strip(),'resolved':False})
        issue('associations','本批仅迁移流程结构与字段。浏览来源、字段联动、前后接口、业务动作及发起/办理权限暂不接；完成配置并验证后发布。')
        if pending:issue('browser_sources','待关联字段：'+'；'.join(pending))
        node_permissions={}
        for nid,source in g['nodeDatas'].items():
            nname=text(source['name']);permissions=load('node-'+nid+'-fields');node_permissions[nid]=permissions
            pm={str(x['filedId']):mode(x) for x in permissions['fieldInfoList']}
            rights={'request_title':'REQUIRED' if node_types[nid]=='0' else 'READ'}
            for r in rows:
                m=mappings[r['id']]
                if m['table']=='main':rights[m['key']]=pm.get(r['id'],'HIDDEN')
            for table,children in tables.items():
                modes={pm.get(f['key'][1:],'HIDDEN') for f in children}
                rights[table]='HIDDEN' if modes=={'HIDDEN'} else 'EDIT' if modes&{'EDIT','REQUIRED'} else 'READ'
            operator_rows=[]
            for group in source.get('operatorGroups',[]):operator_rows.extend(load('operators-'+group['id'])['rows'])
            source_text='；'.join(text(r.get('typespan'))+'：'+text(r.get('objidspan'))+' '+text(r.get('signorderspan')) for r in operator_rows) or '源系统未配置办理人'
            sources=[];complex_source=False
            for r in operator_rows:
                typ=r.get('type');s=None
                if r.get('conditioncnspan') not in ('','{}',None) or r.get('signorder')=='3':complex_source=True
                if typ=='17':s={'type':'APPLICANT','id':'','includeDescendants':False}
                elif typ=='3':
                    ids=re.findall(r'openhrm\(\s*[\'\"]?(\d+)',r.get('objidspan',''))
                    if len(ids)==1 and ids[0] in owners:s={'type':'USER','id':owners[ids[0]],'includeDescendants':False}
                elif typ=='5' and r.get('objid') in mappings and mappings[r['objid']]['type']=='person' and mappings[r['objid']]['table']=='main':s={'type':'FORM_PERSON','id':'','includeDescendants':False,'field':mappings[r['objid']]['key']}
                if s:sources.append(s)
                else:complex_source=True
            node={'id':node_map[nid],'name':nname,'kind':'HANDLE' if node_types[nid]=='2' else 'APPROVAL','approvalMode':'ALL' if operator_rows and all(r.get('signorder')=='1' for r in operator_rows) else 'ANY','approver':{'type':'UNASSIGNED','id':'','includeDescendants':False,'note':source_text[:2000].strip()},'condition':None,'fields':rights,'before':[],'after':['RECORD_CHECKPOINT']}
            if len(sources)==1 and not complex_source:node['approver']=dict(sources[0],note=source_text[:2000].strip())
            elif len(sources)>1 and not complex_source and len(sources)<=11:
                node['approver']=dict(sources[0],note=source_text[:2000].strip());node['approverPolicy']={'additionalSources':sources[1:]}
            else:issue('operators_'+nid,nname+'办理来源待关联：'+source_text)
            # Preserve per-node main-field rights. Detail-column rights and original hook semantics require review before release.
            if tables:issue('detail_'+nid,nname+'：核对明细列权限及新增/删除行控制；完整源权限已保存到迁移对照文件。')
            if any(source.get(k)=='true' for k in ('hasNodeBefAddOpr','hasNodeAftAddOpr','hasNodeForFie')):issue('actions_'+nid,nname+'：源节点存在前后操作或字段设置，按本轮范围暂不接。')
            if node_types[nid] in ('0','3'):
                node['approver']={'type':'APPLICANT','id':'','includeDescendants':False,'note':source_text[:2000].strip()};node['kind']='APPROVAL';d['application' if node_types[nid]=='0' else 'archive']=node
            else:d['nodes'].append(node)
        links=load('wf-'+wid+'-links')
        for link in links['datas']:
            lid=str(link['id']);condition=None
            if link['id'] in links.get('conditionsCheck',[]):
                rules=load('link-'+lid+'-rules');items=[]
                for r in rules['rows']:
                    rid=r.get('ruleid')
                    if rid:items.append(expr(load('rule-'+rid)['data'],mappings,owners))
                condition={'match':'ANY' if rules['meta'].get('ruleRelationship')==2 else 'ALL','conditions':items} if items else {'pending':'源出口有条件标记，但未返回可转换规则'}
            d['connections'].append({'id':'e'+lid,'name':text(link['linkname']),'from':node_map[str(link['nodeid'])],'to':node_map[str(link['descnode'])],'condition':condition})
        if any(n>1 for n in collections.Counter(e['from'] for e in d['connections']).values()):issue('route_review','核对条件出口的互斥性：本系统连线编排要求恰好命中一个出口；不将无条件出口擅自改为默认分支。')
        # Topological order makes the node list stable without changing any connections.
        ordered=[];seen={'napplication'}
        while len(ordered)<len(d['nodes']):
            ready=[n for n in d['nodes'] if n['id'] not in seen and all(e['from'] in seen for e in d['connections'] if e['to']==n['id'])]
            if not ready:raise ValueError('Not a DAG: '+wid)
            for n in ready:ordered.append(n);seen.add(n['id'])
        d['nodes']=ordered
        plan['items'].append({'sourceWorkflowId':wid,'sourceFormId':fid,'name':name,'category':text(w['workflowtypespan']),'yearCount':w['yearCount'],'model':{'id':d['modelId'],'name':name+'表单','description':'源 OA 流程 '+wid+' / 表单 '+fid+'；2026 年使用流程的结构迁移，关联暂不接。','schema':schema},'flow':{'id':'oa_wf_'+wid,'name':name,'definition':d},'fieldMapping':mappings,'sourceNodePermissions':node_permissions,'sourceNodeIds':node_map})
    assert len(plan['items'])==48 and sum(len(x['fieldMapping']) for x in plan['items'])==1664
    (OUT/'import-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({'flows':len(plan['items']),'sourceFields':sum(len(x['fieldMapping']) for x in plan['items']),'nodes':sum(len(x['sourceNodeIds']) for x in plan['items']),'edges':sum(len(x['flow']['definition']['connections']) for x in plan['items']),'categories':len({x['category'] for x in plan['items']})},ensure_ascii=False))

if __name__=='__main__':main()
