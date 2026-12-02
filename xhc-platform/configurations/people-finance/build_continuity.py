"""Reviewed v2 configuration upgrade. No domain runtime branching or live data."""
from build_manifest import *
models=deepcopy(models); actions=[]; flows=deepcopy(flows)
def action(mid,id,name,definition,roles):
 a=dict(id=id,name=name,modelId=mid,modelVersion=2,definition=definition,roles=roles);actions.append(a);return a
M={m['id']:m for m in models}
def add(mid,*fs):M[mid]['schema']['fields'].extend(fs)
def q(id,model,conditions,mappings=None,mode='ONE',empty='ERROR',**kw):return dict(id=id,name=kw.pop('name',id),modelId=model,version=2 if model in updated else 1,conditions=conditions,mappings=mappings or [],mode=mode,empty=empty,requireAll=True,**kw)
def c(field,source=None,value=None,op='EQ',**kw):return dict(field=field,op=op,**({'source':source} if source else {'value':value}),**kw)
def mp(target,field=None,op='VALUE',**kw):return dict(target=target,op=op,**({'field':field} if field else {}),**kw)
def serial(mid):M[mid]['schema']['serialization']={'group':'payroll_group','field':'group'}
def src(mid,*rules):M[mid]['schema']['recordSources']=list(rules)
def fields(mid):return {f['key']:f for f in M[mid]['schema']['fields']}
def whenclose(left,right):return dict(type='FIELD_COMPARE',left=left,right=right,op='EQ',when={'field':'status','value':'已关账'},message='应核算人数、已生成与已确认人数必须一致才能关账')
updated={'hr_profile','hr_onboarding','hr_probation','hr_transfer','hr_offboarding','pay_standard','pay_batch','pay_calculation','pay_result','pay_adjustment','pay_payment','pay_slip'}
add('hr_profile',f('group','工资组'),f('end_date','离职生效日期','date'))
M['hr_profile']['schema']['workspace']['sourceNotice']='人事审批可按生效日期更新关联档案。组织账号变更须单独配置并具备目录权限；飞书同步尚未接通。'
for mid in ['hr_onboarding','hr_probation','hr_transfer','hr_offboarding']:
 add(mid,ref('profile','关联员工档案','hr_profile'))
 M[mid]['schema']['constraints'].append(dict(type='REFERENCE_MATCH',reference='profile',source='person',target='person',message='办理员工必须与关联档案一致'))
 mapping={'status':VAL('离职' if mid=='hr_offboarding' else '在职')}
 if mid=='hr_onboarding':mapping.update(join_date=S('effective_date'),department=S('department'),position=S('position'))
 if mid=='hr_transfer':mapping.update(department=S('department'),position=S('position'))
 if mid=='hr_probation':mapping.update(employment=VAL('正式'))
 if mid=='hr_offboarding':mapping.update(end_date=S('effective_date'))
 aid=mid+'_apply_v2'
 action(mid,aid,'审批通过 · 按生效日期更新档案',dict(type='APPLY_CHANGE',placement='HOOK',targetReference='profile',targetVersion=2,effectiveDate='effective_date',fields=mapping),HR)
 M[mid]['schema']['workspace']['sourceNotice']='审批通过后按生效日期自动更新关联档案，办理任务显示成功或异常；版本冲突须核对后重新申请。组织账号变更默认不启用，可在后台动作中配置并按实际职责授权。'
 flow=next(x for x in flows if x['id']==mid+'_approval');flow['definition']['nodes'][-1]['hooks']={'after':[dict(id=aid,version=1)]}
