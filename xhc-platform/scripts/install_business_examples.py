"""Install labelled, editable examples through audited APIs. Never overwrite existing configuration."""
import json,sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import ROOT,login,call
from audit import sql

def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    admin=login('admin')
    def req(method,path,body=None):
        r=call(admin,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=200:raise RuntimeError(path+' '+str(r.status_code)+' '+r.text[:250])
        return r.json()
    categories={}
    def category_id(kind):
        if kind not in categories:
            name='业务示例模型' if kind=='models' else '业务示例流程'
            existing=next((c for c in req('GET','/api/admin/engine-categories/'+kind+'?q='+name)['items'] if c['name']==name),None)
            if not existing:existing=req('POST','/api/admin/engine-categories/'+kind,dict(name=name,description='可编辑的业务示例，按公司实际业务调整',sortOrder=100,version=0))
            categories[kind]=existing['id']
        return categories[kind]
    def grant(id,roles=('ADMIN','EMPLOYEE')):
        x=req('GET','/api/admin/access/resources/'+id)
        req('PUT','/api/admin/access/resources/'+id,{**x['resource'],'rules':[{'subjectType':'ROLE','subjectId':role,'minLevel':0,'maxLevel':100,'includeDescendants':False} for role in roles]})
    def f(key,label,kind='text',required=False,width=1,**kw):return dict(key=key,label=label,type=kind,required=required,width=width,options=[],**kw)
    def model(id,name,fields,title='title',columns=None,filters=None):
        existing={m['id']:m for m in req('GET','/api/admin/models')}
        if id in existing:
            if not existing[id]['description'].startswith('业务示例模板'):raise RuntimeError('Refusing to overwrite existing '+id)
            return False
        schema={'titleField':title,'columns':2,'fields':fields,'view':{'columns':columns or [],'filters':filters or [],'sort':'number','direction':'DESC'}}
        req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':id,'name':name+'（示例）','description':'业务示例模板 · 用于演示配置与业务闭环，请按公司实际规则调整后另行发布。','schema':schema});req('POST','/api/admin/models/'+id+'/publish',{'version':1})
        for op in ['read','create','edit','delete']:grant('model:'+id+':'+op)
        return True
    def browser(id,source):
        if any(b['id']==id for b in req('GET','/api/admin/browsers')):return
        req('POST','/api/admin/browsers',{'id':id,'name':source[1]+'浏览框（示例）','enabled':True,'version':0,'definition':{'modelId':source[0],'modelVersion':1,'labelField':'title','columns':['code','title'],'searchFields':['code','title'],'conditions':[],'pageSize':20}});grant('browser:'+id+':use')
        scope=req('POST','/api/admin/model-security/'+source[0]+'/scopes',{'operation':'read','scope':'ALL'})['resourceId'];grant(scope)
    def ref(key,label,id,required=True):return f(key,label,'browser',required,config={'browserId':id,'version':1,'multiple':False})
    def detail():return f('items','业务明细','subtable',True,2,config={'fields':[ref('product','产品 / 物料','demo_product_browser'),f('quantity','数量','number',True),f('price','含税单价','money',True),f('amount','行金额','money',calculation={'op':'MULTIPLY','left':'quantity','right':'price','scale':2})]})
    sources=[('demo_customers','客户档案','DEMO-C001','示例客户 · 非真实客户'),('demo_suppliers','供应商档案','DEMO-S001','示例供应商 · 非真实供应商'),('demo_products','产品物料','DEMO-P001','示例芯片 · 非真实物料')]
    for id,name,code,title in sources:
        created=model(id,name,[f('title',name+'名称',required=True,width=2),f('code','编码',required=True),f('notes','说明','textarea',width=2)],columns=[{'field':'code','width':160}],filters=['code'])
        if created:req('POST','/api/models/'+id+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid5(uuid.NAMESPACE_DNS,id)),'data':{'title':title,'code':code,'notes':'仅用于演示浏览框选择，不是实际经营数据。'}})
    browser('demo_customer_browser',sources[0]);browser('demo_supplier_browser',sources[1]);browser('demo_product_browser',sources[2])
    total=f('total','单据合计','money',calculation={'op':'SUM','table':'items','field':'amount','scale':2})
    common=[f('handler','经办人','person',True),f('department','所属部门','department',True)]
    examples=[
      ('demo_sales_order','销售订单',[f('title','订单主题',required=True,width=2),ref('customer','客户','demo_customer_browser'),f('delivery_date','交付日期','date',True),*common,detail(),total,f('payment','付款约定','textarea',width=2),f('files','订单附件','attachment',width=2)],['customer','total','delivery_date']),
      ('demo_rd_request','研发申请',[f('title','项目名称',required=True,width=2),ref('customer','关联客户','demo_customer_browser',False),f('leader','项目负责人','person',True),f('department','研发部门','department',True),f('finish_date','计划完成','date',True),f('budget','预计预算','money',True),f('background','研发背景与目标','textarea',True,2),f('milestones','里程碑','subtable',False,2,config={'fields':[f('name','里程碑',required=True),f('due','计划日期','date',True),f('owner','负责人','person')]}),f('files','需求附件','attachment',width=2)],['customer','leader','budget']),
      ('demo_purchase_order','采购申请',[f('title','采购主题',required=True,width=2),ref('supplier','供应商','demo_supplier_browser'),f('need_date','需求日期','date',True),*common,detail(),total,f('reason','采购用途','textarea',True,2),f('files','采购附件','attachment',width=2)],['supplier','total','need_date'])
    ]
    for id,name,fields,columns in examples:
        created=model(id,name,fields,columns=[{'field':c,'width':180 if c!='total' else 140} for c in columns],filters=['title'])
        if created:
            scope=req('POST','/api/admin/model-security/'+id+'/scopes',{'operation':'read','scope':'DEPARTMENT'})['resourceId'];grant(scope)
        fid=id+'_approval'
        if not any(x['id']==fid for x in req('GET','/api/admin/flow-designs')):
            definition={'modelId':id,'modelVersion':1,'nodes':[{'id':'nmanager','name':'业务负责人审批（示例管理员）','approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{f['key']:'READ' for f in fields},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
            req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':name+'审批（示例）','definition':definition});req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':1});grant('flow:'+fid+':start')
    menus=req('GET','/api/admin/menus');top=next((m for m in menus if m['description']=='business-examples-v12' and m['kind']=='TOP_MENU'),None)
    if not top:
        id=req('POST','/api/admin/menus',{'name':'业务示例','kind':'TOP_MENU','parentId':None,'pageKey':None,'icon':'briefcase','sortOrder':80,'enabled':True,'minLevel':0,'description':'business-examples-v12','linkUrl':None})['id'];grant(id);top=req('GET','/api/admin/menus/'+id)
    for id,name in [(x[0],x[1]) for x in examples]+[(x[0],x[1]) for x in sources]:
        if not any(m['pageKey']=='model:'+id for m in menus):
            menu=req('POST','/api/admin/menus',{'name':name+'（示例）','kind':'SIDE_MENU','parentId':top['id'],'pageKey':'model:'+id,'icon':'layers','sortOrder':10,'enabled':True,'minLevel':0,'description':'业务示例模板，非真实经营台账','linkUrl':None})['id'];grant(menu)
    out={'models':[x[0] for x in examples],'sources':[x[0] for x in sources],'topMenu':top['id'],'notes':'No sales/purchase/R&D business records installed; source examples explicitly labelled.'}
    dest=ROOT/'docs/verification/business-enhancement';dest.mkdir(parents=True,exist_ok=True);(dest/'examples.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print('Business example templates installed; existing templates preserved.')

if __name__=='__main__':main()
