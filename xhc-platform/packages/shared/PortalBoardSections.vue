<script setup lang="ts">
import {softPortalIcons} from './theme/portal-icon-style'
import {computed,ref,watch,provide,defineAsyncComponent} from 'vue'
const PortalDesktopBoard=defineAsyncComponent(()=>import('./PortalDesktopBoard.vue'))
import {desktopRegion} from './portal-desktop'
const props=defineProps<{widgets:any[];softIcons?:boolean;columns?:number;companions?:any[];enabled:boolean;desk?:boolean;mobile?:boolean;desktopLayout?:string;banner?:any;title?:string;periodLabel?:string}>()
provide(softPortalIcons,computed(()=>!!props.softIcons))
const opened=ref(false)
watch(()=>props.widgets.map(w=>w.id).join('|'),()=>{opened.value=false})
const displayedWidgets=computed(()=>props.mobile&&props.desk?props.widgets.map(w=>{
 const group=w.appearance?.mobileServiceGroup?.trim()
 if(!group)return w
 return {...w,appearance:{...w.appearance,overviewRegion:'ledger',recordLayout:'service',deskGroup:group}}
}):props.widgets)
const boardWidgets=computed(()=>props.desktopLayout
 ? [...props.widgets].sort((a,b)=>(a.appearance?.desktopOrder??999)-(b.appearance?.desktopOrder??999)).map(w=>
    w.appearance?.desktopTitle||w.appearance?.desktopChart?{...w,title:w.appearance?.desktopTitle||w.title,analysis:w.type==='composition'&&w.appearance?.desktopChart?{...w.analysis,chart:w.appearance.desktopChart}:w.analysis}:w)
 : displayedWidgets.value)
const groups=computed(()=>{
 const result:Record<string,any[]>={headline:[],analysis:[],ledger:[],context:[],attention:[],more:[]}
 for(const widget of boardWidgets.value){
  let region=props.desktopLayout?desktopRegion(widget):widget.appearance?.overviewRegion
  if(!region||region==='auto'){
   if(widget.type==='kpi'&&!result.headline.length)region='headline'
   else if(['trend','composition','ranking'].includes(widget.type)&&result.analysis.length<3)region='analysis'
   else if(!result.ledger.length)region='ledger'
   else if(result.context.length<2)region='context'
   else if(result.attention.length<2)region='attention'
   else region='more'
  }
  ;(result[region]||result.more).push(widget)
 }
 return result
})
const deskCells=computed(()=>{
 const cells:{key:string;title:string;widgets:any[]}[]=[]
 const grouped=new Map<string,typeof cells[number]>()
 for(const w of displayedWidgets.value){
  if(w.appearance?.overviewRegion==='more')continue
  const title=w.appearance?.deskGroup?.trim()||''
  const existing=title&&grouped.get(title)
  if(existing){existing.widgets.push(w);continue}
  const cell={key:w.id,title,widgets:[w]}
  cells.push(cell)
  if(title)grouped.set(title,cell)
 }
 return cells
})
const columns=computed(()=>['ledger','context','attention'].filter(r=>groups.value[r].length))
const proportions:Record<string,string>={ledger:'minmax(0,1.8fr)',context:'minmax(0,1fr)',attention:'minmax(0,1fr)'}
</script>
<template>
 <template v-if="desktopLayout">
  <PortalDesktopBoard :layout="desktopLayout" :columns="props.columns" :companions="companions" :groups="groups" :banner="banner" :title="title||''" :period-label="periodLabel">
   <template #controls><slot name="controls"/></template>
   <template #counts><slot name="counts"/></template>
   <template #subject><slot name="subject"/></template>
   <template #default="{w,region}"><slot :w="w" :region="region"/></template>
  </PortalDesktopBoard>
 </template>
 <template v-else-if="desk">
  <template v-for="cell in deskCells" :key="cell.key">
   <div class="desk-cell" :data-kind="cell.widgets[0].type" :data-briefing="mobile&&cell.widgets[0].type==='kpi'&&cell.widgets[0].appearance?.overviewRegion==='headline'&&cell.widgets[0].analysis?.kpiLayout==='briefing'?(cell.widgets[0].appearance?.emphasis==='primary'?'lead':cell.widgets[0].span<=6?'half':'wide'):undefined" :data-priority-layout="mobile&&cell.widgets[0].appearance?.emphasis==='primary'||undefined" :data-service-cards="mobile&&cell.widgets.every(w=>w.appearance?.recordLayout==='service')||undefined" :class="{'desk-combined':cell.title,'desk-headlines':cell.widgets[0].type==='kpi' && cell.widgets[0].appearance?.overviewRegion==='headline'}" :style="{'--brief-accent':cell.widgets[0].analysis?.accent,gridColumn:mobile?'1 / -1':'span '+cell.widgets[0].span}">
    <slot v-if="mobile&&cell.widgets[0].type==='kpi'&&cell.widgets[0].appearance?.overviewRegion==='headline'" name="headline" :w="cell.widgets[0]"/>
    <h2 v-if="cell.title">{{cell.title}}</h2>
    <slot v-for="w in cell.widgets" :key="w.id" :w="w" :region="w.appearance?.overviewRegion||'auto'"/>
   </div>
  </template>
  <details v-if="groups.more.length" class="desk-more" :open="opened" @toggle="opened=($event.currentTarget as HTMLDetailsElement).open">
   <summary>更多业务明细 <span>{{groups.more.length}}</span></summary>
   <div v-if="opened" class="desk-more-grid"><slot v-for="w in groups.more" :key="w.id" :w="w" region="more"/></div>
  </details>
 </template>
 <template v-else-if="!enabled"><slot v-for="w in widgets" :key="w.id" :w="w" region="auto"/></template>
 <template v-else>
  <div v-if="groups.headline.length" class="pb-headlines">
   <slot v-for="w in groups.headline" :key="w.id" :w="w" region="headline"/>
  </div>
  <div v-if="groups.analysis.length" class="pb-analysis" :style="{'--pb-charts':Math.min(3,groups.analysis.length)}">
   <slot v-for="w in groups.analysis" :key="w.id" :w="w" region="analysis"/>
  </div>
  <div v-if="columns.length" class="pb-details" :style="{gridTemplateColumns:columns.map(r=>proportions[r]).join(' ')}">
   <div v-for="region in columns" :key="region" :class="'pb-'+region">
    <slot v-for="w in groups[region]" :key="w.id" :w="w" :region="region"/>
   </div>
  </div>
  <details v-if="groups.more.length" class="pb-more" :open="opened" @toggle="opened=($event.currentTarget as HTMLDetailsElement).open">
   <summary>更多业务明细 <span>{{groups.more.length}}</span></summary>
   <div v-if="opened"><slot v-for="w in groups.more" :key="w.id" :w="w" region="more"/></div>
  </details>
 </template>
 <details v-if="desktopLayout&&groups.more.length" class="pb-more" :open="opened" @toggle="opened=($event.currentTarget as HTMLDetailsElement).open">
  <summary>更多业务明细 <span>{{groups.more.length}}</span></summary>
  <div v-if="opened"><slot v-for="w in groups.more" :key="w.id" :w="w" region="more"/></div>
 </details>
</template>
