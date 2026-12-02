<script setup lang="ts">
import { activityProblem, retryActivity } from './activity'
</script>
<template><div v-if="activityProblem" class="activity-notice" role="status" data-audit-ignore><span>{{activityProblem}}</span><button @click="retryActivity">重试同步</button></div></template>
<style scoped>.activity-notice{position:fixed;bottom:18px;right:20px;max-width:min(460px,calc(100vw - 40px));z-index:5000;background:#fff8e8;border:1px solid #ebd6a8;color:#79551a;box-shadow:0 8px 24px #172e4d15;border-radius:10px;padding:12px 16px;font-size:13px;line-height:1.7}.activity-notice button{margin-left:12px;border:0;background:transparent;color:#1f60ac;cursor:pointer;white-space:nowrap}</style>
