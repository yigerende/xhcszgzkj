<script setup lang="ts">
import {currentTheme,setTheme} from './theme'
</script>
<template><button type="button" class="theme-toggle" data-audit="layout" :aria-pressed="currentTheme==='dark'" :aria-label="currentTheme==='dark'?'切换浅色主题':'切换深色主题'" :title="currentTheme==='dark'?'切换浅色主题':'切换深色主题'" @click="setTheme(currentTheme==='dark'?'light':'dark')"><svg v-if="currentTheme==='dark'" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg><svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 14.2A8.8 8.8 0 0 1 9.8 3.5 8.8 8.8 0 1 0 20.5 14.2Z"/></svg></button></template>
<style scoped>
.theme-toggle{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;flex:0 0 36px;border:1px solid transparent;border-radius:10px;background:transparent;color:#65748a;cursor:pointer;padding:8px;transition:background .15s,color .15s}
.theme-toggle:hover{background:#eef3fa;color:#3568cf}.theme-toggle:focus-visible{outline:2px solid #729ae9;outline-offset:2px}.theme-toggle svg{display:block;width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.65;stroke-linecap:round;stroke-linejoin:round}
@media(max-width:680px){.theme-toggle{width:44px;height:44px;flex-basis:44px}}
@media(prefers-reduced-motion:reduce){.theme-toggle{transition:none}}
@media print{.theme-toggle{display:none!important}}
</style>
