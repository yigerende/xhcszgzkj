<script setup lang="ts">
import {ref,onMounted,getCurrentInstance} from 'vue'
import {useRoute} from 'vue-router'
import FcDesigner from '@form-create/designer'
import {ElMessage} from 'element-plus'
import {api,ApiError} from '../../../../packages/shared/api'
const designer=ref<any>(),name=ref('基础申请表单'),version=ref(0),busy=ref(false),error=ref('')
const route=useRoute(),formId=String(route.query.id||'general-application')
const app=getCurrentInstance()!.appContext.app
if(!app.component('FormCreate')) app.use(FcDesigner.formCreate)
const initial=[{type:'input',field:'title',title:'申请标题',props:{placeholder:'请输入申请事项'},validate:[{required:true,message:'请填写申请标题'}]},{type:'textarea',field:'description',title:'申请说明',props:{rows:4,placeholder:'请描述申请内容与原因'}}]
async function load(){error.value='';try{const data=await api('/admin/forms/'+encodeURIComponent(formId));name.value=data.name;version.value=data.version;designer.value.setRule(data.rules);designer.value.setOption(data.options)}catch(e){if(e instanceof ApiError&&e.status===404){designer.value.setRule(initial);version.value=0}else error.value=(e as Error).message}}
async function save(){busy.value=true;try{const data=await api('/admin/forms/'+encodeURIComponent(formId),{method:'PUT',body:JSON.stringify({name:name.value,rules:designer.value.getRule(),options:designer.value.getOption(),version:version.value})});version.value=data.version;ElMessage.success('表单草稿已保存')}catch(e){ElMessage.error((e as Error).message)}finally{busy.value=false}}
onMounted(load)
</script>
<template><div class="ep-page-head"><div><h1>表单设计</h1></div><div class="ep-form-toolbar"><el-input v-model="name" maxlength="100" placeholder="表单名称"/><el-button data-audit="reload" @click="load">重新加载</el-button><el-button data-audit="save" type="primary" :loading="busy" @click="save">保存草稿</el-button></div></div><el-alert v-if="error" :title="error" type="error"/><el-alert title="当前设计器支持草稿保存与预览；与业务表单的发布绑定将在下一步接入。" type="info" :closable="false"/><div class="ep-designer-scroll"><div class="ep-form-designer"><FcDesigner ref="designer" height="100%"/></div></div><p class="muted" style="margin-top:12px">{{version ? `已保存版本 ${version}` : '未保存的初始模板'}} · FormCreate 开源设计器</p></template>
