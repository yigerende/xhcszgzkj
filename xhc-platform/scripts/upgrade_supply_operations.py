"""One reviewed, additive access upgrade for employee operational applications.
Existing custom grants are retained; the receipt prevents replay from undoing later administrator edits.
"""
import json
import configure_research as base

def main():
 base.RECEIPT=base.ROOT/'.local/application-supply-chain-receipt.json';base.state=json.loads(base.RECEIPT.read_text('utf-8'));base.a=base.login('admin')
 if base.state.get('operationsEmployeeAccessV2'):print('Reviewed employee access upgrade already applied; later edits preserved.');return
 state=base.state;resources=[state['menus']['root']]
 for group in ['物料计划','采购协同','仓库作业','基础资料']:resources.append(state['menus']['group:'+group])
 for mid in ['sc_plan','sc_request','sc_issue_request','sc_material','sc_warehouse']:
  resources += [state['menus'][mid],'model:'+mid+':read']
  if mid+':mine' in state['menus']:resources.append(state['menus'][mid+':mine'])
  if mid in ['sc_material','sc_warehouse']:resources += [v for k,v in state.items() if k.startswith('scope:'+mid+':read:ALL:')]
  else:resources += [v for k,v in state.items() if k.startswith('scope:'+mid+':read:PERSON_FIELD:')]
 changes=[]
 for resource in dict.fromkeys(resources):
  old=base.request('GET','/admin/access/resources/'+resource);rules=old['rules']
  if any(r['subjectType']=='ROLE' and r['subjectId']=='EMPLOYEE' for r in rules):continue
  rules=[*rules,base.role_rule('EMPLOYEE')];r=old['resource']
  base.request('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=r['enabled'],minLevel=r['minLevel'],version=r['version'],rules=rules));changes.append(resource)
 finance_resources=['model:sc_adjustment:edit','action:sc_adjustment_approved_m2:execute']+[v for k,v in state.items() if k.startswith('scope:sc_adjustment:edit:ALL:')]
 for resource in finance_resources:
  old=base.request('GET','/admin/access/resources/'+resource);r=old['resource'];rules=old['rules']
  if not any(x['subjectType']=='ROLE' and x['subjectId']=='SC_FINANCE' for x in rules):base.request('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=r['enabled'],minLevel=r['minLevel'],version=r['version'],rules=[*rules,base.role_rule('SC_FINANCE')]))
 state['operationsEmployeeAccessV2']=dict(resources=resources,changed=changes);base.persist();print('Employee applications and material/warehouse selectors updated:',len(changes),'resources; custom rules retained.')
if __name__=='__main__':main()
