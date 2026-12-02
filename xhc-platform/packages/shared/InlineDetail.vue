<script setup lang="ts">
defineOptions({inheritAttrs:false})
defineProps<{title:string;modelValue:boolean}>()
</script>
<template>
 <section class="crm-record-page panel" :aria-label="title" :aria-busy="!modelValue">
  <template v-if="modelValue"><slot/><footer><slot name="footer"/></footer></template>
  <p v-else role="status">正在打开业务详情…</p>
 </section>
</template>
<style scoped>
.crm-record-page{padding:clamp(14px,2vw,28px);min-width:0}
.crm-record-page>footer{margin-top:20px;border-top:1px solid var(--sys-line,#e1e7ef);padding-top:12px;display:flex;justify-content:flex-end}
</style>
