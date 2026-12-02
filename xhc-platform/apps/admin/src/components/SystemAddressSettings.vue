<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {loadSystemAddresses} from '../../../../packages/shared/system-addresses'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import {ElMessage} from 'element-plus'
const auth=useAuth(),draft=ref<any>(),busy=ref(false),error=ref('')
const fields=[{key:'api_url',name:'系统服务地址',hint:'用于飞书免登回调与外部集成，例如 https://work.example.com'},{key:'pc_url',name:'员工 PC 地址',hint:'电脑端工作门户访问地址'},{key:'mobile_url',name:'员工手机端地址',hint:'包含手机入口路径，例如 https://work.example.com/m'},{key:'admin_url',name:'管理后台地址',hint:'管理控制台访问地址'},{key:'agent_pc_url',name:'Agent PC 地址',hint:'独立助手电脑端入口'},{key:'agent_mobile_url',name:'Agent 手机端地址',hint:'独立助手手机端入口'}]
async function load(){try{draft.value=await api('/admin/system-addresses')}catch(e){error.value=(e as Error).message}}
async function save(){busy.value=true;error.value='';try{draft.value=await api('/admin/system-addresses',{method:'PUT',body:JSON.stringify(draft.value)});await loadSystemAddresses(true);ElMessage.success('访问地址已保存')}catch(e){error.value=(e as Error).message}finally{busy.value=false}}
onMounted(load)
</script>
<template><section class="panel address-settings"><header><h2>系统访问地址</h2><p>统一维护各端正式入口。移动应用、飞书主页和免登回调使用这里的地址。</p></header><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-form v-if="draft" label-position="top" @submit.prevent="save"><div class="address-grid"><el-form-item v-for="field in fields" :key="field.key" :label="field.name"><el-input v-model="draft[field.key]" clearable maxlength="500" placeholder="暂未配置" :disabled="!auth.can('addresses:write')"/><small>{{field.hint}}</small></el-form-item></div><div class="address-footer"><span>未填写时保留为空，不会生成正式外部链接。</span><el-button type="primary" :loading="busy" :disabled="!auth.can('addresses:write')" native-type="submit">保存访问地址</el-button></div></el-form></section></template>
<style scoped>.address-settings{padding:26px;margin-bottom:22px}.address-settings h2{font-size:17px;margin:0 0 8px}.address-settings header p{font-size:12px;color:var(--muted,#8192aa);margin:0 0 24px}.address-grid{display:grid;grid-template-columns:1fr 1fr;gap:0 24px}.address-grid small{font-size:11px;color:var(--muted,#8392a8);line-height:1.8;margin-top:5px}.address-footer{display:flex;align-items:center;justify-content:space-between;border-top:1px solid var(--line,#e5ebf3);padding-top:18px}.address-footer span{color:var(--muted,#8291a8);font-size:12px}@media(max-width:700px){.address-grid{grid-template-columns:1fr}.address-footer{gap:14px;align-items:flex-start;flex-direction:column}}</style>
