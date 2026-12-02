<script setup lang="ts">
import {useRouter} from 'vue-router'
import {usePagedList} from './usePagedList'
import {formatDate} from './api'
import PageBar from './PageBar.vue'
defineProps<{mobile?:boolean}>()
const router=useRouter(),{rows,page,pageSize,total,busy,error,load}=usePagedList<any>(()=>'/flows/drafts')
function target(r:any){return {path:'/requests/new',query:{flow:r.workflow_id,draft:r.record_id}}}
</script>
<template><section class="flow-drafts" aria-label="我的流程草稿"><header><h3>我的草稿</h3><button :disabled="busy" @click="load">刷新</button></header><p v-if="error" role="alert">{{error}}</p><p v-else-if="busy" role="status">正在读取草稿…</p><p v-else-if="!total">暂无暂存申请。填写流程时点击“暂存草稿”，可稍后继续。</p><a v-for="r in rows" :key="r.record_id" :href="router.resolve(target(r)).href" :target="mobile?undefined:'_blank'" rel="noopener" @click="mobile?($event.preventDefault(),router.push(target(r))):undefined"><div><b>{{r.name}}</b><small>单据 #{{r.number}} · V{{r.workflow_version}} · {{formatDate(r.updated_at)}}</small></div><span>继续填写 →</span></a><PageBar v-if="total" v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/></section></template>
<style scoped>.flow-drafts{border:1px solid #dfe7f2;border-radius:10px;background:var(--xhc-surface,#fff);padding:16px 20px;margin-bottom:16px}.flow-drafts header,.flow-drafts a{display:flex;align-items:center;justify-content:space-between;gap:12px}.flow-drafts h3{font-size:14px;margin:0}.flow-drafts button{border:0;background:none;color:#547aaf;min-height:44px;cursor:pointer}.flow-drafts p{font-size:12px;color:#8597af;line-height:1.8}.flow-drafts a{padding:14px 0;text-decoration:none;color:#4e6c98;border-bottom:1px solid #edf1f7;min-height:44px}.flow-drafts b{font-size:13px;font-weight:500}.flow-drafts small{display:block;margin-top:6px;font-size:11px;color:#8b9bb1}.flow-drafts a>span{white-space:nowrap;font-size:12px}</style>
