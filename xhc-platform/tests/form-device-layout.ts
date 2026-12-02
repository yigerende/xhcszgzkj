import assert from 'node:assert/strict'
import {devicePresentation,replaceDeviceLayout,snapshotLayout} from '../packages/shared/form-device-layout'
import type {FormPresentation} from '../packages/shared/form-presentation'
import type {ModelSchema} from '../packages/shared/model-api'
const schema:ModelSchema={titleField:'title',columns:2,fields:[{key:'title',label:'标题',width:1,type:'text',required:true,options:[]},{key:'amount',label:'金额',width:1,type:'money',required:false,options:[]}]}
const source:FormPresentation={title:'源PC',columns:3,styleTemplate:'cards',fields:{title:{width:2,mode:'EDIT'}},rules:[],events:[],mobileLayout:{title:'源手机',columns:2,styleTemplate:'compact',fields:{title:{width:1}}}}
const target:FormPresentation={title:'目标PC',columns:2,fields:{title:{mode:'READ',width:1}},events:[{event:'LOAD',scriptId:'keep',version:1}]}
const before=JSON.stringify({source,target})
const pc=replaceDeviceLayout(target,source,schema,'pc')
assert.equal(pc.title,'源PC');assert.equal(devicePresentation(pc,true).title,'目标PC');assert.equal(devicePresentation(pc,true).styleTemplate,undefined)
assert.equal(pc.fields?.title?.mode,'READ');assert.deepEqual(pc.events,target.events)
console.log('PASS PC-only copy freezes mobile appearance and preserves target permissions/events')
const mobile=replaceDeviceLayout(target,source,schema,'mobile')
assert.equal(mobile.title,'目标PC');assert.equal(mobile.columns,2);assert.equal(devicePresentation(mobile,true).title,'源手机');assert.equal(devicePresentation(mobile,true).styleTemplate,'compact');assert.equal(devicePresentation(mobile,true).fields?.title?.mode,'READ')
console.log('PASS Mobile-only copy preserves PC configuration and shared restrictions')
const both=replaceDeviceLayout(target,source,schema,'both');assert.equal(both.title,'源PC');assert.equal(devicePresentation(both,true).title,'源手机');assert.equal(both.fields?.title?.mode,'READ');assert.deepEqual(both.events,target.events)
assert.equal(JSON.stringify({source,target}),before);both.mobileLayout!.fields!.title!.width=2;assert.equal(source.mobileLayout!.fields!.title!.width,1)
console.log('PASS Both-device copy uses independent snapshots without aliasing source or targets')
const inherited=replaceDeviceLayout(target,{columns:3,title:'共用源'},schema,'mobile');assert.equal(devicePresentation(inherited,true).title,'共用源');assert.equal(devicePresentation(inherited,true).columns,3)
const visual=snapshotLayout(source,schema);assert.equal('mode' in visual.fields!.title!,false);assert.equal('events' in visual,false)
console.log('PASS Legacy shared source and visual-only copy remain compatible')

const detailSchema:ModelSchema={...schema,fields:[...schema.fields,{key:'lines',label:'明细',type:'subtable',width:2,required:false,options:[],config:{fields:[{key:'cost',label:'成本',type:'money',width:1,required:false,options:[]}]}}]}
const detailTarget:FormPresentation={...target,fields:{...target.fields,'lines.cost':{mode:'HIDDEN',label:'目标成本'}}}
const detailSource:FormPresentation={...source,fields:{...source.fields,'lines.cost':{mode:'EDIT',label:'成本金额',format:'currency'}}}
const detailCopy=replaceDeviceLayout(detailTarget,detailSource,detailSchema,'pc')
assert.equal(detailCopy.fields?.['lines.cost']?.mode,'HIDDEN');assert.equal(detailCopy.fields?.['lines.cost']?.label,'成本金额')
assert.equal(devicePresentation(detailCopy,true).fields?.['lines.cost']?.mode,'HIDDEN');assert.equal(devicePresentation(detailCopy,true).fields?.['lines.cost']?.label,'目标成本')
console.log('PASS Qualified detail-field settings copy without discarding target restrictions')
