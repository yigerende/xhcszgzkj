<script setup lang="ts">
import {computed,inject} from 'vue'
import icons from './theme/icons.json'
import suiteIcons from './theme/clarity-icons.json'
import {systemThemeSuite} from './system-theme'
import {softPortalIcons,solidGlyphs,portalIconInk} from './theme/portal-icon-style'
const props=defineProps<{name:string}>()
const soft=inject(softPortalIcons,null)
const glyph=computed(()=>(systemThemeSuite.value!=='current'?(suiteIcons as Record<string,string>)[props.name]:null)||(icons as Record<string,string>)[props.name]||icons.grid)
</script>
<template>
 <svg v-if="soft" class="icon portal-soft-icon" :data-icon="name" viewBox="0 0 40 40" aria-hidden="true">
  <g :color="portalIconInk(name)" stroke="none" stroke-linecap="round" stroke-linejoin="round">
   <circle class="portal-icon-halo" cx="20" cy="20" r="19.5" fill="currentColor"/>
   <g v-if="solidGlyphs[name]" transform="translate(8 8)" v-html="solidGlyphs[name]"/>
   <template v-else>
    <rect x="8.5" y="8.5" width="23" height="23" rx="5" fill="currentColor"/>
    <g transform="translate(11.2 11.2) scale(.735)" fill="none" stroke="white" stroke-width="2.2" v-html="glyph"/>
   </template>
  </g>
 </svg>
 <svg v-else class="icon" viewBox="0 0 24 24" aria-hidden="true" v-html="glyph"/>
</template>
<style scoped>
.portal-icon-halo{fill-opacity:.11}
:global([data-theme=dark]) .portal-icon-halo{fill-opacity:.23}
</style>
