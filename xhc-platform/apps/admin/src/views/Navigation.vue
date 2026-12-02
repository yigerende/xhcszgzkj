<script setup lang="ts">
import PageBar from "../../../../packages/shared/PageBar.vue"
import {pageQuery} from "../../../../packages/shared/pagination"
const page=ref(1),pageSize=ref(10),total=ref(0)
import {ref,computed,onMounted,watch,onBeforeUnmount} from 'vue'
import {useRoute} from 'vue-router'
import {ElMessage,ElMessageBox} from 'element-plus'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import IconPicker from '../components/IconPicker.vue'
import Icon from '../../../../packages/shared/Icon.vue'
import AccessWorkspace from '../components/AccessWorkspace.vue'
import {useMenuMove} from '../components/useMenuPointerMove'
import MenuDragFeedback from '../components/MenuDragFeedback.vue'
const route=useRoute()
const auth=useAuth(),tab=ref('menus'),rows=ref<any[]>([]),allMenus=ref<any[]>([]),pages=ref<any[]>([]),icons=ref<string[]>([])
const rootFilter=ref(''),query=ref(''),status=ref('ALL'),busy=ref(false),error=ref(''),dialog=ref(false),saving=ref(false),draft=ref<any>(null),selected=ref(''),revision=ref(0)
let sequence=0
const tops=computed(()=>allMenus.value.filter(m=>m.kind==='TOP_MENU'))
const branches=ref<Record<string,any>>({}),expanded=ref(new Set<string>()),branchBusy=ref(new Set<string>()),branchErrors=ref<Record<string,string>>({})
const searching=computed(()=>!!query.value.trim()||status.value!=='ALL')
const menuIndex=computed(()=>new Map(allMenus.value.map(m=>[m.id,m])))
const childCounts=computed(()=>{const result=new Map<string,number>();for(const m of allMenus.value)if(m.parentId)result.set(m.parentId,(result.get(m.parentId)||0)+1);return result})
const tree=computed(()=>{
 if(searching.value){const children=new Map<string|null,any[]>();for(const m of rows.value){const group=children.get(m.parentId)||[];group.push(m);children.set(m.parentId,group)}const out:any[]=[];const visit=(parent:string|null,depth:number)=>{for(const m of children.get(parent)||[]){out.push({...m,_depth:depth});visit(m.id,depth+1)}};visit(null,0);return out}
 const out:any[]=[];const visit=(items:any[],depth:number)=>{for(const m of items){out.push({...m,_depth:depth});if(expanded.value.has(m.id)){const branch=branches.value[m.id];if(branch){visit(branch.items,depth+1);if(branch.total>0)out.push({id:'pager:'+m.id,_pager:m.id,_depth:depth+1})}if(branchErrors.value[m.id])out.push({id:'error:'+m.id,_error:m.id,_depth:depth+1})}}};visit(rows.value,0);return out
})
async function loadBranch(id:string,p=1,size=10){const generation=sequence;branchBusy.value.add(id);delete branchErrors.value[id];try{const result=await api('/admin/menus/tree?'+pageQuery(p,size,{parentId:id}));if(generation===sequence)branches.value[id]=result}catch(e){if(generation===sequence)branchErrors.value[id]=(e as Error).message}finally{if(generation===sequence)branchBusy.value.delete(id)}}
function toggle(row:any){if(searching.value)return;if(expanded.value.has(row.id))expanded.value.delete(row.id);else{expanded.value.add(row.id);if(!branches.value[row.id])void loadBranch(row.id)}}

