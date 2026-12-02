<script setup lang="ts">
import Icon from './Icon.vue'
defineProps<{widgets:any[];counts:Record<string,number|undefined>;dynamic:boolean}>()
const emit=defineEmits<{preview:[widget:any]}>()
</script>
<template>
<div v-if="widgets.length" class="po-counts" aria-label="业务记录数量">
<button v-for="w in widgets" :key="w.id" :disabled="counts[w.id]==null" @click="emit('preview',w)">
<span class="pb-metric-label">
<Icon :name="w.appearance?.icon||(w.type==='crmRecords'?'briefcase':'table')" class="pb-metric-icon"/><span>{{w.title}}</span></span>
<strong :key="dynamic?counts[w.id]:undefined" :class="{'portal-reading':counts[w.id]!=null}">{{counts[w.id]?.toLocaleString('zh-CN')??'—'}}</strong>
</button>
</div>
</template>
