<script setup lang="ts">
import {useAuth} from './auth'
import {useMenuAccess} from './access'
const auth=useAuth(),{firstPath}=useMenuAccess()
const isAdmin=document.body.classList.contains('ep-admin')
</script>
<template><el-result icon="warning" title="当前页面暂不可访问" sub-title="请联系管理员核对菜单授权和安全等级。"><template #extra><el-button v-if="!isAdmin&&firstPath!=='/no-access'" @click="$router.push(firstPath)">返回可用门户</el-button><el-button @click="auth.load">刷新权限</el-button></template></el-result></template>
