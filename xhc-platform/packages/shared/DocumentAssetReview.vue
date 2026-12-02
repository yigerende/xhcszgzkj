<script setup lang="ts">
import {ref} from 'vue'
import {usePagedList} from './usePagedList'
import PageBar from './PageBar.vue'
import CollaborationModal from './CollaborationModal.vue'
import {formatDate} from './api'
const opened=ref(false),emit=defineEmits<{open:[string]}>()
const {rows,total,page,pageSize,busy,error,load}=usePagedList<any>(()=>opened.value?'/documents/asset-review':'')
</script>
<template><button class="cw-btn" @click="opened=true">测试资料核查</button><CollaborationModal v-model:open="opened" title="疑似测试资料 · 清理前核查" width="min(1050px,94vw)"><p class="cw-note">名称只作为查找线索，不能据此认定资料无用。核对创建人、发布与引用后，在文档详情选择移入回收站；版本与审计保留，可恢复。</p><p v-if="error" role="alert">{{error}}</p><div class="cw-table-wrap"><table class="cw-table"><thead><tr><th>资料</th><th>创建人</th><th>发布状态</th><th>当前业务引用</th><th>最近更新</th><th>核查</th></tr></thead><tbody><tr v-for="r in rows" :key="r.id"><td>{{r.title}}<small>来源待核实 · {{r.category_name}}</small></td><td>{{r.owner}}</td><td>{{r.published_revision?'已发布 V'+r.published_revision:'未发布'}}</td><td>{{r.reference_count}}</td><td>{{formatDate(r.updated_at)}}</td><td><button class="cw-link" @click="opened=false;emit('open',r.id)">查看资料与历史</button></td></tr></tbody></table></div><p v-if="!busy&&!rows.length" class="cw-empty">当前授权范围没有符合名称线索的资料</p><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/></CollaborationModal></template>
