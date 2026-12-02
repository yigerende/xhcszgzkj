<script setup lang="ts">
import {ref,onBeforeUnmount} from 'vue'
import {uploadFile} from './api'
const props=withDefaults(defineProps<{endpoint:string;accept?:string;maxMb?:number;disabled?:boolean;name?:string}>(),{maxMb:10})
const emit=defineEmits<{uploaded:[any];busy:[boolean]}>()
const progress=ref(0),busy=ref(false),error=ref(''),file=ref<File>(),cancelled=ref(false)
let controller:AbortController|undefined,sequence=0
async function send(){if(!file.value||busy.value)return;const n=++sequence;controller=new AbortController();busy.value=true;emit('busy',true);error.value='';cancelled.value=false;progress.value=0
 try{const result=await uploadFile(props.endpoint,file.value,p=>progress.value=p,controller.signal);if(n===sequence)emit('uploaded',result)}catch(e){if(n===sequence){if((e as Error).name==='AbortError')cancelled.value=true;else error.value=(e as Error).message}}finally{if(n===sequence){busy.value=false;emit('busy',false)}}}
function select(e:Event){const input=e.target as HTMLInputElement,f=input.files?.[0];input.value='';if(!f)return;if(f.size>props.maxMb*1024*1024){error.value='文件不能超过 '+props.maxMb+' MB';return}file.value=f;void send()}
onBeforeUnmount(()=>{sequence++;controller?.abort();emit('busy',false)})
</script>
<template><div class="file-transfer"><label class="file-select"><span>{{name||file?.name||'选择文件'}}</span><input type="file" :accept="accept" :disabled="disabled||busy" aria-label="选择上传文件" @change="select"/></label><div v-if="busy" role="status" aria-live="polite"><progress :value="progress" max="100"/><span>{{progress>=99?'正在确认文件…':'上传中 '+progress+'%'}}</span><button type="button" @click="controller?.abort()">取消上传</button></div><p v-if="cancelled">上传已取消，可重新上传。</p><p v-if="error" role="alert">{{error}}</p><button v-if="file&&!busy&&(cancelled||error)" type="button" :disabled="disabled" @click="send">重新上传</button></div></template>
<style scoped>.file-transfer{width:100%;min-width:0}.file-select{position:relative;display:flex;align-items:center;min-height:48px;padding:12px;border:1px dashed var(--line,#bfcfe4);border-radius:9px;background:var(--soft,#f6f9fe);color:var(--text,#496987);overflow-wrap:anywhere;box-sizing:border-box;cursor:pointer}.file-select input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}.file-transfer>div{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:12px 0;font-size:12px}.file-transfer progress{width:100%;height:7px;accent-color:var(--primary,#3879df)}.file-transfer button{margin-left:auto;min-height:44px;padding:8px 12px;border:1px solid var(--line,#dbe5f0);border-radius:7px;background:var(--surface,#fff);color:var(--primary,#3879df);cursor:pointer}.file-transfer p{font-size:12px;line-height:1.7;color:var(--muted,#7d8fa5)}</style>
