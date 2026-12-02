import assert from 'node:assert/strict'
import {formLayoutFields,layoutFromItems,moveLayoutItem,type FormDivider} from '../packages/shared/form-dividers.ts'
import {devicePresentation,replaceDeviceLayout} from '../packages/shared/form-device-layout.ts'
import {projectFlowGraph,projectRoutePreview} from '../packages/shared/flow-layout.ts'
import type {ModelSchema} from '../packages/shared/model-api.ts'
import type {FlowDefinition} from '../packages/shared/flow-api.ts'
const schema:ModelSchema={titleField:'title',columns:2,fields:[{key:'title',type:'text',label:'标题',width:1,required:true,options:[]},{key:'amount',type:'money',label:'金额',width:1,required:false,options:[]}]}
const d:FormDivider={id:'d1',title:'业务信息',style:'tab',tone:'blue',before:'amount'},config={dividers:[d]}
const fields=formLayoutFields(schema.fields,config.dividers,2)
assert.deepEqual(fields.map(f=>f.key),['title','divider:d1','amount'])
const moved=layoutFromItems(moveLayoutItem(fields,'divider:d1',0),config)
assert.equal(moved.dividers![0]!.before,'title');assert.equal(schema.fields.length,2)
const tail=layoutFromItems(moveLayoutItem(fields,'divider:d1',3),config)
assert.equal(tail.dividers![0]!.before,'');assert.equal(d.before,'amount')
const fieldMove=layoutFromItems(moveLayoutItem(fields,'amount',0),config)
assert.deepEqual(fieldMove.order,['amount','title']);assert.equal(fieldMove.dividers![0]!.before,'')
assert.deepEqual(formLayoutFields(schema.fields.slice(0,1),config.dividers).map(f=>f.key),['title'])
const copied=replaceDeviceLayout(config,{dividers:[{...d,title:'手机隔断'}]},schema,'mobile')
assert.equal(devicePresentation(copied,true).dividers![0]!.title,'手机隔断');assert.equal(copied.dividers![0]!.title,'业务信息')
console.log('PASS Divider insertion, movement, business-data isolation, hidden anchors and independent device copy')
const definition={modelId:'sample',modelVersion:1,nodes:[{id:'review',name:'审核',approver:{type:'APPLICANT'},fields:{},before:[],after:[]}],routing:[{id:'gbranch',type:'CONDITION',branches:[{id:'b1',name:'路径一',steps:[{node:'review'}]},{id:'b2',name:'路径二',steps:[]}]}]} as FlowDefinition
const design=projectFlowGraph(definition)
const preview=projectRoutePreview({application:{name:'发起申请',people:[{id:'a',name:'甲'}]},archive:{name:'归档'},steps:[{id:'gbranch',kind:'CONDITION',branches:[{id:'b1',name:'路径一',steps:[{id:'review',name:'审核',state:'ACTIVE',people:[{id:'a',name:'甲'}]}]},{id:'b2',name:'路径二',steps:[]}]}]})
assert.deepEqual(preview.edges.map(({id,from,to})=>({id,from,to})),design.edges.map(({id,from,to})=>({id,from,to})))
assert.deepEqual(preview.nodes.map(n=>n.id).sort(),design.nodes.map(n=>n.id).sort());assert.equal(preview.nodes.find(n=>n.id==='review')?.state,'ACTIVE');assert.equal(preview.nodes.find(n=>n.id==='review')?.people?.[0]?.name,'甲')
console.log('PASS Designer and runtime preserve node/edge IDs across nested branch and empty-branch projections')
