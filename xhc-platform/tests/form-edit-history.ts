import assert from 'node:assert/strict'
import {effectScope,ref,nextTick} from 'vue'
import {snapshotLayout,devicePresentation,replaceDeviceLayout} from '../packages/shared/form-device-layout'
import type {ModelSchema} from '../packages/shared/model-api'
import {useDraftHistory} from '../packages/shared/useDraftHistory'

const scope=effectScope()
await scope.run(async()=>{
 const value=ref({schema:{fields:[{key:'title',width:1},{key:'amount',width:1}],presentation:{fields:{amount:{mode:'EDIT'}},dividers:[{id:'d1',title:'业务信息'}]}},serverVersion:8})
 const paused=ref(false)
 const history=useDraftHistory(()=>value.value.schema,schema=>{value.value.schema=schema},()=>paused.value)
 history.reset()
 value.value.schema.fields.pop();await nextTick()
 assert.equal(history.canUndo.value,true)
 value.value.serverVersion=9
 await history.undo();assert.equal(value.value.schema.fields.length,2);assert.equal(value.value.serverVersion,9)
 await history.redo();assert.equal(value.value.schema.fields.length,1)
 await history.undo();history.boundary()
 value.value.schema.presentation.dividers=[];await nextTick()
 assert.equal(history.canRedo.value,false)
 await history.undo();assert.equal(value.value.schema.presentation.dividers[0]?.title,'业务信息')
 history.reset();paused.value=true
 for(const width of [2,3,4]){value.value.schema.fields[0]!.width=width;await nextTick()}
 assert.equal(history.canUndo.value,false)
 paused.value=false;await nextTick();await history.undo();assert.equal(value.value.schema.fields[0]!.width,1)
 await history.redo();assert.equal(value.value.schema.fields[0]!.width,4)
 history.reset();const target=new EventTarget(),event={target} as unknown as Event
 history.input(event);value.value.schema.presentation.dividers[0]!.title='新';await nextTick()
 history.input(event);value.value.schema.presentation.dividers[0]!.title='新标题';await nextTick()
 await history.undo();assert.equal(value.value.schema.presentation.dividers[0]!.title,'业务信息')
 history.reset();paused.value=true;value.value.schema.fields[0]!.width=2;await nextTick();value.value.schema.fields[0]!.width=4;paused.value=false;await nextTick();assert.equal(history.canUndo.value,false)
 console.log('PASS Model field/divider deletion undo, redo invalidation, server revision isolation, grouped gestures, cancelled gestures and merged typing')
 const node=ref({config:{fields:{amount:{mode:'EDIT'}},dividers:[{id:'d1'}]},modes:{amount:'EDIT'}})
 const nodes=useDraftHistory(()=>node.value,v=>{node.value=v});nodes.reset()
 node.value.config.fields.amount.mode='READ';node.value.modes.amount='READ';await nextTick()
 await nodes.undo();assert.equal(node.value.modes.amount,'EDIT');assert.equal(node.value.config.fields.amount.mode,'EDIT')
 nodes.boundary();node.value.config.fields.amount.mode='HIDDEN';await nextTick()
 assert.equal(node.value.modes.amount,'EDIT')
 await nodes.undo();assert.equal(node.value.config.fields.amount.mode,'EDIT')
 await nodes.redo();assert.equal(node.value.config.fields.amount.mode,'HIDDEN')
 nodes.reset();assert.equal(nodes.canUndo.value,false);assert.equal(nodes.canRedo.value,false)
 console.log('PASS Node permission undo is atomic; layout removal preserves model permissions; reopened sessions reset history')
})
scope.stop()

const schema:ModelSchema={titleField:'title',columns:2,fields:[{key:'title',type:'text',label:'标题',width:1,required:true,options:[]},{key:'amount',type:'money',label:'金额',width:1,required:false,options:[]}]}
const mobile=snapshotLayout({removedFields:['amount'],fields:{amount:{mode:'READ'}}},schema)
assert.deepEqual(mobile.removedFields,['amount']);assert.equal('mode' in mobile.fields!.amount!,false)
const config={removedFields:['title'],mobileLayout:mobile,fields:{amount:{mode:'READ' as const}}}
assert.deepEqual(devicePresentation(config,true).removedFields,['amount']);assert.equal(devicePresentation(config,true).fields?.amount?.mode,'READ')
const copied=replaceDeviceLayout(config,{removedFields:[]},schema,'pc')
assert.deepEqual(copied.removedFields,[]);assert.deepEqual(copied.mobileLayout?.removedFields,['amount']);assert.equal(copied.fields?.amount?.mode,'READ')
console.log('PASS Device-specific layout removal persists and PC-only sync preserves mobile removal plus permissions')