const parents=computed(()=>allMenus.value.filter(m=>{let c:any=m;const seen=new Set<string>();while(c&&!seen.has(c.id)){if(c.id===draft.value?.id)return false;seen.add(c.id);c=menuIndex.value.get(c.parentId)}return true}))
const iconNames:Record<string,string>={monitor:'工作台',grid:'应用',flow:'流程',file:'文档',sparkles:'助手',briefcase:'业务',users:'人员',building:'组织',layers:'项目',chart:'统计',calendar:'日程',shield:'安全',settings:'设置',plus:'新增'}
const pageNames=computed(()=>new Map(pages.value.map(p=>[p.key,p.name])))
const label=(key:string)=>pageNames.value.get(key)||'—'
const pageGroups=computed(()=>[{label:'员工业务页面',items:pages.value.filter(p=>!p.key.startsWith('management:')&&!p.key.startsWith('model:')&&!p.key.startsWith('model-view:')&&!p.key.startsWith('portal:'))},{label:'管理功能（可授权员工使用）',items:pages.value.filter(p=>p.key.startsWith('management:'))},{label:'已发布台账与视图',items:pages.value.filter(p=>p.key.startsWith('model:')||p.key.startsWith('model-view:'))},{label:'已发布门户',items:pages.value.filter(p=>p.key.startsWith('portal:'))}])
const boundPages=computed(()=>new Set(allMenus.value.filter(m=>m.id!==draft.value?.id).map(m=>m.pageKey)))
const occupied=(key:string)=>!['workspace','link'].includes(key)&&boundPages.value.has(key)
const hasChildren=(id:string)=>!!childCounts.value.get(id)
const canMove=computed(()=>auth.can('permissions:write')&&!busy.value&&!error.value&&!query.value.trim()&&status.value==='ALL')
const {moving,feedback,pointerDown,openMove,moveDialog,movingRow,targetParent,beforeId,availableParents,destinationSiblings,confirmMove}=useMenuMove(allMenus,canMove,refreshAfterMove,applyMenus)
function applyMenus(menus:any[]){
  // Only rearrange the visible draft while the move is pending. Authoritative pages reload after commit.
  const visibleIds=new Set([...rows.value,...Object.values(branches.value).flatMap(b=>b.items)].map(r=>r.id))
  allMenus.value=menus
  const visible=menus.filter(m=>visibleIds.has(m.id)).sort((a,b)=>a.sortOrder-b.sortOrder||a.id.localeCompare(b.id))
  rows.value=visible.filter(m=>m.parentId===(rootFilter.value||null))
  for(const [id,branch] of Object.entries(branches.value)){branch.items=visible.filter(m=>m.parentId===id);branch.total=menus.filter(m=>m.parentId===id).length}
}

async function refreshAfterMove(){
  try{await Promise.all([auth.load(),load(true)]);revision.value++}
  catch{error.value='菜单列表刷新失败，请点击查询重新加载后再移动'}
}
async function load(quiet:unknown=false){const request=++sequence;if(quiet!==true)busy.value=true;error.value='';branchBusy.value.clear();branchErrors.value={};try{const [menus,catalog,result]=await Promise.all([api('/admin/menus'),pages.value.length?Promise.resolve({pages:pages.value,icons:icons.value}):api('/admin/menus/pages'),api(searching.value?'/admin/menus/page?'+pageQuery(page.value,pageSize.value,{q:query.value,status:status.value,rootId:rootFilter.value}):'/admin/menus/tree?'+pageQuery(page.value,pageSize.value,{parentId:rootFilter.value,expand:'true'}))]);if(request!==sequence)return;allMenus.value=menus;rows.value=searching.value?[...result.ancestors,...result.items]:result.items;total.value=result.total;branches.value=result.branches||{};expanded.value=new Set(Object.keys(branches.value));pages.value=catalog.pages;icons.value=catalog.icons}catch(e){if(request===sequence)error.value=(e as Error).message}finally{if(request===sequence)busy.value=false}}
onBeforeUnmount(()=>{sequence++;clearTimeout(filterTimer)})

let filterTimer:ReturnType<typeof setTimeout>|undefined
watch(query,()=>{page.value=1;clearTimeout(filterTimer);filterTimer=setTimeout(load,200)})
watch([status,rootFilter],()=>{page.value=1;clearTimeout(filterTimer);void load()})

