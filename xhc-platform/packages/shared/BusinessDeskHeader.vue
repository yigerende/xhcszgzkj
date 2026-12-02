<script setup lang="ts">
import {computed} from 'vue'
import GlobalSearch from './GlobalSearch.vue'
import Icon from './Icon.vue'
import AssistantEntry from './assistant/SystemEntry.vue'
import {useAuth} from './auth'
const props=defineProps<{config:any;mobile?:boolean}>()
const auth=useAuth()
const assistant=computed(()=>auth.user?.menus.find(m=>m.pageKey==='assistant')?.path)
const title=computed(()=>props.config.banner?.title||props.config.name)
const featured=computed(()=>props.config.banner?.visible&&props.config.banner?.decoration==='circuit')
const shortDate=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric',weekday:'short'}).format(new Date())
</script>
<template>
 <header v-if="mobile" class="phone-desk-header">
  <div class="phone-desk-meta">
   <router-link to="/applications" aria-label="返回工作应用"><Icon name="chevronRight" class="desk-back-icon"/>芯华超</router-link>
   <time>{{shortDate}}</time>
  </div>
  <div class="phone-desk-title">
   <h1>{{title}}</h1><GlobalSearch mobile trigger-label="搜索业务、应用"/>
   <AssistantEntry v-if="assistant" mobile :to="assistant"/>
  </div>
  <slot/>
 </header>
 <header v-else class="design-desk-head" :class="{'is-featured':featured}">
  <div class="design-desk-heading">
   <div class="design-desk-caption"><h1>{{title}}</h1><p v-if="config.banner?.subtitle">{{config.banner.subtitle}}</p></div>
   <div v-if="featured" class="design-chip" aria-hidden="true"><i/><i/><i/></div>
   <slot/>
  </div>
 </header>
</template>
