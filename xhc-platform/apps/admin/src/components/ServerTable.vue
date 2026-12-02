<script setup lang="ts">
import {watch} from 'vue'
import {usePagedList} from '../../../../packages/shared/usePagedList'
import PageBar from '../../../../packages/shared/PageBar.vue'
defineOptions({inheritAttrs:false})
const props=defineProps<{endpoint:string;params?:Record<string,string>;refresh?:number}>(),emit=defineEmits<{loaded:[any[]]}>()
const {rows,page,pageSize,total,busy,error,load}=usePagedList<any>(()=>props.endpoint,()=>props.params||{})
watch(rows,value=>emit('loaded',value))
watch(()=>props.refresh,()=>void load())
defineExpose({load})
</script>
<template><div :aria-busy="busy" :data-list-endpoint="endpoint"><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-table v-bind="$attrs" :data="rows" v-loading="busy"><slot/></el-table><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/></div></template>