# Salary standard selection is deliberately strict: one active standard covers the whole month.
serial('pay_standard')
M['pay_standard']['schema']['workspace']['sourceNotice']='核算按员工、工资组及当期有效期自动选取唯一标准。月中变薪或交叠标准会停止生成，须先确认分段计薪方案，不擅自按整月套用。'
for mid in ['pay_batch','pay_calculation','pay_result','pay_adjustment']:serial(mid)
add('pay_batch',f('status','批次状态','select',True,['核算中','已关账']),num('expected_count','应核算人数'),num('generated_count','已生成核算单'),num('confirmed_count','已确认人数'),money('confirmed_gross','已确认应发'),money('confirmed_net','已确认实发'),money('confirmed_cost','已确认企业成本'))
M['pay_batch']['schema']['presentation']['rules'].append(dict(id='initial_status_v2',conditions=[dict(field='status',op='EMPTY')],effects=[dict(type='SET',field='status',value='核算中')]))
M['pay_batch']['schema']['constraints'] += [whenclose('expected_count','generated_count'),whenclose('generated_count','confirmed_count'),locked(values=['已关账'])]
src('pay_batch',q('expected','hr_profile',[c('group','group'),c('status',value='在职')],[mp('expected_count',op='COUNT')],mode='AGGREGATE',empty='DEFAULT',name='工资组在职人员'),q('generated','pay_calculation',[c('batch','$record')],[mp('generated_count',op='COUNT')],mode='AGGREGATE',empty='DEFAULT',name='批次核算进度'),q('confirmed','pay_result',[c('batch','$record')],[mp('confirmed_count',op='COUNT'),*[mp('confirmed_'+k,k,op='SUM') for k in ['gross','net']],mp('confirmed_cost','company_cost',op='SUM')],mode='AGGREGATE',empty='DEFAULT',name='确认结果汇总'))
M['pay_batch']['schema']['workspace']['summaryFields']=['period','group','status','expected_count','generated_count','confirmed_count']
M['pay_batch']['schema']['workspace']['statusField']='status'
M['pay_batch']['schema']['workspace']['sourceNotice']='按当前工资组在职档案生成草稿，标准缺失或期间冲突整批拒绝。刷新汇总后核对遗漏与异常，所有人员确认后关账；已关账原批次不可改写。'
for key in ['status','expected_count','generated_count','confirmed_count']:M['pay_batch']['schema']['view']['columns'].append(dict(field=key,width=140))
M['pay_batch']['schema']['workspace']['views'][0]['columns']=['period','group','status','expected_count','generated_count','confirmed_count']
add('pay_calculation',f('group','工资组',required=True),calc('paid_tax_total','本年累计实扣税额','prior_tax + tax'))
fields('pay_calculation')['batch']['required']=True
fields('pay_calculation')['prior_basis']['label']='历史来源与本期差异核对依据'
fields('pay_calculation')['prior_taxable']['label']='本年以前累计税基（自动）'
fields('pay_calculation')['prior_tax']['label']='本年以前累计实扣税额（自动）'
add('pay_result',f('group','工资组',required=True),money('paid_tax_total','本年累计实扣税额'))
M['pay_result']['schema']['constraints']=[{**x,'actions':['pay_confirm_result_v2']} if x['type']=='CREATION_ACTION' else x for x in M['pay_result']['schema']['constraints']]
common=[c('person','person'),c('group','group'),c('status',value='启用')]
amounts=['base','post','allowance','social_self','fund_self','social_company','fund_company','exemption','special_deduct','other_tax_deduct']
src('pay_calculation',q('standard_values','pay_standard',common+[c('effective_from','period',op='LE',transform='MONTH_START'),c('effective_to','period',op='GE',transform='MONTH_END',allowEmpty=True)],[mp(k,k) for k in amounts]+[mp('department','department')],name='当期整月有效薪酬标准',message='当期无覆盖整月的启用标准；月中变薪请先核对分段计薪'),q('standard_overlap','pay_standard',common+[c('effective_from','period',op='LE',transform='MONTH_END'),c('effective_to','period',op='GE',transform='MONTH_START',allowEmpty=True)],[mp('standard',op='REFERENCE')],name='标准有效期交叠检查'),q('prior_result','pay_result',[c('person','person'),c('period','period',op='LT'),c('period','period',op='GE',transform='YEAR_START')],[mp('prior_taxable','cumulative_basis',default=0),mp('prior_tax','paid_tax_total',default=0)],mode='LAST',empty='DEFAULT',orderBy='period',name='同年度最近确认结果'),q('later_result','pay_result',[c('person','person'),c('period','period',op='GT')],mode='ASSERT_EMPTY',name='后续期间检查',message='已有后续期间确认结果，禁止倒序回补；请使用更正申请'),q('batch_open','pay_batch',[c('$id','batch'),c('status',value='核算中'),c('group','group'),c('period','period')],[mp('batch',op='REFERENCE')],name='核算批次开放检查',message='批次已关账或期间、工资组不匹配'),q('adjustments','pay_adjustment',[c('person','person'),c('apply_period','period'),c('apply_mode',value='下一期工资'),c('$approval',value='APPROVED')],[mp('adjustment','amount',op='SUM')],mode='AGGREGATE',empty='DEFAULT',name='已批准补发追扣'))
M['pay_calculation']['schema']['workspace']['sourceNotice']='保存与审批时重新读取有效标准、同年度最近确认结果及已批准补发追扣。无历史时累计从零开始；年中迁入的历史须先经专项确认，不可默认为全年零收入。飞书和税务申报未接通。'
# Result creation remains approval-only and atomic.
rs=fields('pay_result')
action('pay_calculation','pay_confirm_result_v2','核算复核通过 · 确认工资',dict(type='CREATE_RECORD',placement='HOOK',targetModel='pay_result',targetVersion=2,fields={**{k:S(k) for k in rs if k not in ['calculation','status']},'calculation':{'context':'RECORD'},'status':VAL('已确认')}),['ADMIN','PAYROLL_REVIEW'])
flow=next(x for x in flows if x['id']=='pay_calculation_approval');flow['definition']['nodes'][-1]['hooks']={'after':[dict(id='pay_confirm_result_v2',version=1)]}
action('pay_batch','pay_generate_v2','按在职人员生成核算草稿',dict(type='CREATE_BUNDLE',placement='DETAIL',confirm='按当前工资组在职档案生成草稿，缺标准、交叠或重复将整批停止。',conditions=[dict(field='status',op='EQ',value='核算中')],steps=[dict(id='drafts',targetModel='pay_calculation',targetVersion=2,draft=True,query=dict(modelId='hr_profile',version=2,filters={'group':S('group'),'status':VAL('在职')}),fields={'title':S('title'),'period':S('period'),'group':S('group'),'batch':{'context':'RECORD'},'person':ROW('person'),'policy_check':VAL('未核对')})]),PAY[:2])
for aid,name,status in [('pay_refresh_v2','刷新人数与金额汇总','核算中'),('pay_close_v2','核对完成 · 关闭批次','已关账')]:action('pay_batch',aid,name,dict(type='SET_FIELDS',placement='DETAIL',conditions=[dict(field='status',op='EQ',value='核算中')],fields={'status':VAL(status)},confirm='将重新核对人员和确认结果。'+('关账后不能修改原批次。' if status=='已关账' else '')),PAY[:2])
add('pay_adjustment',f('group','工资组',required=True),f('apply_mode','办理方式','select',True,['下一期工资','独立凭证办理']),f('apply_period','执行期间',required=True))
M['pay_adjustment']['schema']['constraints'].append(period('apply_period'))
M['pay_adjustment']['schema']['presentation']['rules'] += [dict(id='next_only_pay',conditions=[dict(field='apply_mode',op='EQ',value='下一期工资'),dict(field='kind',op='NE',value='补发'),dict(field='kind',op='NE',value='追扣')],effects=[dict(type='VALIDATE',field='kind',message='税额、社保更正须独立核对，不直接并入应发工资')])]
src('pay_adjustment',q('confirmed_period','pay_result',[c('person','person'),c('period','apply_period',op='GE')],mode='ASSERT_EMPTY',name='更正执行期间检查',message='执行期间或后续期间已确认，请选择尚未核算期间',when={'field':'apply_mode','value':'下一期工资'}))
M['pay_adjustment']['schema']['workspace']['sourceNotice']='补发/追扣经审批后按执行期间自动汇入核算，保留原确认结果；同一员工同一期间唯一核算。税额与社保差错须单独核对，不自动反向改写已申报历史。'
for link in M['pay_payment']['schema']['presentation']['dataLinks']:link['source']['version']=2
M['pay_slip']['schema']['constraints']=[{**x,'actions':['pay_publish_slip_v2']} if x['type']=='CREATION_ACTION' else x for x in M['pay_slip']['schema']['constraints']]
import build_manifest as original
payment_action=deepcopy(next(x for x in original.actions if x['id']=='pay_publish_slip'))
payment_action.update(id='pay_publish_slip_v2',modelVersion=2);payment_action['definition']['targetVersion']=2;actions.append(payment_action)
next(x for x in flows if x['id']=='pay_payment_approval')['definition']['nodes'][-1]['hooks']={'after':[dict(id='pay_publish_slip_v2',version=1)]}
# Useful sections, sparse template settings remain editable through the generic designer.
for mid in updated:
 item=M[mid];assert len(item['schema']['fields'])<=40,(mid,len(item['schema']['fields']))
 for fl in flows:
  if fl['definition']['modelId']==mid:
   fl['definition']['modelVersion']=2
   for node in fl['definition']['nodes']:node['fields']={f['key']:'READ' for f in item['schema']['fields']}
for mid in ['pay_calculation','pay_result']:
 p=M[mid]['schema']['presentation'];p['fields']={}
 for f1 in M[mid]['schema']['fields']:
  k=f1['key'];group='基本信息' if k in ['title','person','period','group','batch','standard','department','calculation'] else '累计与核算结果' if k in ['prior_taxable','prior_tax','gross','month_taxable','cumulative_basis','taxable','cumulative_tax','tax','net','company_cost','paid_tax_total'] else '核对说明' if k in ['prior_basis','policy_check','note','status'] else '工资与扣除'
  p['fields'][k]={'group':group}
manifest=dict(version=2,application='人事与工资连续核算增强',models=[M[k] for k in M if k in updated],actions=actions,flows=[x for x in flows if x['definition']['modelId'] in updated])
if __name__=='__main__':
 Path(__file__).with_name('continuity.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
 print(len(manifest['models']),len(actions),len(manifest['flows']))
