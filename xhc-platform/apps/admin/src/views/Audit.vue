<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import {useRoute} from 'vue-router'
import { api, formatDate } from '../../../../packages/shared/api'
import { useAuth } from '../../../../packages/shared/auth'
import Icon from '../../../../packages/shared/Icon.vue'
const auth = useAuth()
const allowed = computed(() => !!auth.user?.permissions.includes('audit:read'))
const canDetail = computed(() => !!auth.user?.permissions.includes('audit:detail'))
const rows = ref<any[]>([]), total = ref(0), counts = ref<any[]>([]), departments = ref<any[]>([])
const busy = ref(false), error = ref(''), page = ref(1), pageSize = ref(10), snapshot = ref<number>()
const category = ref(''), outcome = ref(''), source = ref(''), actor = ref(''), department = ref(''), query = ref(String(useRoute().query.q||''))
const dates = ref<[Date,Date]>([new Date(Date.now()-7*86400000),new Date()])
const applied = ref(new URLSearchParams()), hasSearched = ref(false)
const drawer = ref(false), detail = ref<any>(null), detailBusy = ref(false), detailError = ref(''), activeId = ref(0)
const tabs = [{value:'',label:'全部记录'},{value:'access',label:'访问与操作'},{value:'business',label:'业务办理'},{value:'config',label:'配置变更'},{value:'legacy',label:'其他历史'}]
const labels:Record<string,string> = {SUCCESS:'成功',FAILURE:'失败',DENIED:'已拒绝',PENDING:'待核对',UNKNOWN:'历史未记录',admin:'管理后台',portal:'员工门户',api:'接口访问',system:'系统任务',unknown:'来源未记录',server_confirmed:'服务端记录',client_reported:'前端报告',legacy_partial:'旧版记录',ATTEMPT:'请求开始',BUSINESS:'业务提交',RESULT:'请求结果',RESPONSE:'响应结果',CLIENT:'界面报告',LEGACY:'历史记录',SYSTEM:'系统初始化'}
const reasons:Record<string,string> = {LOGIN_FAILED:'账号或密码验证失败',CSRF_REJECTED:'请求验证未通过',ACCESS_DENIED:'权限不足',ACCOUNT_REVOKED:'账号状态已变更',AUTHENTICATION_REQUIRED:'未登录或会话已过期',VALIDATION_FAILED:'提交的数据未通过校验',NOT_FOUND_OR_NOT_OWNED:'对象不存在或无权访问',VERSION_OR_STATE_CONFLICT:'版本冲突或关联约束',AUDIT_UNAVAILABLE:'审计写入异常，业务回滚',SERVICE_UNAVAILABLE:'服务暂时不可用',SERVER_ERROR:'服务处理异常',REQUEST_FAILED:'请求未完成'}
reasons.LOGIN_RATE_LIMITED='登录尝试过于频繁，已限制'
reasons.MENU_ACCESS_DENIED='菜单授权或安全等级不满足要求'
reasons.RESOURCE_ACCESS_DENIED='功能授权或安全等级不满足要求'
reasons.REDIS_UNAVAILABLE='会话服务暂时不可用，请恢复后核对'
const tone = (value:string) => value==='SUCCESS'?'success':value==='FAILURE'?'danger':value==='DENIED'||value==='PENDING'?'warning':'info'
const count = (value:string) => counts.value.find(x=>x.outcome===value)?.count || 0
const safeValue = (value:unknown) => value===null||value===undefined?'—':typeof value==='object'?JSON.stringify(value):String(value)
let requestSequence = 0, detailSequence = 0
async function load(reset=false) {
  if (!allowed.value) return
  const sequence=++requestSequence
  if (reset) {
    if (!dates.value?.[0] || !dates.value?.[1]) {error.value='请选择起止时间';return}
    page.value=1;snapshot.value=undefined
    applied.value=new URLSearchParams({category:category.value,outcome:outcome.value,source:source.value,actor:actor.value.trim(),department:department.value,q:query.value.trim(),from:dates.value[0].toISOString(),to:dates.value[1].toISOString()})
  }
  busy.value=true;error.value=''
  const params=new URLSearchParams(applied.value)
  params.set('page',String(page.value));params.set('pageSize',String(pageSize.value))
  if(snapshot.value!==undefined)params.set('snapshot',String(snapshot.value))
  try {
    const data=await api('/admin/audit/events?'+params)
    if(sequence!==requestSequence)return
    rows.value=data.items;total.value=data.total;counts.value=data.counts;snapshot.value=data.snapshot;hasSearched.value=true
  } catch(e) {if(sequence===requestSequence){error.value=(e as Error).message;rows.value=[];total.value=0;counts.value=[]}}
  finally {if(sequence===requestSequence)busy.value=false}
}
function refresh() {dates.value=[dates.value?.[0]||new Date(Date.now()-7*86400000),new Date()];void load(true)}
function reset() {category.value='';outcome.value='';source.value='';actor.value='';department.value='';query.value='';dates.value=[new Date(Date.now()-7*86400000),new Date()];void load(true)}
async function openDetail(id:number) {
  const sequence=++detailSequence
  activeId.value=id;drawer.value=true;detail.value=null;detailBusy.value=true;detailError.value=''
  try {const value=await api(`/admin/audit/events/${id}`);if(sequence===detailSequence)detail.value=value}
  catch(e) {if(sequence===detailSequence)detailError.value=(e as Error).message}
  finally {if(sequence===detailSequence)detailBusy.value=false}
}
const optionsBusy=ref(false),optionsError=ref(''),optionsLoaded=ref(false)
async function loadDepartments(open:boolean){
  if(!open||optionsBusy.value||optionsLoaded.value||!allowed.value)return
  optionsBusy.value=true;optionsError.value=''
  try{departments.value=(await api('/admin/audit/options')).departments;optionsLoaded.value=true}
  catch(e){optionsError.value=(e as Error).message}
  finally{optionsBusy.value=false}
}
onMounted(()=>load(true))
</script>
<template>
  <div class="ep-page-head"><div><h1>审计中心</h1></div><el-button :disabled="!allowed||busy" data-audit="reload" @click="refresh"><Icon name="clock"/>刷新记录</el-button></div>
  <el-result v-if="!allowed" icon="warning" title="暂未授予审计查询权限" sub-title="审计记录需要单独授权，请联系权限管理员。"/>
  <template v-else>
    <div class="audit-summary"><div><span>筛选范围内记录</span><strong>{{total.toLocaleString()}}</strong><small>包含业务、访问及界面操作</small></div><div><span><i class="ok"/>成功</span><strong>{{count('SUCCESS').toLocaleString()}}</strong><small>操作或报告已完成</small></div><div><span><i class="warn"/>失败 / 被拒绝</span><strong>{{(Number(count('FAILURE'))+Number(count('DENIED'))).toLocaleString()}}</strong><small>含校验、权限与冲突记录</small></div><div><span><i class="neutral"/>待核对 / 历史缺项</span><strong>{{(Number(count('PENDING'))+Number(count('UNKNOWN'))).toLocaleString()}}</strong><small>不推断未确认的业务结果</small></div></div>
    <section class="panel audit-panel">
      <div class="audit-tabs" role="tablist" aria-label="审计类别"><button v-for="tab in tabs" :key="tab.value" role="tab" :aria-selected="category===tab.value" :class="{active:category===tab.value}" @click="category=tab.value;load(true)">{{tab.label}}</button></div>
      <form class="audit-filters" @submit.prevent="load(true)">
        <label class="audit-date">操作时间<el-date-picker v-model="dates" type="datetimerange" start-placeholder="开始时间" end-placeholder="结束时间" format="YYYY-MM-DD HH:mm" range-separator="至"/></label>
        <label>操作结果<el-select v-model="outcome" aria-label="操作结果" clearable placeholder="全部结果"><el-option v-for="value in ['SUCCESS','FAILURE','DENIED','PENDING','UNKNOWN']" :key="value" :value="value" :label="labels[value]"/></el-select></label>
        <label>访问入口<el-select v-model="source" aria-label="访问入口" clearable placeholder="全部入口"><el-option v-for="value in ['admin','portal','api','system','unknown']" :key="value" :value="value" :label="labels[value]"/></el-select></label>
        <label>操作账号<el-input v-model="actor" maxlength="100" placeholder="输入完整账号" aria-label="操作账号" clearable/></label>
        <label>所属组织<el-select v-model="department" :loading="optionsBusy" :no-data-text="optionsError||'无可选组织'" @visible-change="loadDepartments" aria-label="所属组织" clearable placeholder="全部组织"><el-option v-for="item in departments" :key="item.id+item.name" :value="item.id" :label="item.name"/></el-select></label>
        <label class="audit-keyword">关键词<el-input v-model="query" maxlength="100" placeholder="操作、对象、姓名或请求编号" aria-label="审计关键词" clearable/></label>
        <div class="audit-filter-buttons"><el-button type="primary" native-type="submit" data-audit="filter" :loading="busy">查询</el-button><el-button @click="reset">重置</el-button></div>
      </form>
      <div class="audit-list-head"><h2>操作记录 <span>{{total}} 条</span></h2><small>按操作时间倒序 · 每次查询最多 90 天</small></div>
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon/>
      <el-table v-loading="busy" :data="rows" :empty-text="error?'记录暂不可用，请重试':hasSearched?'没有符合条件的记录':'正在获取记录'" row-key="id">
        <el-table-column label="操作时间" width="174"><template #default="{row}"><div class="audit-time">{{formatDate(row.created_at)}}<small>#{{row.id}}</small></div></template></el-table-column>
        <el-table-column label="操作人员" min-width="150"><template #default="{row}"><div class="audit-person"><span>{{(row.actor_name||row.actor)[0]}}</span><div><b>{{row.actor_name||row.actor}}</b><small>{{row.actor}} · {{row.org_name||'组织未记录'}}</small></div></div></template></el-table-column>
        <el-table-column label="操作内容" min-width="220"><template #default="{row}"><b class="audit-operation">{{row.summary}}</b><small class="audit-sub">{{row.module}} · {{row.object_name||row.resource_id}}</small></template></el-table-column>
        <el-table-column label="访问入口" width="118"><template #default="{row}">{{labels[row.source]||row.source}}</template></el-table-column>
        <el-table-column label="结果" width="130"><template #default="{row}"><el-tag :type="tone(row.outcome)" effect="light" size="small">{{labels[row.outcome]}}</el-tag></template></el-table-column>
        <el-table-column label="记录依据" width="118"><template #default="{row}"><span class="audit-trust">{{labels[row.trust]}}</span></template></el-table-column>
        <el-table-column label="详情" width="76" fixed="right"><template #default="{row}"><el-button link type="primary" :disabled="!canDetail" data-audit="detail" @click="openDetail(row.id)">查看</el-button></template></el-table-column>
      </el-table>
      <div class="audit-pagination"><span>翻页沿用本次查询范围；刷新查看新记录。</span><el-pagination v-model:current-page="page" v-model:page-size="pageSize" :page-sizes="[10,50,100,1000]" :total="total" layout="prev, pager, next, sizes" :pager-count="5" :disabled="busy" @current-change="load()" @size-change="page=1;load()"/></div>
    </section>
    <p class="audit-footnote"><Icon name="shield"/>审计查询也会留痕。前端报告用于补充操作轨迹，业务结果以服务端记录为准。</p>
  </template>
  <el-drawer v-model="drawer" title="操作记录详情" size="min(680px, 100vw)" class="audit-drawer" destroy-on-close>
    <div v-loading="detailBusy" class="audit-detail-body">
      <el-alert v-if="detailError" :title="detailError" type="error" :closable="false"/><el-button v-if="detailError" @click="openDetail(activeId)">重新获取</el-button>
      <template v-if="detail">
        <div class="audit-detail-title"><span class="audit-detail-icon"><Icon name="shield"/></span><div><h2>{{detail.event.summary}}</h2><p>{{formatDate(detail.event.created_at)}} · #{{detail.event.id}}</p></div><el-tag :type="tone(detail.event.outcome)">{{labels[detail.event.outcome]}}</el-tag></div>
        <el-alert v-if="detail.event.trust==='legacy_partial'" title="旧版日志缺少当时的身份快照与结果信息，未补造历史数据。" type="info" :closable="false"/>
        <el-alert v-if="detail.event.trust==='client_reported'" title="此条为浏览器上报的界面操作，不代表业务已经提交。" type="info" :closable="false"/>
        <el-alert v-if="detail.event.outcome==='PENDING'" title="查询时尚无完成结果。可能仍在处理或发生中断，请结合下方请求链路核对。" type="warning" :closable="false"/>
        <h3>人员与访问来源</h3><dl class="audit-facts"><dt>操作人员</dt><dd>{{detail.event.actor_name||'—'}}（{{detail.event.actor}}）</dd><dt>当时组织</dt><dd>{{detail.event.org_name||'未记录'}}</dd><dt>当时角色</dt><dd>{{detail.event.roles.join('、')||'未记录'}}</dd><dt>访问入口</dt><dd>{{labels[detail.event.source]}} <small v-if="['admin','portal'].includes(detail.event.source)">（客户端声明）</small></dd><dt>连接地址</dt><dd>{{detail.event.ip||'未记录'}}</dd><dt>终端类型</dt><dd>{{detail.event.device||'未记录'}}</dd><dt>记录依据</dt><dd>{{labels[detail.event.trust]}}</dd><dt>结果说明</dt><dd>{{detail.event.reason_code?(reasons[detail.event.reason_code]||detail.event.reason_code):'—'}}<span v-if="detail.event.http_status"> · HTTP {{detail.event.http_status}}</span></dd><dt>关联对象</dt><dd>{{detail.event.object_name||detail.event.object_type}} · {{detail.event.resource_id}}</dd><dt>请求编号</dt><dd>{{detail.event.request_id||'旧版未记录'}}</dd></dl>
        <h3>变更内容</h3><div v-if="!detail.event.changes.length" class="audit-empty-note">此记录没有字段变更；表单正文、密码和密钥不在此展示。</div><el-table v-else :data="detail.event.changes" border><el-table-column prop="label" label="字段" width="125"/><el-table-column label="操作前"><template #default="{row}">{{safeValue(row.before)}}</template></el-table-column><el-table-column label="操作后"><template #default="{row}"><span class="audit-after">{{safeValue(row.after)}}</span></template></el-table-column></el-table>
        <h3>本次请求链路</h3><el-timeline v-if="detail.chain.length"><el-timeline-item v-for="item in detail.chain" :key="item.id" :timestamp="formatDate(item.created_at)" :type="item.outcome==='SUCCESS'?'success':item.outcome==='PENDING'?'info':'warning'"><b>{{labels[item.stage]}}</b> · {{labels[item.outcome]}}<p class="audit-sub">{{item.summary}}{{item.reason_code?' · '+(reasons[item.reason_code]||item.reason_code):''}}</p></el-timeline-item></el-timeline><div v-else class="audit-empty-note">旧版记录没有请求关联编号。</div>
        <h3>关联对象历史 <small>{{detail.relatedTotal}} 条 · 展示最近 50 条</small></h3><div class="audit-related"><button v-for="item in detail.related" :key="item.id" :disabled="item.id===detail.event.id" @click="openDetail(item.id)"><span><b>{{item.summary}}</b><small>{{item.actor_name||item.actor}} · {{formatDate(item.created_at)}}</small></span><el-tag size="small" :type="tone(item.outcome)">{{labels[item.outcome]}}</el-tag></button></div>
        <el-collapse class="audit-metadata"><el-collapse-item title="核对附加信息" name="metadata"><pre>{{JSON.stringify(detail.event.details,null,2)}}</pre></el-collapse-item></el-collapse>
      </template>
    </div>
  </el-drawer>
