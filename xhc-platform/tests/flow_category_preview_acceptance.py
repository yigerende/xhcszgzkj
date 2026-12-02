"""Local directory/preview authorization and pagination; no business records created."""
import json,secrets,sys,uuid
from urllib.parse import urlencode
from smoke import ROOT,login,call,client,check,checks
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows

OUT=ROOT/'docs/verification/flow-category-preview';OUT.mkdir(parents=True,exist_ok=True)
a=None;user='fcpreview_'+uuid.uuid4().hex[:9];created=False;granted=[]

def req(method,path,body=None,session=None,status=200):
    r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}))
    assert r.status_code==status,(path,r.status_code,r.text[:300])
    return r.json() if r.content else {}

def grant(resource):
    if resource in granted:return
    old=req('GET','/admin/access/resources/'+resource)
    parent=old['resource'].get('parent_id') or old['resource'].get('parentId')
    if parent:grant(parent)
    req('PUT','/admin/access/resources/'+resource,{**old['resource'],'rules':old['rules']+[dict(subjectType='USER',subjectId=user,minLevel=0,maxLevel=100,includeDescendants=False)]});granted.append(resource)

def revoke(resource):
    current=req('GET','/admin/access/resources/'+resource)
    rules=[r for r in current['rules'] if not ((r.get('subjectType') or r.get('subject_type'))=='USER' and (r.get('subjectId') or r.get('subject_id'))==user)]
    req('PUT','/admin/access/resources/'+resource,{**current['resource'],'rules':rules});granted.remove(resource)

def main():
    global a,created
    a=login('admin')
    base=rows('SELECT count(*) AS total FROM model_record')[0]['total']
    first=req('GET','/flows/start-category-cards');second=req('GET','/flows/start-category-cards?page=2')
    check('Default ten categories and separate next page',len(first['items'])==10 and not {x['id'] for x in first['items']}&{x['id'] for x in second['items']})
    allcards=req('GET','/flows/start-category-cards?pageSize=1000')
    check('All 96 definitions included in authorized categories',sum(x['flow_count'] for x in allcards['items'])==96)
    drafts=req('GET','/flows/start-category-cards?state=DRAFT&pageSize=50')
    check('48 imported drafts grouped into 11 source categories',drafts['total']==11 and sum(x['flow_count'] for x in drafts['items'])==48 and all(f['preview_only'] for c in drafts['items'] for f in c['flows']))
    published=req('GET','/flows/start-category-cards?state=PUBLISHED&pageSize=50')
    check('Existing 48 launchable workflows preserved',sum(c['flow_count'] for c in published['items'])==48 and all(not f['preview_only'] for c in published['items'] for f in c['flows']))
    for size in (10,50,100,1000):
        result=req('GET',f'/flows/start-category-cards?pageSize={size}')
        check(f'Category SQL pagination {size}',result['pageSize']==size and len(result['items'])==min(size,result['total']))
    large=next(c for c in drafts['items'] if c['flow_count']>10)
    query=urlencode(dict(categoryId=large['id'],includeDrafts='true',direct='true',state='DRAFT'))
    one=req('GET','/flows/start-options/page?'+query);two=req('GET','/flows/start-options/page?'+query+'&page=2')
    check('Each category paginates actual workflows without duplicates',one['total']==large['flow_count'] and len(one['items'])==10 and not {x['id'] for x in one['items']}&{x['id'] for x in two['items']})
    check('Flow and category search filters before count',req('GET','/flows/start-category-cards?'+urlencode(dict(q='订单报价申请表')))['total']==1 and req('GET','/flows/start-category-cards?q=%25')['total']==0)
    for path in ['/flows/start-category-cards?state=INVALID','/flows/start-category-cards?pageSize=20']:
        req('GET',path,status=400)
    check('Invalid page and state rejected',True)
    d=req('GET','/flows/oa_wf_303/draft-preview')
    check('Draft preview includes form and exact graph',d['previewOnly'] and len(d['schema']['fields'])>0 and len(d['graph']['nodes'])==5 and len(d['graph']['connections'])==7)
    check('Preview excludes executable events and sources',not d['schema'].get('recordSources') and not d['schema'].get('presentation',{}).get('events') and not d['schema'].get('presentation',{}).get('dataLinks'))
    req('GET','/flows/start-options/oa_wf_303',status=404)
    check('Draft cannot be opened through normal application entry',True)
    req('GET','/flows/oa_wf_303/draft-preview',session=client(),status=401)
    check('Anonymous preview rejected',True)
    password=secrets.token_urlsafe(30);org=req('GET','/auth/me')['orgId']
    req('POST','/admin/users',dict(username=user,displayName='临时分类预览验收',orgId=org,securityLevel=100,roles=[],positions=[],password=password));created=True
    e=client();csrf=call(e,'GET','/api/auth/csrf').json();assert call(e,'POST','/api/auth/login',data=dict(username=user,password=password),headers={csrf['headerName']:csrf['token']}).status_code==200
    for resource in ['workflow:start','records:read','records:write','model:oa_form_303:read','model:oa_form_303:create','model:oa_form_303:edit','flow:oa_wf_303:start']:grant(resource)
    req('GET','/flows/oa_wf_303/draft-preview',session=e,status=403)
    check('Launch permission does not expose unreviewed drafts',req('GET','/flows/start-category-cards?state=DRAFT',session=e)['total']==0 and req('GET','/flows/start-options/page?includeDrafts=true&state=DRAFT',session=e)['total']==0)
    grant('flows:read')
    visible=req('GET','/flows/start-category-cards?state=DRAFT',session=e)
    check('Explicit design and business permissions reveal only authorized draft',visible['total']==1 and visible['items'][0]['flow_count']==1 and visible['items'][0]['flows'][0]['id']=='oa_wf_303')
    check('Authorized user can preview without saving',req('GET','/flows/oa_wf_303/draft-preview',session=e)['previewOnly'])
    revoke('flow:oa_wf_303:start');req('GET','/flows/oa_wf_303/draft-preview',session=e,status=404)
    check('Revocation immediately removes category and direct preview',req('GET','/flows/start-category-cards?state=DRAFT',session=e)['total']==0)
    check('Catalogue and preview create no business record',rows('SELECT count(*) AS total FROM model_record')[0]['total']==base)
    check('Preview and category reads audited',all(rows("SELECT count(*) AS total FROM audit_event WHERE actor='"+user+"' AND action='"+action+"' AND stage='RESULT'")[0]['total']>0 for action in ['flow:draft-preview','flow:start-categories']))

if __name__=='__main__':
    try:main()
    finally:
        if a:
            for resource in list(reversed(granted)):revoke(resource)
            if created:
                u=next(x for x in req('GET','/admin/users') if x['username']==user)
                req('PUT','/admin/users/'+user+'/state',dict(version=u['version'],enabled=False))
        (OUT/'http-checks.json').write_text(json.dumps(dict(checks=checks,temporaryUserDisabled=created,temporaryUser=user),ensure_ascii=False,indent=2),'utf-8')
