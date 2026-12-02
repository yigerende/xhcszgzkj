import assert from 'node:assert/strict'
import {applicationCatalog} from '../packages/shared/application-catalog.ts'
import type {Menu} from '../packages/shared/auth'
const m=(id:string,parentId:string|null,path:string|null,name=id,extra:Partial<Menu>={}):Menu=>({id,parentId,path,name,kind:parentId?'SIDE_MENU':'TOP_MENU',pageKey:path?'page':null,icon:'grid',sortOrder:10,description:'',...extra})
const menus=[m('crm',null,null,'客户管理'),m('group','crm','/group','客户资源',{pageKey:'workspace'}),m('customers','group','/crm/customers','我的客户'),m('duplicate','group','/crm/customers','同路由'),m('hr',null,null,'人事管理'),m('people','hr','/people','企业通讯录'),m('hidden','crm','/hidden','隐藏入口',{displayArea:'HIDDEN'}),m('orphan','missing','/orphan'),m('cycleA','cycleB','/cycleA'),m('cycleB','cycleA','/cycleB')]
const result=applicationCatalog(menus)
assert.equal(result.length,2)
assert.equal(result[0]!.items.length,1)
assert.equal(result[0]!.items[0]!.category,'客户资源')
assert.equal(result[0]!.items[0]!.id,'customers')
assert.deepEqual(applicationCatalog(menus.filter(m=>!['hr','people'].includes(m.id))).map(g=>g.id),['crm'])
assert.equal(applicationCatalog(menus,'客户资源')[0]!.items[0]!.path,'/crm/customers')
assert.equal(applicationCatalog(menus,'不存在').length,0)
assert.equal(applicationCatalog([m('hiddenroot',null,null,'隐藏模块',{displayArea:'HIDDEN'}),m('leaf','hiddenroot','/leaf')]).length,0)
console.log('PASS 8 application catalog checks: authorization input, hierarchy, hidden ancestors, duplicate paths, cycles and search')
