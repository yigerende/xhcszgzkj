<script setup lang="ts">
import { useMenuAccess } from '../../../../packages/shared/access'
const { firstPath } = useMenuAccess()
</script>
<template><div class="m-empty-panel"><van-empty description="当前账号无权访问此页面"/><p class="m-help">请联系管理员核对菜单授权和安全等级。</p><router-link v-if="firstPath!=='/no-access'" :to="firstPath" class="m-text-link">返回可用工作入口 →</router-link></div></template>
