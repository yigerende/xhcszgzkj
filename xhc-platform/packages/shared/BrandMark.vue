<script setup lang="ts">
import {computed,useId} from 'vue'
import catalog from '../../server/src/main/resources/branding/marks.json'
import type {BrandMark,BrandTheme} from './branding'
const props=withDefaults(defineProps<{mark?:BrandMark;theme?:BrandTheme;image?:string}>(),{mark:'SPARK_X',theme:'OCEAN',image:''})
const gradient=useId().replace(/[^a-zA-Z0-9_-]/g,'')+'-brand'
const palette=computed(()=>catalog.themes[props.theme]),paths=computed(()=>catalog.marks[props.mark].paths as {d:string;stroke?:boolean;opacity:number}[])
</script>
<template>
 <img v-if="image" :src="image" alt="" class="brand-glyph custom" draggable="false">
 <svg v-else class="brand-glyph" :class="{'spark-x':mark==='SPARK_X','ai-mark':mark==='AI'}" viewBox="0 0 64 64" aria-hidden="true">
  <defs><linearGradient :id="gradient" x1="0" y1="0" x2="1" y2="1"><stop :stop-color="palette.start"/><stop offset="1" :stop-color="palette.end"/></linearGradient></defs>
  <rect v-if="!['SPARK_X','AI'].includes(mark)" x="1" y="1" width="62" height="62" rx="17" :fill="'url(#'+gradient+')'"/>
  <rect v-if="!['SPARK_X','AI'].includes(mark)" x="2" y="2" width="60" height="60" rx="16" fill="none" stroke="white" stroke-opacity=".22"/>
  <path v-for="(p,i) in paths" :key="i" :class="mark==='SPARK_X'?'spark-part-'+i:undefined" :d="p.d" :fill="p.stroke?'none':'white'" :stroke="p.stroke?(['SPARK_X','AI'].includes(mark)?palette.ink:palette.accent):'none'" :stroke-width="['SPARK_X','AI'].includes(mark)?2.7:2" stroke-linejoin="round" stroke-linecap="round" :opacity="p.opacity"/>
  <text v-if="mark==='XIN'" x="32" y="44" text-anchor="middle" font-family="'Microsoft YaHei',sans-serif" font-size="37" font-weight="700" fill="white">芯</text>
  <text v-if="mark==='CHIP'" x="32" y="46" text-anchor="middle" font-family="Arial,sans-serif" font-size="5.7" font-weight="700" letter-spacing="1.5" :fill="palette.accent">XHC</text>
 </svg>
</template>
<style scoped>.brand-glyph{display:block;width:100%;height:100%;flex:none}.brand-glyph.custom{object-fit:contain;border-radius:27%;background:transparent}</style>
