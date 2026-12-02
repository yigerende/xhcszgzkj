import {newQuickJSWASMModuleFromVariant} from 'quickjs-emscripten-core'
import RELEASE_SYNC from '@jitl/quickjs-wasmfile-release-sync'

// Untrusted code only runs inside the WASM interpreter. No browser capabilities
// or host functions are installed in its globals; the worker is a kill switch.
self.onmessage=async(event:MessageEvent)=>{
 const input=event.data,start=performance.now()
 try{
  if(typeof input.code!=='string'||input.code.length>32000||JSON.stringify(input.data).length>512000)throw new Error('脚本或表单输入超过限额')
  const QuickJS=await newQuickJSWASMModuleFromVariant(RELEASE_SYNC),runtime=QuickJS.newRuntime()
  runtime.setMemoryLimit(16*1024*1024);runtime.setMaxStackSize(256*1024)
  const deadline=performance.now()+150;runtime.setInterruptHandler(()=>performance.now()>deadline)
  const vm=runtime.newContext()
  try{
   const bootstrap=`"use strict";
const __input=${JSON.stringify({data:input.data,event:input.event,field:input.field||'',context:input.context||{}})};
const __commands=[];
function __push(command){if(__commands.length>=100)throw new Error('SDK 调用超过 100 次');__commands.push(command);}
const sdk=Object.freeze({
 version:1,event:__input.event,field:__input.field,context:Object.freeze(__input.context),
 getValue:key=>__input.data[key]??null,
 getRowValue:(table,index,key)=>__input.data[table]?.[index]?.[key]??null,
 setValue:(field,value)=>{__input.data[field]=value;__push({type:'set',field,value});},
 setRowValue:(table,index,field,value)=>{if(!Array.isArray(__input.data[table])||!__input.data[table][index])throw new Error('明细行不存在');__input.data[table][index][field]=value;__push({type:'rowSet',table,index,field,value});},
 setVisible:(field,visible)=>__push({type:'visible',field,value:!!visible}),
 setReadOnly:(field,readOnly=true)=>__push({type:'readOnly',field,value:!!readOnly}),
 setRequired:(field,required=true)=>__push({type:'required',field,value:!!required}),
 setError:(field,message)=>__push({type:'error',field,message:String(message).slice(0,300)}),
 notify:message=>__push({type:'notify',message:String(message).slice(0,300)}),
 log:message=>__push({type:'log',message:String(message).slice(0,300)})
});
Object.freeze(sdk);
`
   const evaluated=vm.evalCode(bootstrap+'\n(function(sdk){\n'+input.code+'\n})(sdk);\nJSON.stringify(__commands)','form-extension.js')
   if(evaluated.error){const failure=vm.dump(evaluated.error);evaluated.error.dispose();throw new Error(String(failure?.message||'脚本执行失败'))}
   const output=vm.getString(evaluated.value);evaluated.value.dispose();if(output.length>128000)throw new Error('脚本输出超过限额')
   const commands=JSON.parse(output);if(!Array.isArray(commands)||commands.length>100)throw new Error('SDK 调用超过限额');self.postMessage({ok:true,commands,durationMs:Math.ceil(performance.now()-start)})
  }finally{vm.dispose();runtime.dispose()}
 }catch(e){const message=e instanceof Error?e.message:'脚本执行失败';self.postMessage({ok:false,error:message,timeout:/interrupt|time|超时/i.test(message),durationMs:Math.ceil(performance.now()-start)})}
}
