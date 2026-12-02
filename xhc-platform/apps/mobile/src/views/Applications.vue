<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useMobileNavigation } from '../navigation'
import MenuGrid from '../components/MenuGrid.vue'
import {useAuth} from '../../../../packages/shared/auth'
const auth=useAuth()
const search = ref(''), route = useRoute(), { pages } = useMobileNavigation()
const title = computed(() => pages.value.find(item => item.path === route.path)?.name || '工作应用')
const anyMatch = computed(() => pages.value.some(item => item.name.includes(search.value)))
</script>
<template><div class="m-page-title"><h1>{{title}}</h1></div><van-search v-model="search" placeholder="搜索应用" background="transparent" shape="round"/><MenuGrid :search="search"/></template>
