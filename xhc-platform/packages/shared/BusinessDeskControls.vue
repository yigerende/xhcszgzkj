<script setup lang="ts">
import {computed,inject,onBeforeUnmount,onMounted,ref} from 'vue'
import Icon from './Icon.vue'
const props=defineProps<{config:any;mobile?:boolean;embedded?:boolean;externalPages?:boolean;period:string;page:string;from:string;to:string;error:string}>()
const emit=defineEmits<{period:[string];dates:[string,string];page:[string];functions:[];refresh:[]}>()
const toggleChrome=inject<()=>void>('toggleDeskChrome',()=>{})
const expanded=ref(false),controls=ref<HTMLElement>(),trigger=ref<HTMLButtonElement>()
const customFrom=ref(''),customTo=ref('')
const date=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',weekday:'short'}).format(new Date())
const monthly=computed(()=>props.config.dashboard?.defaultPeriod==='calendarMonth')
function selectMonth(input:string){
 if(!/^[0-9]{4}-(0[1-9]|1[0-2])$/.test(input))return
 const [year,month]=input.split('-').map(Number)
 const last=new Date(Date.UTC(year!,month!,0)).toISOString().slice(0,10)
 emit('dates',input+'-01',last);close()
}
const periods=[['week','本周'],['month','本月'],['quarter','本季'],['year','本年']] as const
function toggle(){if(!expanded.value){customFrom.value=props.from;customTo.value=props.to}expanded.value=!expanded.value}
function close(){expanded.value=false;trigger.value?.focus()}
function outside(e:PointerEvent){if(controls.value&&!controls.value.contains(e.target as Node))expanded.value=false}
onMounted(()=>document.addEventListener('pointerdown',outside))
onBeforeUnmount(()=>document.removeEventListener('pointerdown',outside))
</script>
<template>
<div @keydown.esc.stop="close" ref="controls" class="design-desk-controls">
    <button ref="trigger" class="desk-date-trigger" :aria-expanded="expanded" @click="toggle"><Icon :name="mobile?'chevronDown':'calendar'"/><span>{{monthly?from.slice(0,7).replace('-','年')+'月':mobile?(periods.find(p=>p[0]===period)?.[1]||'日期'):date}}</span></button>
    <div v-if="expanded" class="desk-filter-panel">
     <label v-if="!externalPages&&config.pages.length>1">专题视图<select :value="page" @change="emit('page',($event.target as HTMLSelectElement).value);close()"><option v-for="p in config.pages" :key="p.id" :value="p.id">{{p.title}}</option></select></label>
     <label v-if="monthly">统计月份<input type="month" :value="from.slice(0,7)" aria-label="统计月份" @change="selectMonth(($event.target as HTMLInputElement).value)"/></label><template v-else-if="config.dashboard?.enabled"><div class="desk-period-options"><button v-for="[id,label] in periods" :key="id" :aria-pressed="period===id" @click="emit('period',id);close()">{{label}}</button></div>
     <form @submit.prevent="emit('dates',customFrom,customTo)"><input v-model="customFrom" type="date" aria-label="统计开始日期" required/><input v-model="customTo" type="date" aria-label="统计结束日期" required/><button>应用日期</button></form><p v-if="error" role="alert">{{error}}</p></template>
     <button v-if="mobile" @click="toggleChrome();close()">工作空间导航</button>
     <button @click="emit('refresh');close()">刷新工作台</button>
    </div>
   </div>
</template>
