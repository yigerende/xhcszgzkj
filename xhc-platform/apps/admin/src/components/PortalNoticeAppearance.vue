<script setup lang="ts">
import {ref} from 'vue'
import {api} from '../../../../packages/shared/api'
const props=defineProps<{widget:any}>()
const busy=ref(false),error=ref('')
async function addCover(e:Event){
 const input=e.currentTarget as HTMLInputElement,file=input.files?.[0],widget=props.widget
 if(!file)return
 input.value=''
 if(!['image/png','image/jpeg'].includes(file.type)||file.size>10485760){error.value='请选择 10 MB 以内的 PNG 或 JPEG 图片';return}
 busy.value=true;error.value=''
 try{
  const data=new FormData();data.append('file',file)
  const result=await api('/files',{method:'POST',body:data})
  widget.slides??=[];widget.slides.push({imageId:result.id})
 }catch(e){error.value=(e as Error).message}finally{busy.value=false}
}
</script>
<template>
 <label class="cw-field"><span>资讯排版</span><select v-model="widget.appearance.noticeLayout"><option :value="undefined">普通列表</option><option value="cards">图文卡片</option><option value="bulletin">公告与日期</option><option value="brief">简明标题</option></select></label>
 <template v-if="widget.appearance.noticeLayout==='cards'">
  <label class="cw-field">备用封面（文章有配图时优先显示正文图片）<input type="file" accept="image/jpeg,image/png" :disabled="busy||(widget.slides?.length||0)>=8" @change="addCover"></label>
  <div v-for="(cover,i) in widget.slides" :key="i" class="cover-option"><img :src="'/api/admin/portals/files/'+cover.imageId" alt="备用封面"><button @click="widget.slides.splice(i,1)">移除</button></div>
  <p v-if="error" role="alert">{{error}}</p>
 </template>
</template>
<style scoped>.cover-option{display:flex;align-items:center;gap:12px;margin:8px 0}.cover-option img{width:76px;height:42px;object-fit:cover;border-radius:5px}</style>
