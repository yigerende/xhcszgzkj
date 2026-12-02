<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch,inject} from 'vue'
import {api} from './api'
import {formSandbox} from './form-sandbox'
const sandbox=inject(formSandbox,false)
import type {RecordData,GeoLocation} from './model-api'
const props=defineProps<{modelValue:RecordData[string];disabled?:boolean;label:string}>(),emit=defineEmits<{'update:modelValue':[value:GeoLocation|null]}>()
const value=computed(()=>props.modelValue&&typeof props.modelValue==='object'&&!Array.isArray(props.modelValue)&&'latitude' in props.modelValue?props.modelValue as GeoLocation:null)
const stage=ref<''|'position'|'address'>(''),error=ref(''),busy=computed(()=>!!stage.value)
let generation=0,pending:Promise<void>|undefined,controller:AbortController|undefined,guard=''
const identity=(v:GeoLocation|null)=>v?`${v.latitude}:${v.longitude}:${v.capturedAt}`:''
function cancel(){generation++;controller?.abort();controller=undefined;pending=undefined;stage.value=''}
watch(()=>identity(value.value),id=>{if(busy.value&&id!==guard)cancel()})
async function lookup(point:GeoLocation,token:number){
 if(sandbox){stage.value='';error.value='测试环境不调用地图接口，请手动补充测试地址。';return}
 stage.value='address';controller=new AbortController()
 try{const result=await api<{address:string}>('/location/reverse',{method:'POST',body:JSON.stringify({latitude:point.latitude,longitude:point.longitude}),signal:controller.signal});if(token===generation&&identity(value.value)===identity(point)&&value.value?.address===point.address)emit('update:modelValue',{...value.value,address:result.address})}
 catch(e){if(token===generation)error.value=(e as Error).message}
 finally{if(token===generation){stage.value='';controller=undefined}}
}
function locate(){
 if(props.disabled||busy.value)return
 error.value='';if(!window.isSecureContext||!navigator.geolocation){error.value='定位需要 HTTPS 或本机地址，并允许浏览器访问位置。';return}
 const token=++generation;guard=identity(value.value);stage.value='position'
 pending=new Promise<void>(resolve=>navigator.geolocation.getCurrentPosition(async position=>{
  if(token!==generation){resolve();return}
  const point:GeoLocation={latitude:position.coords.latitude,longitude:position.coords.longitude,accuracy:Math.round(position.coords.accuracy),capturedAt:new Date(position.timestamp).toISOString(),address:''}
  guard=identity(point);emit('update:modelValue',point);await lookup(point,token);resolve()
 },failure=>{if(token===generation){error.value=failure.code===1?'位置权限被拒绝，请在浏览器设置中允许位置后重试。':failure.code===3?'定位超时，请检查设备定位服务后重试。':'暂时无法获取位置，请检查设备定位服务。';stage.value=''}resolve()},{enableHighAccuracy:true,timeout:12000,maximumAge:0}))
}
function retryAddress(){if(props.disabled||busy.value||!value.value)return;error.value='';guard=identity(value.value);pending=lookup({...value.value},++generation)}
function address(e:Event){if(value.value&&!props.disabled){cancel();error.value='';emit('update:modelValue',{...value.value,address:(e.target as HTMLInputElement).value})}}
function clear(){cancel();error.value='';emit('update:modelValue',null)}
async function flush(){await pending}
defineExpose({flush})
onBeforeUnmount(cancel)
</script>
<template><div class="location-field" :aria-busy="busy"><div v-if="value" class="location-detail"><b>{{value.address||(stage==='address'?'正在获取地点地址…':'已获取坐标，待补充地址')}}</b><span>{{value.latitude.toFixed(6)}}, {{value.longitude.toFixed(6)}} · 精度约 {{value.accuracy}} 米</span><small>{{new Date(value.capturedAt).toLocaleString('zh-CN')}} 获取</small><label v-if="!disabled" class="location-address-label">地点地址<input :value="value.address" maxlength="300" :aria-label="label+'地点地址'" placeholder="定位后自动获取，也可补充详细地点" @input="address"></label></div><p v-else>{{disabled?'未记录位置':'点击按钮获取当前位置与地点地址'}}</p><div v-if="!disabled" class="location-actions"><button type="button" :disabled="busy" :aria-label="'获取'+label" @click="locate">{{stage==='position'?'正在定位…':stage==='address'?'正在获取地址…':value?'重新定位':'◎ 获取当前位置'}}</button><button v-if="value" type="button" :disabled="busy" @click="retryAddress">{{value.address?'刷新地址':'获取地址'}}</button><button v-if="value" type="button" @click="clear">清除</button></div><p v-if="error" role="alert" class="location-error">{{error}}</p></div></template>
<style scoped>
.location-field{padding:14px;border:1px solid #dce6f2;border-radius:7px;background:#f8faff}.location-detail{display:grid;gap:8px}.location-detail b{font-size:13px;color:#49698e;font-weight:500;overflow-wrap:anywhere}.location-detail span,.location-field p{font-size:12px;color:#8a9db8;line-height:1.7;margin:0}.location-detail small{font-size:11px;color:#9aaac0}.location-address-label{display:grid;gap:7px;font-size:11px;color:#7a91b0;margin-top:4px}.location-detail input{box-sizing:border-box;width:100%;border:1px solid #dce5ef;border-radius:5px;padding:9px;color:#546f92;font:inherit;font-size:12px;background:white}.location-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}.location-actions button{background:#eaf1ff;border:1px solid #d3e0f6;border-radius:5px;color:#5278b8;font:inherit;font-size:12px;padding:8px 12px;cursor:pointer}.location-actions button:disabled{opacity:.6}.location-field p.location-error{color:#b3626d;margin-top:10px}@media(max-width:600px){.location-detail input{font-size:16px}}
</style>