</template>
<style scoped>
.audit-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px;margin:22px 0}.audit-summary>div{background:#fff;border:1px solid #e4e9f1;border-radius:12px;padding:20px 24px}.audit-summary span{display:flex;align-items:center;gap:8px;color:#53647b;font-size:13px}.audit-summary strong{display:block;font-size:30px;line-height:1.4;color:#243a57;margin:8px 0 2px;font-weight:650}.audit-summary small{color:#8b98aa;font-size:12px}.audit-summary i{width:7px;height:7px;border-radius:50%}.ok{background:#43a485}.warn{background:#d69a43}.neutral{background:#8b9aaf}.audit-panel{overflow:hidden}.audit-tabs{display:flex;gap:28px;padding:0 24px;border-bottom:1px solid #edf0f5;overflow:auto}.audit-tabs button{border:0;background:none;padding:18px 0;color:#728096;white-space:nowrap;cursor:pointer;border-bottom:2px solid transparent;font-size:14px}.audit-tabs button.active{color:#2862b7;border-color:#2862b7;font-weight:600}.audit-filters{padding:22px 24px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;background:#fbfcfe;border-bottom:1px solid #edf0f5}.audit-filters label{display:flex;flex-direction:column;gap:8px;color:#5c6d84;font-size:12px;min-width:0}.audit-date,.audit-keyword{grid-column:span 2}.audit-filters :deep(.el-date-editor){width:100%;min-width:0;box-sizing:border-box}.audit-filter-buttons{display:flex;align-items:flex-end;gap:8px}.audit-filter-buttons .el-button+.el-button{margin:0}.audit-list-head{display:flex;align-items:center;justify-content:space-between;padding:20px 24px 12px;gap:12px}.audit-list-head h2{font-size:15px;margin:0}.audit-list-head h2 span{color:#8b98aa;font-size:12px;font-weight:400;margin-left:8px}.audit-list-head small{color:#8b98aa}.audit-panel :deep(.el-table){font-size:12px}.audit-panel :deep(.el-button.is-link){padding:2px 0}.audit-panel :deep(.el-table th.el-table__cell){background:#f8fafc;color:#718096;font-weight:500}.audit-panel :deep(.el-table .el-table__cell){padding:15px 0}.audit-panel :deep(.el-table .cell){padding-left:18px;padding-right:12px}.audit-time{font-size:12px;color:#56677e}.audit-time small,.audit-sub{display:block;color:#8a97a9;font-size:11px;margin-top:5px;overflow-wrap:anywhere}.audit-person{display:flex;align-items:center;gap:10px}.audit-person>span{width:32px;height:32px;border-radius:50%;background:#edf2f9;color:#547394;display:grid;place-items:center;flex:none}.audit-person b{font-size:12px;font-weight:500;display:block}.audit-person small{display:block;color:#8a97a9;font-size:10px}.audit-operation{font-weight:500;color:#354b67}.audit-trust{color:#74849a;font-size:11px}.audit-pagination{display:flex;justify-content:space-between;gap:14px;align-items:center;padding:18px 24px;flex-wrap:wrap}.audit-pagination>span{font-size:11px;color:#8795a8}.audit-footnote{display:flex;align-items:center;gap:8px;color:#8a97aa;font-size:12px;line-height:1.8;margin:18px 0}.audit-footnote svg{width:15px;flex:none}.audit-detail-body{min-height:180px}.audit-detail-title{display:flex;gap:14px;align-items:center;padding:0 0 22px}.audit-detail-title>div{flex:1}.audit-detail-title h2{font-size:18px;margin:0 0 6px;color:#243a57}.audit-detail-title p{margin:0;color:#8795a8;font-size:12px}.audit-detail-icon{background:#edf3fc;color:#3470c2;border-radius:12px;width:46px;height:46px;display:grid;place-items:center}.audit-detail-icon svg{width:24px}.audit-detail-body h3{font-size:14px;margin:26px 0 16px;color:#354b67}.audit-detail-body h3 small{font-weight:400;font-size:11px;color:#8b98aa;margin-left:6px}.audit-facts{display:grid;grid-template-columns:90px 1fr;gap:14px 10px;font-size:12px;line-height:1.6;padding:18px;background:#f8fafc;border-radius:10px}.audit-facts dt{color:#8190a4}.audit-facts dd{margin:0;color:#40556f;overflow-wrap:anywhere}.audit-facts small{color:#8b98aa}.audit-empty-note{border:1px dashed #dfe5ee;border-radius:8px;padding:18px;color:#8997aa;line-height:1.8;font-size:12px}.audit-after{color:#24765f}.audit-detail-body :deep(.el-timeline){padding-left:4px;font-size:12px}.audit-related button{display:flex;width:100%;align-items:center;justify-content:space-between;gap:12px;padding:14px 4px;border:0;border-bottom:1px solid #edf0f5;background:none;text-align:left;cursor:pointer;color:#445974}.audit-related button:disabled{background:#f8fafc;cursor:default}.audit-related b{font-size:12px;font-weight:500}.audit-related small{display:block;font-size:11px;color:#8a98aa;margin-top:6px}.audit-metadata{margin-top:25px}.audit-metadata pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px;color:#6a7e97}.audit-detail-body :deep(.el-table){font-size:12px}
@media(max-width:1100px){.audit-summary{gap:10px}.audit-summary>div{padding:16px}.audit-filters{grid-template-columns:repeat(2,minmax(0,1fr))}.audit-keyword{grid-column:span 1}}
@media(max-width:600px){.audit-summary{grid-template-columns:repeat(2,minmax(0,1fr));margin:16px 0}.audit-summary>div{padding:14px}.audit-summary strong{font-size:25px}.audit-summary small{font-size:10px}.audit-tabs{padding:0 16px;gap:22px}.audit-filters{padding:16px;gap:14px}.audit-date{grid-column:span 2}.audit-keyword{grid-column:span 2}.audit-list-head{padding:18px 16px 12px;align-items:flex-start}.audit-list-head small{max-width:125px;text-align:right;line-height:1.6;font-size:10px}.audit-pagination{padding:16px 12px}.audit-pagination :deep(.el-pagination){flex-wrap:wrap;gap:8px}.audit-footnote{font-size:11px}.audit-facts{grid-template-columns:72px 1fr;padding:14px}.audit-detail-title h2{font-size:16px}}
</style>
