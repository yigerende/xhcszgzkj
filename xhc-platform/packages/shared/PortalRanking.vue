<script setup lang="ts">
const props=defineProps<{
 period:'week'|'month'|'year'
 points:{id:string;label:string;department?:string;value:number|null;records:number}[]
 unit:string
 offset:number
 precision:number
 state:string
 historical:boolean
}>()
const emit=defineEmits<{
 select:[period:'week'|'month'|'year']
 inspect:[index:number]
}>()
const periods=[['week','周'],['month','月'],['year','年']] as const
function amount(value:number|null) {
 if(value==null)return '—'
 const scaled=props.unit==='元'&&Math.abs(value)>=10000
 return (scaled?value/10000:value).toLocaleString('zh-CN',{maximumFractionDigits:scaled?2:props.precision})+' '+(scaled?'万元':props.unit)
}
</script>
<template>
 <div class="pc-ranking">
  <div class="rank-periods" role="group" aria-label="排行周期">
   <button v-for="[id,label] in periods" :key="id" type="button" :aria-pressed="period===id" @click="emit('select',id)">{{historical?'所选':'本'}}{{label}}排行</button>
  </div>
  <ol v-if="points.length" :start="offset+1">
   <li v-for="(p,i) in points" :key="p.id" :data-rank="offset+i+1">
    <button type="button" class="rank-row" @click="emit('inspect',i)">
     <span class="rank-number">{{offset+i+1}}</span>
     <span class="rank-avatar" aria-hidden="true">{{Array.from(p.label)[0]}}</span>
     <span class="rank-name" :title="[p.label,p.department].filter(Boolean).join(' · ')">{{p.label}}<small v-if="p.department">（{{p.department}}）</small></span>
     <span class="rank-value">{{amount(p.value)}}</span>
    </button>
   </li>
  </ol>
  <p v-else role="status">{{state}}</p>
 </div>
</template>
<style scoped>
.pc-ranking{display:flex;flex-direction:column;min-height:0;min-width:0;padding:9px 13px 12px;color:var(--pc-ink)}
.rank-periods{flex:none;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));align-items:center;border-radius:20px;background:var(--po-wash,#f3f6fa);padding:0 3px}
.rank-periods button,.rank-row{font:inherit;cursor:pointer;border:0;background:transparent}
.rank-periods button{position:relative;min-height:31px;padding:3px 1px;color:var(--pc-muted);font-size:12px;white-space:nowrap}
.rank-periods button[aria-pressed=true]{color:var(--po-blue,#2678ed);font-weight:650}
.rank-periods button[aria-pressed=true]::after{content:'';position:absolute;bottom:0;left:50%;width:33px;height:2px;background:currentColor;transform:translateX(-50%);border-radius:2px}
.pc-ranking ol{list-style:none;margin:10px 0 0;padding:0;max-height:400px;overflow:auto;scrollbar-width:thin}
.rank-row{--avatar:#357ee8;display:grid;grid-template-columns:18px 25px minmax(0,1fr) auto;align-items:center;gap:9px;min-height:40px;width:100%;text-align:left;border-radius:5px;padding:4px 2px;color:inherit}
.rank-row:hover{background:var(--po-wash,#f5f8fc)}
.pc-ranking button:focus-visible{outline:2px solid var(--po-blue,#2875dc);outline-offset:-2px}
.rank-number{display:grid;place-items:center;width:17px;height:17px;color:var(--pc-muted);font:600 11px/1 'Segoe UI',sans-serif;border-radius:50%}
.rank-avatar{display:grid;place-items:center;border-radius:50%;width:25px;height:25px;background:var(--avatar);color:white;font-size:12px;font-weight:600}
[data-rank="1"] .rank-row{--avatar:#eaa522;--medal:#fff0b9;--digit:#915d0a}
[data-rank="2"] .rank-row{--avatar:#97a7be;--medal:#e4e9f2;--digit:#536781}
[data-rank="3"] .rank-row{--avatar:#bd9671;--medal:#f3e3d7;--digit:#855f3a}
:is([data-rank="1"],[data-rank="2"],[data-rank="3"]) .rank-number{background:var(--medal);color:var(--digit)}
.rank-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;font-weight:530}
.rank-name small{color:var(--pc-muted);font-size:12px;font-weight:400}
.rank-value{color:var(--pc-muted);font-size:12px;white-space:nowrap;font-variant-numeric:tabular-nums}
.pc-ranking p{text-align:center;color:var(--pc-muted);font-size:12px;padding:12px 0}
</style>