function create(parent?:any){draft.value={name:'',kind:parent?'SIDE_MENU':'TOP_MENU',parentId:parent?.id||null,pageKey:typeof route.query.model==='string'?'model:'+route.query.model:null,linkUrl:'',icon:parent?'grid':'briefcase',sortOrder:10,enabled:true,minLevel:0,description:'',displayArea:'NAVIGATION'};dialog.value=true}
function changeKind(){draft.value.parentId=draft.value.kind==='SIDE_MENU'?(tops.value[0]?.id||null):null;draft.value.pageKey=null}
async function edit(row:any){try{draft.value=await api('/admin/menus/'+encodeURIComponent(row.id));draft.value.displayArea??='NAVIGATION';dialog.value=true}catch(e){ElMessage.error((e as Error).message);await load()}}
async function save(){
  if(!draft.value.name.trim()||(draft.value.kind==='SIDE_MENU'&&!draft.value.parentId)){ElMessage.warning('请填写菜单名称并选择有效上级菜单');return}
  if(!draft.value.pageKey)draft.value.pageKey=null
  if(draft.value.pageKey!=='link')draft.value.linkUrl=null
  saving.value=true
  try{await api('/admin/menus'+(draft.value.id?'/'+encodeURIComponent(draft.value.id):''),{method:draft.value.id?'PUT':'POST',body:JSON.stringify(draft.value)});dialog.value=false;ElMessage.success('菜单已保存');await auth.load();await load();revision.value++}catch(e){ElMessage.error((e as Error).message)}finally{saving.value=false}
}
function authorize(row:any){selected.value=row.id;tab.value='access';revision.value++}
async function remove(row:any){
  try{await ElMessageBox.confirm(`删除“${row.name}”后，相关页面入口及绑定操作将停止访问。历史审计和业务数据保留。`,'删除菜单',{type:'warning',confirmButtonText:'确认删除',cancelButtonText:'取消'})}catch{return}
  try{await api('/admin/menus/'+encodeURIComponent(row.id)+'?version='+row.version,{method:'DELETE'});ElMessage.success('菜单已删除');await auth.load();await load();revision.value++}catch(e){ElMessage.error((e as Error).message);await load()}
}
onMounted(async()=>{await load();if(typeof route.query.model==='string')create()})
</script>
<template><div class="ep-page-head"><div><h1>应用与菜单</h1></div><el-button v-if="auth.can('permissions:write')" type="primary" @click="create()">＋ 新增菜单</el-button></div>
<div class="ep-filter-tabs access-tabs"><button :class="{active:tab==='menus'}" @click="tab='menus';load()">菜单管理</button><button :class="{active:tab==='access'}" @click="tab='access';revision++">授权配置</button></div>
<template v-if="tab==='menus'"><el-alert v-if="error" :title="error" type="error" :closable="false"/><section class="panel menu-management" v-loading="busy"><div class="toolbar menu-toolbar"><el-select class="menu-module-filter" v-model="rootFilter" clearable filterable placeholder="全部模块 / 目录" aria-label="筛选菜单模块"><el-option v-for="m in allMenus.filter(m=>hasChildren(m.id))" :key="m.id" :value="m.id" :label="m.name+' · 下级菜单'"/></el-select><el-input v-model="query" placeholder="搜索菜单名称或说明" clearable maxlength="100" @keyup.enter="load" @clear="load"/><el-select v-model="status" aria-label="菜单状态"><el-option value="ALL" label="全部状态"/><el-option value="ON" label="已启用"/><el-option value="OFF" label="已停用"/></el-select><el-button type="primary" plain @click="load">查询</el-button><el-button @click="query='';status='ALL';rootFilter='';page=1;load()">重置</el-button><span class="muted">{{allMenus.length}} 个菜单 · 支持拖动调整</span></div>
<div class="menu-tree-context"><b>{{rootFilter?menuIndex.get(rootFilter)?.name+' / 下级菜单':searching?'搜索结果（含上级路径）':'全部菜单 · 按目录展开'}}</b><el-button v-if="rootFilter" link type="primary" @click="rootFilter=''">返回全部菜单</el-button><span>点击箭头展开或收起目录</span></div><MenuDragFeedback v-if="auth.can('permissions:write')" :state="feedback" :moving="moving" :enabled="canMove"/><div class="menu-tree-scroll"><table class="menu-tree-table" aria-label="菜单目录">
<thead><tr><th>菜单名称</th><th>层级</th><th>绑定页面</th><th>排序</th><th>状态</th><th>最低等级</th><th>操作</th></tr></thead>
<tbody><tr v-if="!tree.length"><td colspan="7" class="menu-empty">没有符合条件的菜单</td></tr>
<tr v-for="row in tree" :key="row.id">
<td v-if="row._pager||row._error" colspan="7"><div v-if="row._pager" class="branch-pager"><span>{{menuIndex.get(row._pager)?.name}} · {{branches[row._pager].total}} 个直属子菜单</span><PageBar v-model:page="branches[row._pager].page" v-model:page-size="branches[row._pager].pageSize" :total="branches[row._pager].total" :busy="branchBusy.has(row._pager)" @change="loadBranch(row._pager,branches[row._pager].page,branches[row._pager].pageSize)"/></div><div v-else-if="row._error" class="branch-error">{{branchErrors[row._error]}} <el-button link type="primary" @click="loadBranch(row._error)">重试</el-button></div></td>
<template v-else><td><span class="menu-row-name" :style="{paddingLeft:row._depth*22+'px'}" :data-menu-id="row.id"><button class="menu-expand" :disabled="!hasChildren(row.id)||searching" :aria-label="(expanded.has(row.id)?'收起':'展开')+row.name" @click="toggle(row)"><Icon v-if="hasChildren(row.id)" :name="expanded.has(row.id)?'chevronDown':'chevronRight'"/></button><button v-if="auth.can('permissions:write')" type="button" class="menu-drag-handle" data-audit="layout" :disabled="!canMove||moving" :aria-label="'移动菜单：'+row.name" title="拖动调整顺序与层级，或点击选择位置" @pointerdown="pointerDown(row,$event)" @click.stop="openMove(row,$event)"><svg viewBox="0 0 16 20" aria-hidden="true"><circle v-for="n in 6" :key="n" :cx="n%2?5:11" :cy="4+Math.floor((n-1)/2)*6" r="1.5"/></svg></button><Icon :name="row.icon"/><b>{{row.name}}</b><small v-if="hasChildren(row.id)" class="menu-child-count">{{childCounts.get(row.id)}}</small><span v-if="branchBusy.has(row.id)" class="muted">加载中…</span></span></td>
<td><span class="menu-kind" :class="{top:row.kind==='TOP_MENU'}">{{row.displayArea==='HEADER'?'顶部快捷':row.displayArea==='HIDDEN'?'隐藏入口':row.kind==='TOP_MENU'?'顶部菜单':'左侧菜单'}}</span></td>
<td>{{label(row.pageKey)}}</td><td>{{row.sortOrder}}</td>
<td><span class="pill" :class="row.enabled?'green':'gray'">{{row.enabled?'启用':'停用'}}</span></td><td>{{row.minLevel}}</td>
<td><span class="menu-row-actions">
<button v-if="auth.can('permissions:write')" @click="create(row)">新增下级</button>
<button v-if="auth.can('permissions:write')" @click="edit(row)">编辑</button>
<button @click="authorize(row)">授权</button>
<span v-if="auth.can('permissions:write')" :title="hasChildren(row.id)?'请先移动或删除下级菜单':undefined"><button class="remove" :disabled="hasChildren(row.id)" @click="remove(row)">删除</button></span>
</span></td></template></tr></tbody></table></div><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/><small class="muted">顶部菜单与每个目录的子菜单分别分页，默认 10 条，可选 50 / 100 / 1000；目录下方可翻页查看全部子菜单。跨页移动可使用“移动到”。</small><div class="table-footer">拖到行前后调整顺序，拖入任意菜单成为其下级；页面升降级保留地址和授权，移动后按新上级校验权限。支持多级嵌套和整棵子树移动，禁止形成循环。</div></section></template>
<AccessWorkspace v-else :key="revision" menus :initial-resource-id="selected"/>
<el-dialog v-model="moveDialog" title="移动菜单" width="min(500px,94vw)" :close-on-click-modal="false" :close-on-press-escape="!moving" :show-close="!moving">
  <p class="menu-move-name">{{movingRow?.name}}</p>
  <el-form label-position="top" :disabled="moving">
    <el-form-item label="目标层级"><el-select v-model="targetParent" :empty-values="[null,undefined]" aria-label="目标层级" @change="beforeId=''" style="width:100%"><el-option value="" label="顶部菜单（第一级）"/><el-option v-for="top in availableParents" :key="top.id" :value="top.id" :label="top.name+' 下级'" /></el-select></el-form-item>
    <el-form-item label="放置位置"><el-select v-model="beforeId" :empty-values="[null,undefined]" aria-label="放置位置" style="width:100%"><el-option value="" label="放在最后"/><el-option v-for="item in destinationSiblings" :key="item.id" :value="item.id" :label="'放在「'+item.name+'」之前'"/></el-select></el-form-item>
    <div class="access-explain">页面地址和原有授权保持不变，访问权限会按新上级重新校验。目录移动后仍只作为分组，不自动生成重复页面。</div>
  </el-form>
  <template #footer><el-button :disabled="moving" data-audit="cancel" @click="moveDialog=false">取消</el-button><el-button type="primary" :loading="moving" data-audit="layout" @click="confirmMove">保存位置</el-button></template>
