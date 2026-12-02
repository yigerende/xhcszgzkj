<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
import I from './AssistantIcon.vue'
defineProps<{title:string;subtitle?:string;small?:boolean}>()
const emit=defineEmits<{close:[]}>(),el=ref<HTMLDialogElement>()
let opener:HTMLElement|null=null
onMounted(()=>{opener=document.activeElement as HTMLElement;el.value?.showModal()})
onBeforeUnmount(()=>{el.value?.close();if(opener?.isConnected)opener.focus()})
</script>
<template><dialog ref="el" :class="{'environment-dialog':small}" aria-labelledby="assistant-dialog-title" @cancel.prevent="emit('close')" @click="e=>{if(e.target===el)emit('close')}"><header class="dialog-head"><div><h2 id="assistant-dialog-title">{{title}}</h2><small>{{subtitle}}</small></div><button class="icon-btn" aria-label="关闭窗口" @click="emit('close')"><I name="close"/></button></header><div class="dialog-body"><slot/></div></dialog></template>
