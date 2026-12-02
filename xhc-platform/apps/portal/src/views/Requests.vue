<script setup lang="ts">
import PageBar from "../../../../packages/shared/PageBar.vue"
import {usePagedList} from "../../../../packages/shared/usePagedList"
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { formatDate, statusText } from '../../../../packages/shared/api'
import { listRequests, listTasks, requestHistory, startRequest, completeTask } from '../../../../packages/shared/workflow-api'
import { useAuth } from '../../../../packages/shared/auth'
import FlowDrafts from '../../../../packages/shared/FlowDrafts.vue'
import FlowStartCatalog from '../../../../packages/shared/FlowStartCatalog.vue'
import FlowDraftPreview from '../../../../packages/shared/FlowDraftPreview.vue'
import FlowStart from '../../../../packages/shared/FlowStart.vue'
import FlowInbox from '../../../../packages/shared/FlowInbox.vue'
import FlowRoutePreview from '../../../../packages/shared/FlowRoutePreview.vue'
async function confirmFlow(message:string){try{await ElMessageBox.confirm(message,'操作确认',{confirmButtonText:'确定',cancelButtonText:'取消'});return true}catch{return false}}
import Icon from '../../../../packages/shared/Icon.vue'
const auth = useAuth(), route = useRoute(), router = useRouter()
const startOpen=computed(()=>route.path==='/requests/new'||route.query.new==='1'),workflowId=computed(()=>typeof route.query.flow==='string'?route.query.flow:'')
const rows = ref<any[]>([]), tasks = ref<any[]>([]), error = ref(''), dialog = ref(false), title = ref(''), description = ref(''), busy = ref(false)
const draftsOpen=ref(false)
const showDrafts=computed(()=>!startOpen.value&&route.path==='/requests'&&auth.can('workflow:start'))
const historyId=ref('')
const historyOpen=ref(false),historyRows=ref<any[]>([]),historyBusy=ref(false),historyError=ref('')
let historySequence=0
async function showHistory(id:string){historyId.value=id;const sequence=++historySequence;historyOpen.value=true;historyBusy.value=true;historyError.value='';historyRows.value=[];try{const data=await requestHistory(id);if(sequence===historySequence)historyRows.value=data}catch(e){if(sequence===historySequence)historyError.value=(e as Error).message}finally{if(sequence===historySequence)historyBusy.value=false}}
const view=computed(()=>route.path==='/requests/handled'?'handled':route.path==='/requests/tasks'?'tasks':'mine'),query=ref(''),filter=ref('ALL'),processing=ref('')
const {rows:visibleRows,page,pageSize,total,busy:listBusy,error:listError,load}=usePagedList<any>(()=>startOpen.value||route.query.run||route.query.decision?'':'/workflow/inbox',()=>({mode:view.value,q:query.value,status:filter.value}))

