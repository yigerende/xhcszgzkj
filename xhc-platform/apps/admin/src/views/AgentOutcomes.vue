<script setup lang="ts">
import HtmlGuide from '../../../../packages/shared/HtmlGuide.vue'
import html from '../../../../../方案/芯华超Agent-全部门岗位赋能目标与验收方案.html?raw'
import handbook from '../../../../../方案/项目总约束手册.md?url&no-inline'
import experts from '../../../../../方案/芯华超-企业业务Agent与专家体系建设方案.html?url&no-inline'
import rd from '../../../../../方案/研发管理-后台配置与使用说明.md?url&no-inline'
import performance from '../../../../../方案/人事绩效管理-配置与使用说明.md?url&no-inline'
import linkage from '../../../../../方案/门户业务同源与财务人事演示联调说明.md?url&no-inline'
const links={
  '芯华超Agent-云端与员工电脑完整建设方案.html':'/agent?view=plan',
  '项目总约束手册.md':handbook,
  '芯华超-企业业务Agent与专家体系建设方案.html':experts,
  '研发管理-后台配置与使用说明.md':rd,
  '人事绩效管理-配置与使用说明.md':performance,
  '门户业务同源与财务人事演示联调说明.md':linkage,
}
</script>
<template><HtmlGuide :html="html" :links="links" title="芯华超 Agent · 全部门岗位赋能目标与验收方案"/></template>
