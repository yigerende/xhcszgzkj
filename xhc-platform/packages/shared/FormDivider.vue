<script setup lang="ts">
import type {FormDivider} from './form-dividers'
import './form-dividers.css'
defineProps<{divider:FormDivider}>()
</script>
<template><section class="form-divider" :data-divider="divider.id" :data-divider-style="divider.style" :data-divider-tone="divider.tone" aria-label="表单分隔"><div class="form-divider-heading"><h3>{{divider.title}}</h3></div><p v-if="divider.description">{{divider.description}}</p></section></template>
