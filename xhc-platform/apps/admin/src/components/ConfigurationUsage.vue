<script setup lang="ts">
import {ref} from 'vue'
import {usePagedList} from '../../../../packages/shared/usePagedList'
import PageBar from '../../../../packages/shared/PageBar.vue'
import ManagementLink from '../../../../packages/shared/ManagementLink.vue'
const props=defineProps<{model:string}>(),opened=ref(false)
const {rows,total,page,pageSize,busy,error,load}=usePagedList<any>(()=>opened.value?'/admin/models/'+props.model+'/usage':'')
</script>
<template><el-button link type="primary" @click="opened=true">引用与影响</el-button><el-dialog v-model="opened" title="配置引用与生效范围" width="min(900px,94vw)"><p class="usage-note">模型保存草稿不会修改员工页面，发布后新台账采用新模型；流程需通过“更新建模”同步。流程当前版本修改自动生效，新业务版本须手动创建；门户仍需发布。历史单据与快照保留。</p><p v-if="error" role="alert">{{error}}</p><el-table :data="rows" v-loading="busy"><el-table-column prop="kind" label="类别" width="80"/><el-table-column prop="name" label="名称"/><el-table-column label="配置 / 活动版本" width="145"><template #default="{row}">{{row.version}} / {{row.published_version??'未发布'}}</template></el-table-column><el-table-column prop="scope" label="引用位置"/><el-table-column label="查看" width="90"><template #default="{row}"><ManagementLink :to="row.path">打开配置</ManagementLink></template></el-table-column></el-table><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/><p class="usage-note">仅列出你有权查看的当前流程、门户和菜单引用。门户按当前配置中的标识匹配，删除前仍需后端引用校验。</p></el-dialog></template>
<style scoped>.usage-note{font-size:12px;color:#7a8fa9;line-height:1.9}</style>