</el-dialog>
<el-dialog v-model="dialog" :title="draft?.id?'编辑菜单':'新增菜单'" width="min(640px,94vw)" :close-on-click-modal="false"><el-form v-if="draft" label-position="top" :disabled="saving"><div class="menu-form-grid"><el-form-item label="菜单名称" required><el-input v-model="draft.name" maxlength="100" placeholder="例如：销售管理" aria-label="菜单名称"/></el-form-item><el-form-item label="菜单层级" required><el-radio-group v-model="draft.kind" :disabled="!!draft.id" @change="changeKind"><el-radio-button value="TOP_MENU">顶部菜单</el-radio-button><el-radio-button value="SIDE_MENU">左侧菜单</el-radio-button></el-radio-group></el-form-item><el-form-item v-if="draft.kind==='SIDE_MENU'" label="上级菜单" required><el-select v-model="draft.parentId" filterable aria-label="上级菜单"><el-option v-for="top in parents" :key="top.id" :value="top.id" :label="top.name+(top.enabled?'':'（已停用）')"/></el-select></el-form-item><el-form-item label="绑定页面" required><el-select v-model="draft.pageKey" filterable aria-label="绑定页面" @change="draft.linkUrl=''"><el-option :value="''" label="仅作为菜单分组（不打开页面）"/><el-option-group v-for="group in pageGroups" :key="group.label" :label="group.label"><el-option v-for="page in group.items" :key="page.key" :value="page.key" :label="page.name+(occupied(page.key)?'（已绑定）':'')" :disabled="occupied(page.key)"/></el-option-group></el-select></el-form-item><el-form-item label="电脑端展示位置"><el-select v-model="draft.displayArea" aria-label="电脑端展示位置"><el-option value="NAVIGATION" label="普通导航（顶部 / 左侧）"/><el-option value="HEADER" label="顶部右侧 · 快捷入口" :disabled="!!draft.id&&hasChildren(draft.id)"/><el-option value="HIDDEN" label="隐藏菜单 · 保留页面授权" :disabled="!!draft.id&&hasChildren(draft.id)"/></el-select></el-form-item><el-form-item label="菜单图标"><IconPicker v-model="draft.icon" :allowed="icons" :disabled="saving"/></el-form-item><el-form-item label="显示顺序"><el-input-number v-model="draft.sortOrder" :min="0" :max="9999" :precision="0" controls-position="right" aria-label="显示顺序"/></el-form-item><el-form-item label="最低安全等级"><el-input-number v-model="draft.minLevel" :min="0" :max="100" :precision="0" controls-position="right" aria-label="最低安全等级"/></el-form-item><el-form-item label="菜单状态"><el-switch v-model="draft.enabled" active-text="启用" aria-label="菜单状态"/></el-form-item></div><el-form-item v-if="draft.pageKey==='link'" label="网页地址" required><el-input v-model="draft.linkUrl" maxlength="2000" placeholder="https://example.com 或已登记的站内路径" aria-label="网页地址"/><small>新窗口打开；外部网站独立登录。地址中请勿放置密码或密钥。</small></el-form-item><el-form-item label="菜单说明"><el-input v-model="draft.description" type="textarea" :rows="2" maxlength="300" show-word-limit placeholder="说明本栏目用途"/></el-form-item><div class="access-explain" style="margin-bottom:0">{{draft.kind==='TOP_MENU'&&!draft.pageKey?'添加左侧菜单后，顶部模块才会在有权限的员工门户显示。':pages.find(p=>p.key===draft.pageKey)?.description}}<br>{{draft.id?'移动菜单或更换页面会同步改变访问范围；既有授权规则保留。':'初始授权为平台管理员，保存后可通过“授权”设置部门、人员、角色和等级范围。'}}</div></el-form><template #footer><el-button :disabled="saving" @click="dialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存菜单</el-button></template></el-dialog>
</template>

