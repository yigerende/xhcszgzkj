<script setup lang="ts">
import {ref,onMounted} from 'vue'
import {api} from './api'
const config=ref<any>(),error=ref(''),message=ref(''),busy=ref(false),secret=ref('')
async function load(){try{config.value=await api('/documents/office/config')}catch(e){error.value=(e as Error).message}}
async function save(){busy.value=true;error.value='';message.value='';try{config.value=await api('/documents/office/config',{method:'PUT',body:JSON.stringify({...config.value,secret:secret.value||null})});secret.value='';message.value='配置已保存，旧编辑会话已失效，请重新打开文档'}catch(e){error.value=(e as Error).message}finally{busy.value=false}}
async function test(){busy.value=true;error.value='';try{const r=await api('/documents/office/test',{method:'POST'});message.value=r.message}catch(e){error.value=(e as Error).message}finally{busy.value=false}}
onMounted(load)
</script>
<template><div class="office-config"><el-alert v-if="error" type="error" :title="error" :closable="false"/><el-alert v-if="message" type="info" :title="message" :closable="false"/><p>在线编辑使用独立的 ONLYOFFICE Docs 服务，文件、版本和访问权限由本系统管理。</p><el-form v-if="config" label-position="top" :disabled="busy"><el-form-item label="启用 Office 在线编辑"><el-switch v-model="config.enabled"/></el-form-item><el-form-item label="浏览器访问地址"><el-input v-model="config.public_url" placeholder="https://office.company.com"/></el-form-item><el-form-item label="服务端内部地址"><el-input v-model="config.internal_url" placeholder="http://127.0.0.1:18180"/></el-form-item><el-form-item label="本系统回调地址"><el-input v-model="config.callback_base" placeholder="http://127.0.0.1:18080"/></el-form-item><el-form-item :label="'JWT 签名密钥'+(config.hasSecret?'（已配置，留空保持原值）':'')"><el-input v-model="secret" type="password" autocomplete="new-password" placeholder="至少 32 个字符，与编辑服务一致"/></el-form-item><p>地址须在服务端允许列表中。健康检查只验证服务连通，打开文档、修改并保存成功后才能确认完整接通。</p><el-button type="primary" :loading="busy" @click="save">保存配置</el-button><el-button :disabled="busy||!config.enabled" @click="test">检查连接</el-button></el-form></div></template>
<style scoped>.office-config p{font-size:12px;color:#8798ae;line-height:1.8;margin:15px 0 22px}.office-config .el-alert{margin:10px 0}</style>
