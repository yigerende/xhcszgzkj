<script setup lang="ts">
import {ref,watch,onBeforeUnmount,type Component} from 'vue'
import {useRoute} from 'vue-router'
import {recordApi} from './model-api'
import ModelWorkspace from './ModelWorkspace.vue'
const props=defineProps<{mobile?:boolean;legacy:Component;confirm:(text:string)=>Promise<boolean>}>(),route=useRoute(),view=ref(''),ready=ref(false),error=ref('')

let seq=0
watch(()=>route.params.modelId,async id=>{const n=++seq;ready.value=false;error.value='';try{const d=await recordApi.definition(String(id));if(n!==seq)return;view.value=d.schema.workspace?.views[0]?.id||'';ready.value=true}catch(e){if(n===seq)error.value=(e as Error).message}},{immediate:true})
onBeforeUnmount(()=>{seq++})
</script>
<template><p v-if="error" role="alert" class="mw-error">{{error}}</p><p v-else-if="!ready" role="status" class="mw-empty">正在打开业务应用…</p><ModelWorkspace v-else-if="view" :default-view="view" :mobile="mobile" :confirm="confirm"/><component :is="legacy" v-else/></template>
