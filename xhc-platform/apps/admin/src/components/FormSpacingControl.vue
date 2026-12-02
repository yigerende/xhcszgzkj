<script setup lang="ts">
import {computed} from 'vue'
import {DEFAULT_FORM_SIDE_PADDING,DEFAULT_MOBILE_FORM_SIDE_PADDING,MAX_FORM_SIDE_PADDING} from '../../../../packages/shared/form-presentation'
import {reportLayoutActivity} from '../../../../packages/shared/activity'
const model=defineModel<number|undefined>()
const props=defineProps<{disabled?:boolean;mobile?:boolean}>()
const defaultValue=computed(()=>props.mobile?DEFAULT_MOBILE_FORM_SIDE_PADDING:DEFAULT_FORM_SIDE_PADDING)
const value=computed(()=>model.value??defaultValue.value)
function set(next:number|undefined){if(next!==undefined&&Number.isInteger(next)&&next>=0&&next<=MAX_FORM_SIDE_PADDING)model.value=next}
function changed(){reportLayoutActivity('change')}
</script>
<template><div class="form-spacing-control"><label>{{mobile?'手机':'电脑'}}左右留白 <span>每侧</span></label><el-input-number :model-value="value" :min="0" :max="MAX_FORM_SIDE_PADDING" :precision="0" :step="1" step-strictly controls-position="right" size="small" :disabled="disabled" :aria-label="(mobile?'手机':'电脑')+'左右留白像素'" @update:model-value="set" @change="changed"/><span class="spacing-unit">px</span><input type="range" :value="value" min="0" :max="MAX_FORM_SIDE_PADDING" step="1" :disabled="disabled" :aria-label="'拖动调整'+(mobile?'手机':'电脑')+'左右留白'" @input="set(Number(($event.target as HTMLInputElement).value))" @change="changed"/><span class="spacing-preview">左 {{value}} px <i>=</i> 右 {{value}} px</span><button type="button" :disabled="disabled" @click="set(defaultValue);changed()">恢复默认</button><small>两边同步调整；窄屏等量收窄</small></div></template>
<style scoped>
.form-spacing-control{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:12px 18px;border-bottom:1px solid #e0e8f3;background:#fbfcff;color:#526d92;font-size:12px}.form-spacing-control label{font-weight:600;white-space:nowrap}.form-spacing-control label>span{font-weight:400;font-size:10px;color:#8a9cb4;margin-left:4px}.form-spacing-control :deep(.el-input-number){width:92px!important;flex-shrink:0}.spacing-unit{font-size:11px;color:#93a4bb}.form-spacing-control input[type=range]{width:110px;min-width:65px;height:16px;accent-color:#6a8bc7;cursor:ew-resize;padding:0;border:0}.spacing-preview{font-size:11px;color:#6786b6;white-space:nowrap}.spacing-preview i{font-style:normal;margin:0 7px;color:#9cacbf}.form-spacing-control button{background:white;border:1px solid #dce5f0;border-radius:5px;padding:5px 9px;font:inherit;font-size:11px;color:#7891b6;cursor:pointer}.form-spacing-control small{font-size:10px;color:#9aa9bc}.form-spacing-control :disabled{cursor:default;opacity:.6}
</style>
