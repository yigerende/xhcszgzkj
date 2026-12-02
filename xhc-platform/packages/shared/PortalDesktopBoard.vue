<script setup lang="ts">
import PortalAccountGreeting from './PortalAccountGreeting.vue'
import Logo from './Logo.vue'
import {computed} from 'vue'
import {desktopCardSize} from './portal-config'
import './portal-desktop.css'

const props=defineProps<{layout:string;columns?:number;companions?:any[];groups:Record<string,any[]>;banner:any;title:string;periodLabel?:string}>()
const rail=computed(()=>['finance','hub'].includes(props.layout)&&props.groups.attention.length>0)
const rowOrder=computed(()=>['panorama','marketing'].includes(props.layout)?['analysis','context','ledger','attention']:props.layout==='erp'?['analysis','ledger','attention','context']:['analysis','ledger','context',...(rail.value?[]:['attention'])])
const tracks:Record<string,Record<string,number[]>>={
 marketing:{analysis:[1.45,1],context:[1.25,1,.85],ledger:[1.65,1],attention:[1,1]},
 panorama:{analysis:[1.16,1,1],context:[1,1,1,1],ledger:[1.92,1],attention:[1]},
 finance:{analysis:[1.27,1.01],ledger:[1.27,1.01],context:[1.27,1.01]},
 hub:{analysis:[.89,1.13,1],ledger:[.88,1.12],context:[.88,1.12]},
 erp:{analysis:[1.15,1,1.05,.95],ledger:[1,1.55,1],attention:[.85,2],context:[1,1]}
}
const rows=computed(()=>rowOrder.value.filter(region=>props.groups[region].length).map(region=>{
 const all=props.groups[region]
 const claimed=new Set<string>()
 const detailFor=new Map<string,any>()
 for(const w of all){
  const id=w.appearance?.desktopDetail
  const detail=id&&!claimed.has(id)&&(all.find(item=>item.id===id&&['records','crmRecords'].includes(item.type))||props.companions?.find(item=>item.id===id&&item.pageId!==w.pageId))
  if(detail&&w.analysis){detailFor.set(w.id,detail);claimed.add(id)}
 }
 const items=all.filter(w=>!claimed.has(w.id))
 const widths=(tracks[props.layout]?.[region]||[1,1]).slice(0,items.length)
 return {region,items,detailFor,resized:items.some(w=>w.appearance?.useDesktopSpan),columns:widths.map(width=>'minmax(0,'+width+'fr)').join(' ')}
}))
</script>
<template>
 <div class="pc-board" :style="{'--pc-columns':columns||12}" :class="{'pc-has-aside':rail}">
  <PortalAccountGreeting v-if="layout==='panorama'&&banner?.visible!==false"/>
  <header v-if="banner?.visible!==false && !['hub','marketing'].includes(layout)" class="pc-page-heading" :class="{'pc-report-heading':layout==='panorama'&&banner?.desktopDecoration==='semiconductor'}">
   <template v-if="layout==='panorama'">
    <div class="pc-banner" :data-scene="banner?.desktopDecoration">
     <Logo v-if="banner?.desktopDecoration==='semiconductor'" class="pc-report-logo"/>
     <div class="pc-banner-title"><small v-if="periodLabel">{{periodLabel}}</small><h1>{{title}}</h1></div>
    </div>
    <div class="pc-greeting-row">
     <div class="pc-tools"><slot name="controls"/></div>
    </div>
   </template>
   <template v-else>
    <PortalAccountGreeting/>
    <div class="pc-tools"><slot name="controls"/></div>
   </template>
  </header>
  <div v-else-if="banner?.visible===false||layout==='marketing'" class="pc-welcome-row"><PortalAccountGreeting/><div class="pc-tools"><slot name="controls"/></div></div>
  <div class="pc-body">
   <div class="pc-main">
    <section v-if="layout==='hub'&&banner?.visible!==false" class="pc-hub-hero">
     <div class="pc-hub-heading">
      <PortalAccountGreeting/>
      <div class="pc-tools"><slot name="controls"/></div>
     </div>
     <slot name="counts"/>
    </section>
    <div v-if="groups.headline.length" class="pc-headlines pb-headlines">
     <slot v-for="w in groups.headline" :key="w.id" :w="w" region="headline"/>
    </div>
    <slot v-else-if="layout!=='hub'||banner?.visible===false" name="counts"/>
    <slot name="subject"/>
    <div v-for="row in rows" :key="row.region" class="pc-row" :class="['pc-'+row.region,{'pc-resized':row.resized}]" :style="{'--pc-cols':row.columns}">
     <template v-for="w in row.items" :key="w.id"><div v-if="row.detailFor.has(w.id)" class="pc-paired" :style="desktopCardSize(w)"><slot :w="w" :region="row.region"/><slot :w="row.detailFor.get(w.id)" region="companion"/></div><slot v-else :w="w" :region="row.region"/></template>
    </div>
   </div>
   <aside v-if="rail" class="pc-rail"><slot v-for="w in groups.attention" :key="w.id" :w="w" region="attention"/></aside>
  </div>
 </div>
</template>
