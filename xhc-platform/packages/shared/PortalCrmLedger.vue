<script setup lang="ts">
import {computed} from 'vue'
import type {CrmObject} from './crm-api'
import {ledgerCell,ledgerFields} from './portal-crm-ledger'
import {statusTone} from './portal-signals'

const props=defineProps<{widget:any;object?:CrmObject;rows:any[];busy?:boolean;canOpen?:boolean;emptyText?:string}>()
const emit=defineEmits<{open:[row:any]}>()
const columns=computed(()=>{
  const fields=ledgerFields(props.object)
  const keys:string[]=props.widget.appearance?.desktopColumns?.length ? props.widget.appearance.desktopColumns :
    [...new Set(['number',...(props.object?.columns||['name']),'status'])]
  return keys.flatMap(key=>fields.find(f=>f.key===key) || [])
})
</script>
<template>
 <div class="pc-record-scroll" :aria-busy="busy" role="region" :aria-label="widget.title" tabindex="0">
  <table class="po-record-table pc-record-table" :aria-label="widget.title">
   <thead><tr><th v-for="c in columns" :key="c.key" scope="col" :class="{numeric:['money','computed','number'].includes(c.type)}">{{c.label}}</th></tr></thead>
   <tbody>
    <tr v-for="row in busy?[]:rows" :key="row.id" :class="{selectable:canOpen}" @click="canOpen&&emit('open',row)">
     <td v-for="(c,index) in columns" :key="c.key" :class="{numeric:['money','computed','number'].includes(c.type)}" :title="ledgerCell(row,c.key,c.type)">
      <button v-if="canOpen&&index===0" type="button" :aria-label="'查看 '+(row.name||row.number)" @click.stop="emit('open',row)">{{ledgerCell(row,c.key,c.type)}}</button>
      <span v-else-if="['status','followup_state'].includes(c.key)&&row[c.key]" class="pc-record-status" :data-status-tone="statusTone(ledgerCell(row,c.key,c.type))">{{ledgerCell(row,c.key,c.type)}}</span>
      <template v-else>{{ledgerCell(row,c.key,c.type)}}</template>
     </td>
    </tr>
    <tr v-if="busy||!rows.length"><td :colspan="columns.length" class="pb-table-empty">{{busy?'正在读取…':emptyText||'当前范围暂无记录'}}</td></tr>
   </tbody>
  </table>
 </div>
</template>
<style scoped>
.pc-record-scroll{overflow:auto;max-height:232px;min-width:0;scrollbar-width:thin;scrollbar-color:#b4c5d9 transparent;overscroll-behavior:contain}
.pc-record-scroll:focus-visible{outline:2px solid var(--po-blue);outline-offset:-2px}
.pc-record-table{border-collapse:separate;border-spacing:0;width:100%;color:var(--pc-ink);font-size:12px}
.pc-record-table th,.pc-record-table td{white-space:nowrap;padding:6px 12px;text-align:left;border-bottom:1px solid var(--pc-edge)}
.pc-record-table th{background:var(--po-wash,#f2f5fa);position:sticky;top:0;z-index:1;color:var(--pc-muted);font-weight:550}
.pc-record-table :is(th,td).numeric{text-align:right;font-variant-numeric:tabular-nums}
.pc-record-table .selectable{cursor:pointer}.pc-record-table .selectable:is(:hover,:focus-within){background:var(--po-wash)}
.pc-record-status{display:inline-block;border-radius:4px;font-size:11px;padding:2px 6px;background:color-mix(in srgb,currentColor 8%,transparent)}
.pc-record-table .pb-table-empty{text-align:center;padding:16px}
</style>
