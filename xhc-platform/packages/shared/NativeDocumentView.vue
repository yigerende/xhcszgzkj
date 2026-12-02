<script setup lang="ts">
import {onBeforeUnmount,watch,computed,ref} from 'vue'
import {useEditor,EditorContent} from '@tiptap/vue-3'
import {documentExtensions} from './document-schema.mjs'
import './document-editor.css'
const props=defineProps<{content:any}>()
const root=ref<HTMLElement>(),expanded=ref(false)
const headings=computed(()=>{const list:{text:string;level:number;index:number}[]=[];function plain(node:any):string{return node?.text||((node?.content||[]).map(plain).join(''))}function visit(node:any){if(node?.type==='heading')list.push({text:plain(node).trim(),level:node.attrs?.level||1,index:list.length});for(const child of node?.content||[])visit(child)}visit(props.content);return list.filter(x=>x.text)})
function jump(i:number){root.value?.querySelectorAll<HTMLElement>('.tiptap h1,.tiptap h2,.tiptap h3,.tiptap h4,.tiptap h5,.tiptap h6')[i]?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'});expanded.value=false}
const editor=useEditor({extensions:documentExtensions(),content:props.content,editable:false})
watch(()=>props.content,c=>editor.value?.commands.setContent(c))
onBeforeUnmount(()=>editor.value?.destroy())
</script>
<template><div ref="root" class="native-reader"><nav v-if="headings.length" aria-label="文档大纲"><button :aria-expanded="expanded" @click="expanded=!expanded">文档大纲 · {{headings.length}} 个章节 <span>{{expanded?'收起':'展开'}}</span></button><div v-if="expanded" class="reader-outline"><button v-for="(h,i) in headings" :key="i" :style="{paddingLeft:(h.level-1)*12+12+'px'}" @click="jump(h.index)">{{h.text}}</button></div></nav><EditorContent :editor="editor" class="native-document-content native-document-readonly"/></div></template>
<style scoped>.native-reader{min-width:0}.native-reader nav{padding:8px 12px;background:var(--xhc-surface,#fff);border-bottom:1px solid #e4eaf3}.native-reader nav button{border:0;background:transparent;color:inherit;min-height:44px;text-align:left;cursor:pointer;padding:8px 12px;overflow-wrap:anywhere;width:100%}.native-reader nav>button{display:flex;justify-content:space-between;font-size:13px}.reader-outline{max-height:40dvh;overflow:auto}.reader-outline button{display:block;font-size:13px}.native-reader :deep(.tiptap :is(h1,h2,h3,h4,h5,h6)){scroll-margin-top:100px}</style>
