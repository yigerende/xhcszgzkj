<script setup lang="ts">
defineProps<{index:number}>()
</script>
<template><span class="market-symbol" aria-hidden="true"><svg viewBox="0 0 32 32" fill="currentColor">
<g v-if="index%6===0"><circle cx="16" cy="16" r="14"/><path d="m10 9 6 8 6-8m-6 8v7m-5-8h10m-10 4h10" class="knockout"/></g>
<g v-else-if="index%6===1"><rect x="4" y="8" width="24" height="21" rx="5"/><path d="M11 8V7a5 5 0 0 1 10 0v1" fill="none" stroke="currentColor" stroke-width="2.8"/><path d="m10.5 18 4 3 7-8" class="knockout"/></g>
<g v-else-if="index%6===2"><circle cx="16" cy="9" r="6"/><path d="M4 27c0-7 5-12 12-12s12 5 12 12c-6 3-18 3-24 0Z"/></g>
<g v-else-if="index%6===3"><rect x="4.5" y="7.5" width="23" height="22" rx="5"/><path d="M11 9V7a5 5 0 0 1 10 0v2" stroke="currentColor" fill="none" stroke-width="2.5"/><path d="M16 14v4l3 1.5m2-2a5 5 0 1 1-7.5-4.4" class="knockout"/></g>
<path v-else-if="index%6===4" d="M3 6c0-1 1-2 3-2h20c3 0 4 2 2 4l-9 10v7l-5 3c-1 0-2-1-2-2v-8L4 9C3 8 3 7 3 6Z"/>
<g v-else><ellipse cx="16" cy="7" rx="12" ry="5"/><path d="M4 10c6 5 18 5 24 0v5c-3 6-21 6-24 0zm0 8c6 4 18 4 24 0v5c-3 6-21 6-24 0z"/></g></svg></span></template>
<style scoped>.market-symbol{width:35px;height:35px;display:grid;place-items:center;flex:none;color:var(--tile);border-radius:50%;background:radial-gradient(closest-side,color-mix(in srgb,var(--tile) 21%,white),color-mix(in srgb,var(--tile) 9%,white) 86%,transparent)}.market-symbol svg{width:24px;height:24px;filter:drop-shadow(0 2px 2px color-mix(in srgb,var(--tile) 24%,transparent))}.knockout{stroke:white;fill:none;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}</style>
