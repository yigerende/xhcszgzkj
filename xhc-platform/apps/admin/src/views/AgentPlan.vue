<script setup lang="ts">
import HtmlGuide from '../../../../packages/shared/HtmlGuide.vue'
import html from '../../../../../方案/芯华超Agent-云端与员工电脑完整建设方案.html?raw'
import handbook from '../../../../../方案/项目总约束手册.md?url&no-inline'
import design from '../../../../../方案/芯华超助手-独立客户端与双执行架构设计.md?url&no-inline'
import preview from '../../../../../方案/芯华超助手-独立工作台预览.html?url&no-inline'
import usage from '../../../../../方案/芯华超助手-前端使用与运行说明.md?url&no-inline'
const links={
  '项目总约束手册.md':handbook,
  '芯华超助手-独立客户端与双执行架构设计.md':design,
  '芯华超助手-独立工作台预览.html':preview,
  '芯华超助手-前端使用与运行说明.md':usage,
}
</script>
<template><HtmlGuide :html="html" :links="links" title="芯华超 Agent · 云端与员工电脑完整建设方案"/></template>
