<script setup lang="ts">
import {download} from './api'
import './collaboration.css'
const props=defineProps<{notice:any;admin?:boolean}>(),emit=defineEmits<{error:[string]}>()
const path=(id:string)=>`/${props.admin?'admin/':''}notices/${props.notice.id}/files/${id}`
async function file(f:any){try{await download(path(f.id),f.label)}catch(e){emit('error',(e as Error).message)}}
</script>
<template><div class="cw-article"><template v-for="(block,i) in notice.content" :key="i"><h2 v-if="block.type==='heading'">{{block.text}}</h2><blockquote v-else-if="block.type==='quote'">{{block.text}}</blockquote><ul v-else-if="block.type==='bullet'"><li>{{block.text}}</li></ul><figure v-else-if="block.type==='image'"><img :src="'/api'+path(block.fileId)" :alt="block.text||'公告图片'" loading="lazy"><figcaption v-if="block.text">{{block.text}}</figcaption></figure><p v-else>{{block.text}}</p></template><div v-if="notice.attachments?.length" class="cw-panel"><b>相关附件</b><div v-for="f in notice.attachments" :key="f.id"><button class="cw-link" @click="file(f)">↗ {{f.label}}</button></div></div></div></template>
