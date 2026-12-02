import { getSchema } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import { TableKit } from '@tiptap/extension-table'
import TaskList from '@tiptap/extension-task-list'
import TaskItem from '@tiptap/extension-task-item'
import Image from '@tiptap/extension-image'
import TextAlign from '@tiptap/extension-text-align'

export function documentExtensions() {
  return [StarterKit.configure({undoRedo:false,link:{openOnClick:false,protocols:['http','https','mailto']}}),
    TableKit.configure({table:{resizable:true}}),TaskList,TaskItem.configure({nested:true}),
    Image.configure({allowBase64:false}),TextAlign.configure({types:['heading','paragraph']})]
}
export function documentSchema(){return getSchema(documentExtensions())}

// Same closed document vocabulary on the client and the stateless server transformer.
export function validateDocument(doc,id){
  let count=0,characters=0
  function visit(n,depth){
    if(++count>12000||depth>30)throw Error('文档结构过大，请拆分为多个文档')
    characters+=(n.text||'').length
    if(characters>400000)throw Error('文档正文超过 40 万字符')
    if(n.type==='image'&&!new RegExp('^/api/documents/'+id+'/assets/[a-f0-9-]{36}$').test(n.attrs?.src||''))throw Error('图片必须上传到当前文档')
    for(const mark of n.marks||[]){
      if(mark.type==='link'&&!/^(https?:\/\/|mailto:)[^\s\x00-\x1f]+$/i.test(mark.attrs?.href||''))throw Error('链接地址无效')
    }
    if(n.attrs?.textAlign&&!['left','right','center','justify'].includes(n.attrs.textAlign))throw Error('对齐方式无效')
    if(n.type==='table'&&(n.content?.length||0)>200)throw Error('表格最多 200 行')
    if(n.type==='tableRow'&&(n.content?.length||0)>40)throw Error('表格最多 40 列')
    if(['tableCell','tableHeader'].includes(n.type))for(const k of ['colspan','rowspan'])if(!Number.isInteger(n.attrs?.[k])||n.attrs[k]<1||n.attrs[k]>200)throw Error('表格合并范围无效')
    for(const child of n.content||[])visit(child,depth+1)
  }
  visit(doc,0)
}
