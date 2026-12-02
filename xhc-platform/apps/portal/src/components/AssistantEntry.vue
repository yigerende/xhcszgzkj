<script setup lang="ts">
import SystemEntry from '../../../../packages/shared/assistant/SystemEntry.vue'
defineProps<{to:string}>()
</script>
<template><SystemEntry :to="to"/></template>
