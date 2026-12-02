"""Editable reference policy and job templates, not fabricated employee performance."""
import sys,json,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
import performance_management_acceptance as api
FILE=ROOT/'.local/performance-reference.json'
state=json.loads(FILE.read_text('utf-8')) if FILE.exists() else {}
def create(key,mid,data):
 if key in state:return api.req('GET',f'/models/{mid}/records/'+state[key]['id'],user='demo_hr')
 r=api.req('POST',f'/models/{mid}/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,draft=False),user='demo_hr')
 state[key]={'id':r['id'],'model':mid};FILE.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8');return r
def main():
 scheme=create('scheme','pm_scheme',dict(title='通用绩效参考方案 · 上线前确认',code='PM-REFERENCE-2026',method='KPI + 目标管理',audience='电源方案研发、销售、采购仓储及职能岗位；正式范围由 HR 确认。',rules='总分 100；主管按目标权重逐项评分。员工自评、协作反馈为事实参考；HR 复核、委员会校准发布。不默认强制分布。',bonus_policy='奖金基数由财务确认；系数为待确认样例，不构成公司已生效薪资政策。',self_weight=0,manager_weight=100,status='草稿'))
 for name,lo,hi,k,meaning in [('A',90,100,1.2,'超出预期，主要目标高质量完成'),('B',80,89.99,1,'达到预期，目标总体完成'),('C',60,79.99,.8,'部分达到预期，需要明确改进计划'),('D',0,59.99,0,'未达到预期，需辅导与重新评估')]:create('grade:'+name,'pm_grade',dict(title='参考 '+name+' 级 · 待确认',scheme=api.ref(scheme),grade=name,minimum=lo,maximum=hi,coefficient=k,meaning=meaning+'；仅为可调整参考标准。',status='草稿'))
 specs=[('研发工程师',[('方案开发与交付','业绩成果',35,'按确认的项目计划完成方案设计与交付'),('验证质量与可靠性','质量交付',30,'按评审标准完成电气、温升与可靠性验证'),('问题闭环与技术沉淀','学习成长',20,'缺陷按期闭环并形成可复用技术文档'),('跨部门协作','协作能力',15,'需求和风险及时同步，客户问题有反馈')]),('销售业务员',[('销售目标达成','业绩成果',40,'按确认的目标与销售台账核对，区分订单和收入'),('客户开发与维护','客户服务',25,'有效客户与重点客户推进有 CRM 记录'),('回款与风险管理','效率成本',20,'按应收与回款核对，重大风险及时报告'),('需求协同质量','协作能力',15,'研发立项需求完整，跟进与交付协同清晰')]),('采购与仓库',[('采购交付保障','业绩成果',30,'采购按期交付及异常闭环'),('库存准确与呆滞改善','效率成本',30,'盘点差异可追溯，呆滞处理按计划推进'),('供应商与物料质量','质量交付',25,'不良物料、供应商问题处理有依据'),('流程合规与协作','协作能力',15,'出入库单据完整、账实核对清晰')]),('职能与人事',[('重点工作完成','业绩成果',40,'按期完成确认的职能目标'),('服务质量与准确性','质量交付',25,'业务办理准确，服务反馈有依据'),('流程改善与效率','效率成本',20,'改善事项形成可验证成果'),('协同与人才培养','学习成长',15,'培训与协作任务按计划完成')])]
 for job,targets in specs:
  rows=[]
  for i,(name,kind,weight,target) in enumerate(targets):
   code='REF-'+str(specs.index((job,targets))+1)+'-'+str(i+1)
   indicator=create('indicator:'+code,'pm_indicator',dict(title=name+' · 参考指标',code=code,kind=kind,method='MBO 目标',unit='按目标约定',definition=target,scoring='目标确认时写明验收标准。主管按 0–100 分评价，逐项提供业务事实，禁止凭印象打分。',source='业务台账核对',status='启用'))
   rows.append(dict(code=code,indicator=api.ref(indicator),objective=name,weight=weight,target=target,due='2026-12-31'))
  create('template:'+job,'pm_template',dict(title=job+' · 岗位目标参考',job=job,items=rows,alignment='请按本期业务安排调整指标目标、权重和截止日，与主管共同确认后提交。',status='启用'))
 print('Prepared editable reference scheme, four draft grades, 16 indicators and four job templates. No employee scores or payroll seeded.')
if __name__=='__main__':main()
