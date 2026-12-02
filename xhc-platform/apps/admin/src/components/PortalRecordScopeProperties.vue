<script setup lang="ts">
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {api} from '../../../../packages/shared/api'
const props=defineProps<{widget:any}>(),fields=ref<any[]>([]),error=ref('')
const binding=computed(()=>props.widget.recordScope??={scopePersonField:'',scopeDepartmentField:'',scopeNote:''})
let controller:AbortController|undefined,seq=0
watch(()=>[props.widget.id,props.widget.sourceId],async()=>{const n=++seq;controller?.abort();controller=new AbortController();fields.value=[];error.value='';if(!props.widget.sourceId)return;try{const r=await api('/admin/portals/analytics/fields?'+new URLSearchParams({sourceType:props.widget.type==='records'?'model':'crm',sourceId:props.widget.sourceId}),{signal:controller.signal});if(n===seq)fields.value=r.fields}catch(e){if(n===seq&&!controller.signal.aborted)error.value=(e as Error).message}},{immediate:true})
onBeforeUnmount(()=>{seq++;controller?.abort()})
</script>
<template><details><summary>明细的部门、人员与岗位归属</summary><p v-if="error" class="cw-error">{{error}}</p><label class="cw-field"><span>人员归属字段</span><select v-model="binding.scopePersonField" aria-label="明细人员归属"><option value="">尚未绑定</option><option value="@owner">记录负责人（须核对业务含义）</option><option v-for="f in fields.filter(f=>f.type==='person')" :key="f.key" :value="f.key">{{f.label}}</option></select></label><label class="cw-field"><span>部门归属字段</span><select v-model="binding.scopeDepartmentField" aria-label="明细部门归属"><option value="">按归属人员当前部门</option><option v-for="f in fields.filter(f=>f.type==='department')" :key="f.key" :value="f.key">{{f.label}}</option></select></label><label class="cw-field"><span>归属说明（岗位按当前任职关系）</span><input v-model="binding.scopeNote" maxlength="160"></label><p class="cw-note">配合页面的部门人员岗位筛选使用。未绑定时不会将全公司明细冒充所选人员数据。</p></details></template>
