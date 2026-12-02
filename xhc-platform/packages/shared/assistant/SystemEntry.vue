<script setup lang="ts">
import {computed} from 'vue'
import {branding} from '../branding'
import BrandBadge from '../BrandBadge.vue'
import {clientUrl} from './urls'
const props=defineProps<{mobile?:boolean;to:string}>()
const url=computed(()=>clientUrl(props.mobile?'assistant-mobile':'assistant'))
</script>
<template><a v-if="url" :href="url" :target="mobile?undefined:'_blank'" rel="noopener" class="assistant-system-entry" :aria-label="'打开'+branding.assistantName" :title="branding.assistantName" data-audit="link"><BrandBadge :mark="branding.assistantMark" :theme="branding.assistantTheme" :image="branding.assistantImageUrl" :motion="branding.assistantMotion"/></a><router-link v-else :to="to" class="assistant-system-entry" :aria-label="'打开'+branding.assistantName" data-audit="link"><BrandBadge :mark="branding.assistantMark" :theme="branding.assistantTheme" :image="branding.assistantImageUrl" :motion="branding.assistantMotion"/></router-link></template>
<style scoped>.assistant-system-entry{display:grid;place-items:center;flex:0 0 44px;width:44px;height:44px;border-radius:12px;text-decoration:none;outline-offset:2px;-webkit-tap-highlight-color:transparent}.assistant-system-entry:focus-visible{outline:2px solid #5478e5}.assistant-system-entry:hover :deep(.brand-frame){transform:translateY(-1px)}.assistant-system-entry :deep(.brand-frame){width:36px;height:36px}@media print{.assistant-system-entry{display:none}}</style>
