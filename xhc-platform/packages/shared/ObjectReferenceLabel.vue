<script setup lang="ts">
import {computed,ref} from 'vue'
import BrowserDetails from './BrowserDetails.vue'
const props=defineProps<{value:any;type?:string;target?:string;browserId?:string;version?:number;mobile?:boolean}>()
const selected=ref<any>()
const items=computed(()=>Array.isArray(props.value)?props.value:props.value?[props.value]:[])
const source=computed(()=>props.browserId||(props.type==='person'?'sys_person':props.type==='department'?'sys_department':props.type==='reference'&&props.target?'sys_crm_'+props.target:''))
function label(v:any){return typeof v==='object'?v.label||v.name||v.id:String(v)}
</script>
<template><span class="object-reference-label"><template v-for="(item,i) in items" :key="item.id||i"><span v-if="i">、</span><button v-if="source&&(item.id||typeof item==='string')" type="button" @click.stop="selected=typeof item==='string'?{id:item}:item">{{label(item)}}</button><span v-else>{{label(item)}}</span></template><span v-if="!items.length">—</span><BrowserDetails v-if="selected" :browser-id="source" :record-id="selected.id" :version="version" :revision="selected.revision" :mobile="mobile" @close="selected=undefined"/></span></template>
<style scoped>.object-reference-label button{border:0;background:none;color:#426bc2;padding:0;font:inherit;cursor:pointer;text-align:start}.object-reference-label button:hover{text-decoration:underline}.object-reference-label button:focus-visible{outline:2px solid #84a8ed;outline-offset:3px;border-radius:2px}</style>
