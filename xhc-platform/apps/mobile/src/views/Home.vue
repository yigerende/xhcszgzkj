<script setup lang="ts">
import {watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {useAuth} from '../../../../packages/shared/auth'
import {homePath} from '../workbench'
const auth=useAuth(),route=useRoute(),router=useRouter()
watch(()=>auth.user,user=>{
 if(!user)return
 const alias=route.query.portal?'/portals/'+String(route.query.portal):route.path
 void router.replace(user.mobileDeskRoutes?.[alias]||homePath(user))
},{immediate:true})
</script>
<template><van-loading vertical>正在打开工作台</van-loading></template>