async function submit() {
  if(!title.value.trim() || !description.value.trim()) { ElMessage.warning('请填写申请标题和说明'); return }
  busy.value=true
  try { await startRequest(title.value,description.value); dialog.value=false;title.value='';description.value='';ElMessage.success('申请已提交');await load() }
  catch(e) {ElMessage.error((e as Error).message)} finally {busy.value=false}
}
async function complete(taskId: string, approved: boolean) { if(processing.value)return;processing.value=taskId;try {await completeTask(taskId,approved);ElMessage.success('审批已完成');await load()}catch(e){ElMessage.error((e as Error).message)}finally{processing.value=''} }
watch(()=>route.path,()=>{filter.value='ALL'})
function started(id:string){ElMessage.success('审批已发起');void router.push({path:'/requests',query:{run:id}})}
</script>
<template><FlowInbox v-if="route.query.run||route.query.decision" :tasks="route.path==='/requests/tasks'" :handled="route.path==='/requests/handled'" :confirm="confirmFlow"/><template v-else>
  <div v-if="!workflowId" class="ep-page-head" :class="{'flow-catalog-head':startOpen}"><div><h1>{{startOpen?'发起申请':'流程中心'}}</h1></div><div><el-button v-if="showDrafts" :aria-expanded="draftsOpen" @click="draftsOpen=!draftsOpen">我的草稿</el-button><el-button v-if="!startOpen&&auth.can('workflow:start')&&auth.canPath('/requests/new')" type="primary" @click="router.push('/requests/new')">＋ 发起申请</el-button><el-button v-if="auth.can('workflow:start')" @click="dialog=true">基础事项申请</el-button></div></div>
  <div v-if="!workflowId" class="ep-filter-tabs" :class="{'flow-catalog-tabs':startOpen}"><router-link v-if="auth.can('workflow:start')&&auth.canPath('/requests/new')" to="/requests/new">发起申请</router-link><router-link v-if="auth.canPath('/requests/tasks')" to="/requests/tasks">我的待办</router-link><router-link v-if="auth.canPath('/requests/handled')" to="/requests/handled">我的已办</router-link><router-link v-if="auth.canPath('/requests')" to="/requests">我发起的</router-link></div><el-alert v-if="error" type="error" :title="error" :closable="false"/>
  <template v-if="startOpen&&auth.can('workflow:start')"><FlowDraftPreview v-if="workflowId&&route.query.preview==='draft'" :key="workflowId" :workflow-id="workflowId"/><FlowStart v-else-if="workflowId" :key="workflowId" :workflow-id="workflowId" :confirm="confirmFlow" @close="router.push('/requests/new')" @done="started"/><FlowStartCatalog v-else/></template><FlowDrafts v-if="showDrafts&&draftsOpen"/><FlowInbox v-if="!startOpen&&(view==='handled'?auth.can('workflow:handled'):view==='tasks'?auth.can('workflow:tasks'):auth.can('workflow:read'))" :tasks="view==='tasks'" :handled="view==='handled'" :confirm="confirmFlow"><template #foundation>
  <div v-if="!startOpen" class="ep-workflow-layout" style="grid-template-columns:minmax(0,1fr)"><section class="panel ep-workflow-panel"><div class="ep-list-title"><h2>{{view==='tasks'?'基础事项待办':view==='handled'?'基础事项已办':'基础事项申请'}}</h2><span>共 {{total}} 项</span></div><div class="toolbar ep-request-toolbar"><el-input v-model="query" clearable placeholder="搜索申请标题或说明" aria-label="搜索申请"/><el-select v-if="view==='mine'" v-model="filter" aria-label="申请状态"><el-option label="全部状态" value="ALL"/><el-option label="审批中" value="PENDING"/><el-option label="已通过" value="APPROVED"/><el-option label="已拒绝" value="REJECTED"/></el-select><el-button @click="load">刷新</el-button></div><el-table :data="visibleRows" :empty-text="view==='tasks'?'当前没有待办事项':'暂无符合条件的申请'"><el-table-column prop="title" label="申请事项" min-width="200"/><el-table-column prop="description" label="申请说明" min-width="210" show-overflow-tooltip/><el-table-column v-if="view==='tasks'" prop="applicant" label="申请人" width="120"/><el-table-column label="提交时间" min-width="185"><template #default="{row}">{{ formatDate(row.created_at) }}</template></el-table-column><el-table-column v-if="view!=='tasks'" label="状态" width="120"><template #default="{row}"><el-tag :type="row.status==='APPROVED'?'success':row.status==='REJECTED'?'danger':'warning'" effect="plain">{{ statusText(row.status) }}</el-tag></template></el-table-column><el-table-column v-if="view==='tasks'&&auth.user?.permissions.includes('workflow:approve')" label="操作" width="170"><template #default="{row}"><div class="row-actions"><el-button type="primary" size="small" :loading="processing===row.taskId" @click="complete(row.taskId,true)">通过</el-button><el-button size="small" :disabled="!!processing" @click="complete(row.taskId,false)">拒绝</el-button></div></template></el-table-column><el-table-column label="操作历史" width="100" fixed="right"><template #default="{row}"><el-button link type="primary" data-audit="history" @click="showHistory(row.id)">查看历史</el-button></template></el-table-column></el-table><p v-if="listError" role="alert">{{listError}}</p><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="listBusy" @change="load"/><div class="table-footer">{{view==='tasks'?'展示分配给你的审批任务':'按当前查询条件分页显示'}}</div></section></div>
  </template></FlowInbox>
  <el-dialog v-model="dialog" title="发起基础申请" width="min(560px, 94vw)"><p class="muted">当前用于验证申请与审批链路，提交后由平台管理员审批。</p><FlowRoutePreview v-if="dialog" foundation/><el-form label-position="top"><el-form-item label="申请标题" required><el-input v-model="title" maxlength="160" placeholder="请输入申请事项"/></el-form-item><el-form-item label="申请说明" required><el-input v-model="description" type="textarea" :rows="5" maxlength="2000" show-word-limit placeholder="请描述申请的内容与原因"/></el-form-item></el-form><template #footer><el-button data-audit="cancel" @click="dialog=false">取消</el-button><el-button type="primary" :loading="busy" data-audit="submit" @click="submit">提交申请</el-button></template></el-dialog>
  <el-drawer v-model="historyOpen" title="申请详情与流转" size="min(600px, 100vw)"><FlowRoutePreview v-if="historyOpen" foundation :foundation-request-id="historyId"/><div v-loading="historyBusy" style="min-height:160px"><el-alert v-if="historyError" :title="historyError" type="error" :closable="false"/><el-empty v-else-if="!historyBusy&&!historyRows.length" description="暂未找到历史记录"/><el-timeline v-else style="padding-left:8px"><el-timeline-item v-for="item in historyRows" :key="item.id" :timestamp="formatDate(item.created_at)" :type="item.outcome==='SUCCESS'?'success':'info'"><b>{{item.summary}}</b><p>{{item.actor_name||item.actor}} · {{item.trust==='legacy_partial'?'历史记录，结果未记录':statusText(item.status)}}</p></el-timeline-item></el-timeline></div></el-drawer>
</template></template>

<style scoped>
.flow-catalog-head{margin-bottom:10px;min-height:36px}.flow-catalog-head h1{font-size:22px;margin:0}.flow-catalog-tabs.ep-filter-tabs{margin-top:10px}.flow-catalog-tabs.ep-filter-tabs a{padding:9px 2px}

.ep-filter-tabs{display:flex;gap:28px;border-bottom:1px solid #e0e7f1;margin-top:24px}
.ep-filter-tabs a{display:inline-block;padding:12px 2px;color:#7c8fa9;font-size:13px;border-bottom:2px solid transparent;text-decoration:none}
.ep-filter-tabs a.router-link-exact-active{color:#4265ba;border-bottom-color:#4265ba;font-weight:600}
</style>