<style scoped>.menu-management .menu-toolbar .menu-module-filter{width:210px;min-width:210px;flex-shrink:0}.menu-children-link{font-size:11px;margin-left:8px}.menu-expand{border:0;background:transparent;width:22px;height:26px;padding:3px;display:inline-flex;align-items:center;justify-content:center;color:#7890b0;cursor:pointer;flex-shrink:0}.menu-expand:disabled{cursor:default}.menu-expand .icon{width:15px;height:15px}.menu-child-count{padding:1px 6px;background:#eef3fa;color:#7890af;border-radius:8px;margin-left:7px;font-weight:400}.branch-pager{display:flex;align-items:center;justify-content:space-between;gap:16px;background:#f8fafd;padding:0 14px;color:#8190a5;font-size:12px}.branch-pager :deep(.page-bar){border:0;padding:8px 0}.menu-tree-context{display:flex;align-items:center;gap:16px;padding:14px 18px;border-top:1px solid #edf1f6;color:#4b617e;font-size:12px}.menu-tree-context>span{margin-left:auto;color:#8996a9}.branch-error{color:#bd5555;padding:12px}.menu-row-name{min-height:30px}
.menu-row-actions{display:inline-flex;gap:16px;align-items:center;white-space:nowrap}
.menu-row-actions button{cursor:pointer;padding:4px 0;border:none;background:none;color:var(--el-color-primary);font:inherit;font-size:12px}
.menu-row-actions .remove{color:var(--el-color-danger)}.menu-row-actions button:disabled{color:var(--el-disabled-text-color);cursor:not-allowed}
.menu-tree-scroll{max-width:100%;overflow-x:auto}.menu-tree-table{border-spacing:0;width:100%;min-width:960px;color:var(--el-text-color-regular);font-size:13px}
.menu-tree-table th,.menu-tree-table td{padding:8px 12px;text-align:left;border-bottom:1px solid var(--el-border-color-lighter);background:var(--el-bg-color)}
.menu-tree-table th{color:var(--el-text-color-secondary);background:var(--el-fill-color-light);white-space:nowrap}
.menu-tree-table tr:hover>td{background:var(--el-fill-color-lighter)}.menu-tree-table tr>:last-child:not([colspan]){position:sticky;right:0}
.menu-tree-table td[colspan]{padding:0}.menu-tree-table td.menu-empty{padding:20px;text-align:center}
.menu-kind{border:1px solid var(--el-border-color);border-radius:4px;font-size:12px;padding:2px 6px;white-space:nowrap}.menu-kind.top{color:var(--el-color-primary);border-color:var(--el-color-primary-light-7)}
.menu-row-name{gap:7px}</style>
