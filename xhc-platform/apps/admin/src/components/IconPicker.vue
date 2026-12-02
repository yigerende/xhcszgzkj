<script setup lang="ts">
import {computed,ref} from 'vue'
import Icon from '../../../../packages/shared/Icon.vue'
import catalog from '../../../../packages/shared/theme/icon-catalog.json'
const model=defineModel<string>({required:true}),props=defineProps<{allowed?:string[];disabled?:boolean;saveHint?:string}>()
const emit=defineEmits<{select:[string]}>()
const opened=ref(false),query=ref(''),category=ref('全部')
const entries=computed(()=>catalog.filter(i=>!props.allowed?.length||props.allowed.includes(i.id)))
const groups=computed(()=>['全部',...new Set(entries.value.map(i=>i.category))])
const matches=computed(()=>entries.value.filter(i=>(category.value==='全部'||i.category===category.value)&&(!query.value.trim()||(i.name+' '+i.keywords).toLowerCase().includes(query.value.trim().toLowerCase()))))
const current=computed(()=>catalog.find(i=>i.id===model.value))
function choose(id:string){model.value=id;emit('select',id);opened.value=false}
</script>
<template><el-popover v-model:visible="opened" trigger="click" placement="bottom-start" :width="520" popper-class="enterprise-icon-picker" :disabled="disabled">
 <template #reference><button class="icon-picker-trigger" type="button" :disabled="disabled" aria-label="选择菜单图标" :aria-expanded="opened"><span><Icon :name="model"/></span><b>{{current?.name||model}}</b><small>更换图标</small><Icon name="chevronDown"/></button></template>
 <section class="ip-panel"><header><div><b>企业图标库</b><p>{{entries.length}} 个图标 · 菜单与台账统一风格</p></div><button type="button" aria-label="关闭图标库" @click="opened=false"><Icon name="close"/></button></header>
 <el-input v-model="query" clearable placeholder="搜索：工资、客户、研发、仓库…" aria-label="搜索图标"/>
 <nav aria-label="图标分类"><button v-for="group in groups" :key="group" type="button" :class="{active:category===group}" @click="category=group">{{group}}</button></nav>
 <div class="ip-grid" aria-label="可选图标"><button v-for="item in matches" :key="item.id" type="button" :class="{selected:model===item.id}" :aria-label="item.name+'图标'" :aria-pressed="model===item.id" :title="item.name" @click="choose(item.id)"><span><Icon :name="item.id"/></span><small>{{item.name}}</small><i v-if="model===item.id">✓</i></button><p v-if="!matches.length">没有匹配图标，试试其他名称。</p></div>
 <footer><span>当前选择</span><Icon :name="model"/><b>{{current?.name||model}}</b><small>{{saveHint||'保存菜单后生效'}}</small></footer></section>
</el-popover></template>
<style scoped>
.icon-picker-trigger{width:100%;display:flex;align-items:center;gap:9px;min-height:42px;padding:6px 10px;border:1px solid #dce5f1;background:white;border-radius:7px;color:#526782;cursor:pointer}.icon-picker-trigger>span{display:grid;place-items:center;width:28px;height:28px;background:#eef3fe;border-radius:6px;color:#567cce}.icon-picker-trigger .icon{height:18px;width:18px}.icon-picker-trigger b{font-size:12px;font-weight:500}.icon-picker-trigger small{margin-left:auto;color:#8b9ab0;font-size:11px}.ip-panel{color:#354a68}.ip-panel header{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}.ip-panel header b{font-size:15px}.ip-panel header p{font-size:11px;color:#91a0b3;margin:6px 0 0}.ip-panel header button{border:0;background:none;color:#8999ad;cursor:pointer}.ip-panel .icon{height:19px;width:19px}.ip-panel nav{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}.ip-panel nav button{border:1px solid transparent;border-radius:5px;padding:6px 9px;background:#f5f7fb;color:#7486a1;font-size:11px;cursor:pointer}.ip-panel nav button.active{background:#eaf1ff;border-color:#dce6fd;color:#3c66c7}.ip-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;max-height:300px;overflow-y:auto;padding:3px}.ip-grid>button{position:relative;display:flex;flex-direction:column;align-items:center;gap:8px;padding:12px 4px;border:1px solid #e8edf4;background:#fff;border-radius:8px;color:#627995;cursor:pointer;min-width:0}.ip-grid>button:hover,.ip-grid>button.selected{background:#f1f6ff;border-color:#91afe8;color:#315ece}.ip-grid>button:focus-visible{outline:2px solid #6689dd;outline-offset:1px}.ip-grid>button>.icon,.ip-grid>button>span>.icon{height:24px;width:24px;stroke-width:1.65}.ip-grid small{font-size:10px;white-space:nowrap}.ip-grid i{position:absolute;right:4px;top:2px;color:#4f76d1;font-style:normal;font-size:10px}.ip-grid p{grid-column:1/-1;text-align:center;color:#8b9ab0;padding:25px}.ip-panel footer{display:flex;align-items:center;gap:9px;border-top:1px solid #edf1f7;margin-top:15px;padding-top:12px;font-size:11px}.ip-panel footer>span{color:#91a0b3}.ip-panel footer small{margin-left:auto;color:#99a7b9}.ip-panel footer b{font-weight:500}
</style>
<style>.enterprise-icon-picker{max-width:calc(100vw - 32px);padding:18px!important;border-radius:12px!important;box-shadow:0 12px 40px #243d641c!important}</style>
