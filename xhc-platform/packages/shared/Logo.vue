<script setup lang="ts">
withDefaults(defineProps<{monochrome?:boolean}>(),{monochrome:false})
</script>
<template><svg viewBox="0 0 36 36" aria-hidden="true" :style="{color:monochrome?undefined:'#3563e9'}"><path d="M5 6h9l8 12-8 12H5l8-12Z" fill="currentColor"/><path d="M23 6h8l-8 12 8 12h-8l-8-12Z" fill="currentColor" opacity=".45"/></svg></template>
