<script setup lang="ts">
import type {ModelSchema} from './model-api'
import Icon from './Icon.vue'
import RecordFilters from './RecordFilters.vue'
defineProps<{schema?:ModelSchema;q:string;filters:Record<string,string>;busy?:boolean;label?:string;placeholder?:string}>()
const emit=defineEmits<{'update:q':[value:string];'update:filters':[value:Record<string,string>];search:[]}>()
</script>
<template><div class="mobile-list-tools">
 <form class="mw-search" role="search" @submit.prevent="emit('search')"><input :value="q" @input="emit('update:q',($event.target as HTMLInputElement).value)" maxlength="100" type="search" enterkeyhint="search" :placeholder="placeholder||'搜索名称 / 编号'" :aria-label="label||'搜索记录'"/><button type="submit" :disabled="busy" aria-label="查询记录"><Icon name="search"/></button></form>
 <RecordFilters v-if="schema?.view?.filters?.length" :schema="schema" :model-value="filters" mobile compact @update:model-value="emit('update:filters',$event)" @search="emit('search')"/>
</div></template>
<style scoped>
.mobile-list-tools{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:start;column-gap:9px;margin:0 0 12px}.mobile-list-tools .mw-search{position:relative;display:block!important;margin:0!important;min-width:0}.mobile-list-tools .mw-search input{display:block;width:100%!important;padding:10px 44px 10px 12px!important;border-radius:10px!important;font-size:16px!important;min-height:44px}.mobile-list-tools .mw-search button{position:absolute;right:0;top:0;width:44px;height:44px;display:grid;place-items:center;padding:0;border:0;background:none;color:#6e839f}.mobile-list-tools .mw-search .icon{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.8}.mobile-list-tools :deep(.record-filters.mobile){grid-column:1/-1;margin:12px 0 0!important;padding:12px!important;border:1px solid #e5ebf4!important;background:#f7f9fd!important}.mobile-list-tools :deep(.mobile-filter-toggle){width:auto;min-width:44px;height:44px;padding:0 6px;gap:4px;font-size:12px;color:#567498}.mobile-list-tools :deep(.mobile-filter-toggle .icon){width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.8}.mobile-list-tools :deep(.mobile-filter-toggle span){padding:2px 4px;font-size:10px}.mobile-list-tools :deep(.mobile-filter-toggle[aria-expanded=true]){color:#3268c6}
</style>
