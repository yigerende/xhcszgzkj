<script setup lang="ts">
import {ref} from 'vue'
import {api} from '../../../../packages/shared/api'
import {usePagedList} from '../../../../packages/shared/usePagedList'
import PageBar from '../../../../packages/shared/PageBar.vue'
import CollaborationModal from '../../../../packages/shared/CollaborationModal.vue'
import '../../../../packages/shared/collaboration.css'
const {rows,page,pageSize,total,busy,error,load}=usePagedList<any>(()=>'/admin/message-templates'),draft=ref<any>(),open=ref(false),saving=ref(false),problem=ref('')
function edit(r:any){draft.value={...r,titleTemplate:r.title_template,bodyTemplate:r.body_template};problem.value='';open.value=true}
async function save(){saving.value=true;problem.value='';try{await api('/admin/message-templates/'+draft.value.event,{method:'PUT',body:JSON.stringify(draft.value)});open.value=false;await load()}catch(e){problem.value=(e as Error).message}finally{saving.value=false}}
</script>
<template><div class="cw"><p class="cw-note">按事件配置通知文案，空模板使用原业务文案。支持标题 {title}、正文 {title} 与 {body}，仅作文本替换。</p><p v-if="error" class="cw-error">{{error}}</p><div class="cw-table-wrap"><table class="cw-table"><thead><tr><th>通知场景</th><th>标题模板</th><th>正文模板</th><th>操作</th></tr></thead><tbody><tr v-for="r in rows" :key="r.event"><td>{{r.name}}</td><td>{{r.title_template||'业务默认标题'}}</td><td class="template-summary">{{r.body_template||'业务默认正文'}}</td><td><button class="cw-link" @click="edit(r)">编辑</button></td></tr></tbody></table></div><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/><CollaborationModal v-model:open="open" :title="'编辑模板 · '+(draft?.name||'')" :busy="saving"><p v-if="problem" class="cw-error">{{problem}}</p><template v-if="draft"><label class="cw-field"><span>标题模板</span><input v-model="draft.titleTemplate" maxlength="150" placeholder="例如：【工作提醒】{title}"></label><label class="cw-field"><span>正文模板</span><textarea v-model="draft.bodyTemplate" rows="6" maxlength="2000" placeholder="{body}"/></label><p class="cw-note">影响后续消息；历史消息与重复请求不会被重新改写。</p></template><template #footer><button class="cw-btn" :disabled="saving" @click="open=false">取消</button><button class="cw-btn primary" :disabled="saving" @click="save">保存模板</button></template></CollaborationModal></div></template>
<style scoped>.template-summary{max-width:400px;white-space:normal;overflow-wrap:anywhere}</style>
