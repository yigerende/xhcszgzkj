<script setup lang="ts">
import ServerTable from "./ServerTable.vue"
const listRevision=ref(0)
import {ref,onMounted} from 'vue'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import {ElMessage} from 'element-plus'
interface User {username:string;display_name:string;manager_username:string|null;org_id:string;enabled:boolean;version:number}
interface Department {id:string;name:string;parent_id:string|null;enabled:boolean;version:number;leader_username:string|null}
const auth=useAuth(),data=ref<{users:User[];departments:Department[]}>(),error=ref(''),busy=ref(false),tab=ref('users')
async function load(){busy.value=true;try{data.value=await api('/admin/reporting-relations');listRevision.value++}catch(e){error.value=(e as Error).message}finally{busy.value=false}}
async function save(kind:string,id:string,version:number,person:string|null){busy.value=true;error.value='';try{await api('/admin/reporting-relations/'+kind+'/'+id,{method:'PUT',body:JSON.stringify({version,person})});ElMessage.success('审批组织关系已更新');await load()}catch(e){error.value=(e as Error).message}finally{busy.value=false}}
onMounted(load)
</script>
<template><div class="reporting"><p>维护公司自己的汇报关系。新到达节点按当前关系解析；已经生成的审批任务保留原人员。</p><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-tabs v-model="tab"><el-tab-pane name="users" label="员工直属上级"/><el-tab-pane name="departments" label="部门负责人"/></el-tabs><ServerTable v-if="tab==='users'" endpoint="/admin/lists/relations-users" :refresh="listRevision" max-height="600" v-loading="busy"><el-table-column prop="display_name" label="员工" width="150"/><el-table-column label="直属上级"><template #default="{row}"><el-select v-model="row.manager_username" clearable filterable placeholder="未设置" :disabled="busy||!auth.can('permissions:write')||!auth.can('org:write')||!auth.can('users:write')" @change="save('users',row.username,row.version,row.manager_username)"><el-option v-for="u in data?.users.filter(x=>x.enabled&&x.username!==row.username)" :key="u.username" :value="u.username" :label="u.display_name+' · '+u.username"/></el-select></template></el-table-column></ServerTable><ServerTable v-else endpoint="/admin/lists/relations-departments" :refresh="listRevision" max-height="600" v-loading="busy"><el-table-column prop="name" label="部门" width="150"/><el-table-column label="部门负责人"><template #default="{row}"><el-select v-model="row.leader_username" clearable filterable placeholder="未设置" :disabled="busy||!auth.can('permissions:write')||!auth.can('org:write')||!auth.can('users:write')" @change="save('departments',row.id,row.version,row.leader_username)"><el-option v-for="u in data?.users.filter(x=>x.enabled)" :key="u.username" :value="u.username" :label="u.display_name+' · '+u.username"/></el-select></template></el-table-column></ServerTable></div></template>
<style scoped>.reporting p{color:#7386a0;font-size:13px;line-height:1.9;margin:0 0 18px}.reporting .el-select{width:100%}</style>
