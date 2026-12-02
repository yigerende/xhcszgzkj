<script setup lang="ts">
import {ref,watch,onMounted,onBeforeUnmount,nextTick} from 'vue'
import './collaboration.css'
const props=defineProps<{open:boolean;title:string;busy?:boolean;width?:string;beforeClose?:()=>Promise<boolean>}>(),emit=defineEmits<{'update:open':[boolean]}>(),dialog=ref<HTMLDialogElement>()
async function close(){if(!props.busy&&(!props.beforeClose||await props.beforeClose()))emit('update:open',false)}
async function sync(){await nextTick();if(props.open&&!dialog.value?.open)dialog.value?.showModal();if(!props.open&&dialog.value?.open)dialog.value.close()}
watch(()=>props.open,sync);onMounted(sync);onBeforeUnmount(()=>dialog.value?.close())
</script>
<template><Teleport to="body"><dialog ref="dialog" :aria-label="title" class="cw cw-modal" :style="width?{width}:{}" @cancel.prevent="close()"><header><h2>{{title}}</h2><button class="cw-link" aria-label="关闭弹窗" :disabled="busy" @click="close">✕</button></header><div class="cw-modal-body"><slot/></div><footer v-if="$slots.footer"><slot name="footer"/></footer></dialog></Teleport></template>
