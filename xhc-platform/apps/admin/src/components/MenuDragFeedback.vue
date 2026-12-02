<script setup lang="ts">
import Icon from '../../../../packages/shared/Icon.vue'
defineProps<{state:{active:boolean;message:string;invalid:boolean};moving:boolean;enabled:boolean}>()
</script>
<template><div class="menu-drag-hint" :class="{'is-invalid':state.invalid}" role="status" aria-live="polite"><Icon name="info"/><span>{{moving?'正在保存菜单位置…':state.message||(!enabled?'清除搜索和状态筛选后，可拖动完整菜单树。':'拖动手柄调整顺序或层级；也可点击手柄选择位置。')}}</span></div></template>
