<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
import {calendarWindow,periodCaption,shanghaiToday,type CalendarPeriod} from './portal-period'
import Icon from './Icon.vue'
const props=defineProps<{period:string;from:string;to:string}>()
const emit=defineEmits<{select:[period:CalendarPeriod,from:string,to:string];refresh:[]}>()
const choices=[['week','本周'],['month','本月'],['quarter','本季度'],['year','本年']] as const
const mode=computed<CalendarPeriod>(()=>choices.find(([key])=>key===props.period)?.[0]||'month')
const caption=computed(()=>periodCaption(mode.value,props.from,props.to))
const root=ref<HTMLElement>(),trigger=ref<HTMLButtonElement>(),open=ref(false)
const today=shanghaiToday(),years=Array.from({length:Number(today.slice(0,4))-1999},(_,i)=>Number(today.slice(0,4))-i)
const quarter=computed(()=>Math.ceil(Number(props.from.slice(5,7))/3))
function move(period:CalendarPeriod,anchor:string,offset=0){
 if(!/^\d{4}-\d{2}-\d{2}$/.test(anchor))return
 const range=calendarWindow(period,anchor,offset,today)
 if(range.from>today||range.to<'2000-01-01')return
 emit('select',period,range.from<'2000-01-01'?'2000-01-01':range.from,range.to)
 open.value=false
}
function chooseYear(year:string,q=quarter.value){
 move(mode.value,year+'-'+String((q-1)*3+1).padStart(2,'0')+'-01')
}
function close(){open.value=false;trigger.value?.focus()}
function outside(e:PointerEvent){if(!root.value?.contains(e.target as Node))open.value=false}
onMounted(()=>document.addEventListener('pointerdown',outside))
onBeforeUnmount(()=>document.removeEventListener('pointerdown',outside))
</script>
<template>
 <div ref="root" class="pc-period-picker" @keydown.esc.stop="close">
  <div class="pc-period-choices" role="group" aria-label="统计周期">
   <button v-for="[id,label] in choices" :key="id" type="button" :aria-pressed="id===mode" @click="move(id,today)">{{label}}</button>
  </div>
  <div class="pc-period-nav">
   <button type="button" aria-label="上一期" :disabled="from<='2000-01-01'" @click="move(mode,from,-1)">‹</button>
   <button ref="trigger" type="button" class="desk-date-trigger" :aria-expanded="open" :aria-label="'选择统计期间，'+caption" @click="open=!open"><Icon name="calendar"/>{{caption}}</button>
   <button type="button" aria-label="下一期" :disabled="calendarWindow(mode,from,1,today).from>today" @click="move(mode,from,1)">›</button>
  </div>
  <div v-if="open" class="desk-filter-panel">
   <label v-if="mode==='month'">统计月份<input type="month" min="2000-01" :max="today.slice(0,7)" :value="from.slice(0,7)" @change="move(mode,($event.target as HTMLInputElement).value+'-01')"></label>
   <label v-else-if="mode==='week'">选择周内日期<input type="date" min="2000-01-01" :max="today" :value="to" @change="move(mode,($event.target as HTMLInputElement).value)"></label>
   <template v-else><label>年份<select :value="Number(from.slice(0,4))" @change="chooseYear(($event.target as HTMLSelectElement).value,Math.min(quarter,Number(($event.target as HTMLSelectElement).value)===Number(today.slice(0,4))?Math.ceil(Number(today.slice(5,7))/3):4))"><option v-for="year in years" :key="year">{{year}}</option></select></label>
   <label v-if="mode==='quarter'">季度<select :value="quarter" @change="chooseYear(from.slice(0,4),Number(($event.target as HTMLSelectElement).value))"><option v-for="q in 4" :key="q" :value="q" :disabled="from.slice(0,4)===today.slice(0,4)&&q>Math.ceil(Number(today.slice(5,7))/3)">第 {{q}} 季度</option></select></label></template>
   <button type="button" @click="emit('refresh');close()">刷新工作台</button>
  </div>
 </div>
</template>
<style scoped>
.pc-period-picker,.pc-period-choices{display:flex;align-items:center;gap:4px}.pc-period-picker{position:relative;flex-wrap:wrap;justify-content:flex-end;gap:8px;max-width:100%}
.pc-period-nav{
 display:grid;
 grid-template-columns:24px minmax(0,1fr) 24px;
 align-items:center;
 box-sizing:border-box;
 inline-size:240px;
 max-inline-size:100%;
}
.pc-period-nav .desk-date-trigger{justify-content:center;font-variant-numeric:tabular-nums}
.pc-period-choices,.pc-period-nav{background:var(--pc-paper);border:1px solid var(--pc-edge);border-radius:7px;padding:2px}
.pc-period-picker :is(.pc-period-choices,.pc-period-nav)>button{background:transparent;border:0;border-radius:5px;color:var(--pc-ink);cursor:pointer;font:inherit;font-size:12px;padding:5px 8px;min-height:27px;white-space:nowrap}
.pc-period-choices button{box-sizing:border-box;min-inline-size:42px}
.pc-period-choices button:nth-child(3){min-inline-size:56px}
.pc-period-choices button[aria-pressed=true]{background:#087e75;color:white;font-weight:600}.pc-period-nav>button:not(.desk-date-trigger){font-size:18px;padding:0 7px}
.pc-period-picker button:disabled{opacity:.35;cursor:default}.pc-period-picker button:focus-visible{outline:2px solid #278c93;outline-offset:1px}
.pc-period-picker .desk-filter-panel{top:calc(100% + 4px)}
</style>
