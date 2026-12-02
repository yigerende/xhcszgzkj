<script setup lang="ts">
import {ref,watch,onBeforeUnmount} from 'vue'
import {api} from './api'
import type {BusinessRecord} from './model-api'
import WorkspaceBoardColumn from './WorkspaceBoardColumn.vue'
const props=defineProps<{base:string;q:string;filters:Record<string,any>;ownerField?:string;mobile?:boolean}>(),emit=defineEmits<{open:[record:BusinessRecord]}>()
const groups=ref<any[]>([]),busy=ref(false),error=ref('');let seq=0,controller:AbortController|undefined
watch(()=>[props.base,props.q,JSON.stringify(props.filters)],async()=>{const n=++seq;controller?.abort();controller=new AbortController();busy.value=true;error.value='';try{const result=await api(props.base+'/groups?'+new URLSearchParams({q:props.q,filters:JSON.stringify(props.filters)}),{signal:controller.signal});if(n===seq)groups.value=result.groups}catch(e){if(n===seq&&(e as Error).name!=='AbortError')error.value=(e as Error).message}finally{if(n===seq)busy.value=false}},{immediate:true})
onBeforeUnmount(()=>{seq++;controller?.abort()})
</script>
<template><section class="workspace-board"><p>全部筛选结果 · 各列独立分页</p><p v-if="error" role="alert">{{error}}</p><p v-else-if="busy" role="status">正在统计看板…</p><div v-else class="workspace-board-columns"><WorkspaceBoardColumn v-for="group in groups" :key="group.value" :base="base" :q="q" :filters="filters" :group="group" :owner-field="ownerField" :mobile="mobile" @open="emit('open',$event)"/></div></section></template>
<style scoped>.workspace-board{min-width:0;max-width:100%;overflow:hidden}.workspace-board>p{font-size:11px;color:#8296b1}.workspace-board-columns{display:flex;gap:14px;overflow:auto;padding-bottom:16px;scrollbar-width:thin;scrollbar-color:#b4c7e1 transparent;overscroll-behavior-x:contain;max-width:100%}</style>
