import '@tiptap/starter-kit'
import '@tiptap/extension-table'
import '@tiptap/extension-task-list'
import '@tiptap/extension-task-item'
import '@tiptap/extension-image'
import '@tiptap/extension-text-align'
import type {Extensions} from '@tiptap/core'
import type {Schema} from '@tiptap/pm/model'
export function documentExtensions():Extensions
export function documentSchema():Schema
export function validateDocument(doc:unknown,id:string):void
