<script setup lang="ts">
defineProps<{pages:{id:string;title:string}[];active:string}>()
const emit=defineEmits<{select:[id:string]}>()
</script>
<template>
 <label v-if="pages.length>1" class="pc-topic-select">
  <span>专题视图</span>
  <select aria-label="专题视图" :value="active" @change="emit('select',($event.target as HTMLSelectElement).value)">
   <option v-for="p in pages" :key="p.id" :value="p.id">{{p.title}}</option>
  </select>
 </label>
</template>
<style scoped>
.pc-topic-select{display:inline-flex;align-items:center;gap:6px;padding:4px 7px;min-height:32px;box-sizing:border-box;border:1px solid var(--pc-edge);border-radius:6px;background:var(--pc-paper);color:var(--pc-muted);font-size:12px;white-space:nowrap}
.pc-topic-select select{min-width:0;padding:3px;border:0;background:var(--pc-paper);color:var(--pc-ink);font:inherit;font-weight:600;cursor:pointer}
</style>