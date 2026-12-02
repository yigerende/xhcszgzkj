<script setup lang="ts">
import Icon from './Icon.vue'
defineProps<{name:string;person?:string;greeting:string;date:string;banner:any;mobile?:boolean;busy?:boolean}>()
defineEmits<{refresh:[]}>()
</script>
<template>
 <header class="suite-heading" :class="{'suite-heading-mobile':mobile}">
  <div class="suite-heading-copy"><h1>{{name}}</h1><p v-if="banner.showGreeting!==false">{{greeting}}，{{person||'当前员工'}}</p><p v-else-if="banner.visible!==false&&banner.subtitle">{{banner.subtitle}}</p></div>
  <div class="suite-heading-actions"><time>{{date}}</time><slot/><button type="button" aria-label="刷新门户" :disabled="busy" @click="$emit('refresh')"><Icon name="refresh"/></button></div>
 </header>
 <section v-if="banner.visible!==false&&banner.title&&banner.title!==name" class="suite-intro"><span class="suite-intro-mark" aria-hidden="true"><Icon name="sparkles"/></span><div><span v-if="banner.eyebrow">{{banner.eyebrow}}</span><strong>{{banner.title}}</strong><p v-if="banner.subtitle">{{banner.subtitle}}</p><small v-if="banner.note">{{banner.note}}</small></div></section>
</template>
