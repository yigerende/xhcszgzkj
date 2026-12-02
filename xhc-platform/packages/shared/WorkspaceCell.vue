<script setup lang="ts">
import {computed} from 'vue'
import {statusTone} from './portal-signals'
import {systemThemeSuite} from './system-theme'
import {displayValue,type ModelField,type WorkspaceAppearance} from './model-api'
const props=defineProps<{field:ModelField;value:unknown;appearance?:WorkspaceAppearance}>()
const label=computed(()=>displayValue(props.value)),tone=computed(()=>props.appearance?.columnStyles?.find(c=>c.field===props.field.key)?.tones?.[String(props.value)]||(systemThemeSuite.value==='operations'?({danger:'red',warning:'amber',active:'blue',success:'teal',trial:'violet',neutral:'gray'} as const)[statusTone(props.value)]:'blue'))
const numeric=computed(()=>props.value!==null&&props.value!==undefined&&props.value!==''&&Number.isFinite(Number(props.value)))
</script>
<template>
 <span v-if="value==null||value===''" class="wc-empty">—</span>
 <span v-else-if="field.type==='select'" class="wc-tag" :data-tone="tone">{{label}}</span>
 <span v-else-if="field.type==='person'" class="wc-person"><i aria-hidden="true">{{label.slice(0,1)}}</i>{{label}}</span>
 <span v-else-if="['money','number'].includes(field.type)&&numeric" class="wc-number">{{Number(value).toLocaleString('zh-CN',{minimumFractionDigits:field.type==='money'?2:0,maximumFractionDigits:field.type==='money'?2:6})}}</span>
 <span v-else-if="field.type==='reference'||field.type==='browser'" class="wc-reference">{{label}}</span>
 <span v-else-if="field.type==='attachment'" class="wc-files">{{Array.isArray(value)?value.length+' 个附件':label}}</span>
 <span v-else class="wc-text" :title="label">{{label}}</span>
</template>
<style scoped>
.wc-empty{color:#a2afc2}.wc-tag{display:inline-flex;align-items:center;padding:4px 9px;line-height:1.5;background:#edf2ff;color:#426be2;border-radius:4px;font-size:12px;max-width:100%;overflow:hidden;text-overflow:ellipsis}.wc-tag[data-tone=teal]{background:#e8f6f2;color:#238572}.wc-tag[data-tone=violet]{background:#f2edfd;color:#825dc1}.wc-tag[data-tone=amber]{background:#fff4e4;color:#bd7a21}.wc-tag[data-tone=red]{background:#fff0f0;color:#c55862}.wc-tag[data-tone=gray]{background:#f0f3f8;color:#7c899f}.wc-person{display:inline-flex;align-items:center;gap:8px;white-space:nowrap}.wc-person i{display:grid;place-items:center;background:#edf1f8;color:#6f83a4;width:27px;height:27px;border-radius:50%;font-size:11px;font-style:normal;flex-shrink:0}.wc-number{font-variant-numeric:tabular-nums;color:#3f5473}.wc-reference{color:#4f709f}.wc-files{color:#6385b4}.wc-text{display:inline-block;max-width:340px;overflow:hidden;text-overflow:ellipsis;vertical-align:middle;white-space:nowrap}
</style>
