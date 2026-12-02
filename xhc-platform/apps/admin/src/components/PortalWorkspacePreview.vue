<script setup lang="ts">
import PortalMobileMetrics from '../../../../packages/shared/PortalMobileMetrics.vue'
import PortalWidget from '../../../../packages/shared/PortalWidget.vue'
import PortalChartSketch from './PortalChartSketch.vue'
defineProps<{widget:any}>()
</script>
<template>
 <div v-if="widget.type==='apps'" @click.capture="($event.target as HTMLElement).closest('a')&&$event.preventDefault()"><PortalWidget :widget="widget" mobile compact/></div>
 <section v-else-if="widget.type==='kpi'" class="pa kpi"><header v-if="widget.showHeader!==false"><h2>{{widget.title}}</h2></header><PortalMobileMetrics :metrics="widget.analysis.metrics.map((m:any)=>({...m,value:null,status:'PREVIEW'}))"/></section>
 <section v-else class="portal-widget"><header v-if="widget.showHeader!==false"><h2>{{widget.title}}</h2><span class="workspace-preview-all">查看全部 →</span></header><PortalChartSketch v-if="['trend','ranking','composition'].includes(widget.type)" :widget="widget"/><div v-else class="workspace-preview-list"><div v-for="i in Math.max(1,Math.min(10,Number(widget.appearance?.mobilePreviewLimit)||3))" :key="i" class="workspace-preview-record"><b>业务记录标题</b><span>摘要信息 · 业务状态</span></div></div></section>
</template>
<style scoped>.workspace-preview-all{font-size:11px;color:var(--muted,#718197);line-height:40px}.workspace-preview-list{padding:0 16px 8px}.workspace-preview-record{padding:13px 0;min-height:64px;border-bottom:1px solid var(--line,#e7edf5)}.workspace-preview-record:last-child{border:0}.workspace-preview-record b{display:block;font-size:13px;font-weight:500;color:var(--text,#21334e)}.workspace-preview-record span{display:block;font-size:11px;color:var(--muted,#718197);margin-top:4px}</style>
