<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import type {DropdownInstance} from 'element-plus'
import type {Menu} from './auth'
import {reportDocumentActivity} from './activity'
import Icon from './Icon.vue'

const props=defineProps<{entries:Pick<Menu,'id'|'path'|'name'|'icon'>[]}>()
const route=useRoute(),router=useRouter(),dropdown=ref<DropdownInstance>(),opened=ref(false)
const active=computed(()=>props.entries.some(entry=>entry.path===route.path))
function visibilityChanged(visible:boolean){
  opened.value=visible
  if(visible)reportDocumentActivity('preview')
}
function choose(path:string){
  if(props.entries.some(entry=>entry.path===path))void router.push(path)
}
watch(()=>route.fullPath,()=>dropdown.value?.handleClose())
</script>

<template>
  <el-dropdown v-if="entries.length" ref="dropdown" trigger="hover" placement="bottom-end"
    :show-timeout="80" :hide-timeout="160" :show-arrow="false"
    @visible-change="visibilityChanged" @command="choose">
    <button type="button" class="icon-button header-shortcuts-trigger"
      :class="{active,opened}" aria-label="快捷入口" aria-haspopup="menu" :aria-expanded="opened"
      @click="dropdown?.handleOpen()">
      <Icon name="grid"/><Icon name="chevronDown" class="shortcut-chevron"/>
    </button>
    <template #dropdown>
      <el-dropdown-menu class="header-shortcut-menu" aria-label="快捷入口">
        <el-dropdown-item v-for="entry in entries" :key="entry.id" :command="entry.path!"
          :class="{'is-current':entry.path===route.path}" :aria-current="entry.path===route.path?'page':undefined">
          <span class="shortcut-symbol"><Icon :name="entry.icon||'grid'"/></span>
          <span class="shortcut-name">{{entry.name}}</span><Icon name="chevronRight" class="shortcut-arrow"/>
        </el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<style scoped>
.header-shortcuts-trigger{
  display:inline-flex;align-items:center;justify-content:center;gap:3px;
  width:44px;min-height:36px;padding:0 4px;border-radius:9px;color:#6d7f9e;
}
.header-shortcuts-trigger:hover,.header-shortcuts-trigger.active,.header-shortcuts-trigger.opened{
  background:#edf3ff;color:#3564dc;
}
.header-shortcuts-trigger:focus-visible{outline:2px solid #6c8be3;outline-offset:2px}
.header-shortcuts-trigger .shortcut-chevron{width:11px;height:11px}
.header-shortcuts-trigger.opened .shortcut-chevron{transform:rotate(180deg)}
.header-shortcut-menu{width:min(232px,calc(100vw - 32px));max-height:min(420px,70vh);overflow-y:auto;padding:7px}
.header-shortcut-menu :deep(.el-dropdown-menu__item){
  display:flex;align-items:center;gap:12px;min-height:48px;padding:8px 11px;
  border-radius:8px;font-size:13px;line-height:1.5;color:#4b5e79;
}
.header-shortcut-menu :deep(.el-dropdown-menu__item + .el-dropdown-menu__item){margin-top:3px}
.header-shortcut-menu :deep(.el-dropdown-menu__item.is-current),
.header-shortcut-menu :deep(.el-dropdown-menu__item:focus){color:#2e61c5;background:#edf4ff}
.shortcut-symbol{display:flex;align-items:center;justify-content:center;flex:none;width:32px;height:32px;border-radius:8px;background:#f0f4fc;color:#6482ba}
.shortcut-symbol .icon{width:17px;height:17px;margin:0}
.shortcut-name{flex:1;min-width:0;overflow-wrap:anywhere}
.shortcut-arrow.icon{width:13px;height:13px;margin:0;color:#9aa9bc;flex:none}
@media(prefers-reduced-motion:no-preference){
  .shortcut-chevron{transition:transform 160ms ease}
  .header-shortcut-menu :deep(.el-dropdown-menu__item){transition:background-color 130ms,color 130ms}
}
</style>
