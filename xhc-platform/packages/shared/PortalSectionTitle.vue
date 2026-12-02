<script setup lang="ts">
import Icon from './Icon.vue'
defineProps<{widget:any}>()
</script>
<template><div class="portal-section-title" :class="{'has-icon':widget.appearance?.icon}"><span v-if="widget.appearance?.icon" class="portal-section-symbol"><Icon :name="widget.appearance.icon"/></span><div><h2>{{widget.title}}</h2><p v-if="widget.appearance?.caption">{{widget.appearance.caption}}</p></div></div></template>
<style scoped>
.portal-section-title{display:flex;align-items:center;gap:11px;min-width:0}.portal-section-title>div{min-width:0}.portal-section-title h2{margin:0;line-height:1.5;font-size:15px;font-weight:600;color:#304b6e}.portal-section-title.has-icon h2:before{display:none!important}.portal-section-title p{font-size:12px;line-height:1.65;color:#728096;margin:4px 0 0;font-weight:400}.portal-section-symbol{width:35px;height:35px;display:grid;place-items:center;flex:none;border-radius:10px;background:color-mix(in srgb,var(--widget-accent,#3567bd) 9%,white);color:var(--widget-accent,#3567bd)}.portal-section-symbol svg{width:19px;height:19px}
</style>
