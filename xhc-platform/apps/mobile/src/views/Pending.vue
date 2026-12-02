<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '../../../../packages/shared/Icon.vue'
const route = useRoute()
const assistant = computed(() => route.path === '/assistant')
</script>
<template><div class="m-page-title"><h1>{{assistant?'业务助手':'知识中心'}}</h1></div><section class="m-pending"><span class="m-app-icon"><Icon :name="assistant?'sparkles':'file'"/></span><h2>{{assistant?'业务助手尚未接入':'知识内容尚未接入'}}</h2><p>{{assistant?'后续在这里咨询业务知识、准备申请和处理授权任务。当前尚未连接 Agent 执行服务。':'后续在这里查询制度、产品知识与业务经验。当前尚未连接知识库。'}}</p><van-tag plain type="primary">待建设</van-tag></section></template>
