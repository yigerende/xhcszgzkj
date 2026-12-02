<script setup lang="ts">
import {computed} from 'vue'
import {defaultOpinion,type FlowNode,type FlowDefinition} from '../../../../packages/shared/flow-api'
const node=defineModel<FlowNode>({required:true}),sync=defineModel<boolean>('sync',{default:false}),props=defineProps<{definition:FlowDefinition}>()
const config=computed(()=>node.value.opinion||(node.value.opinion=defaultOpinion()))
const nodes=computed(()=>[props.definition.application,...props.definition.nodes,props.definition.archive].filter((n):n is FlowNode=>!!n))
const automatic=computed(()=>node.value.id==='narchive'||node.value.kind==='COPY')
</script>
<template><div class="opinion-editor">
 <section><h3>签字意见输入</h3><p v-if="automatic">当前为自动节点，不要求人工签字；可设置意见查看范围。</p><template v-else><label>意见必填<select v-model="config.required" aria-label="意见必填"><option value="OPTIONAL">一般操作可选填写</option><option value="NEGATIVE">退回、拒绝必填</option><option value="ALL">提交 / 同意 / 退回 / 拒绝全部必填</option></select></label><small>退回与拒绝必须说明原因，服务端统一校验。</small><label>输入提示<input v-model="config.placeholder" maxlength="200" aria-label="签字意见输入提示"></label><label>常用意见（每行一条，最多 12 条）<textarea :value="config.phrases.join('\n')" rows="4" aria-label="常用签字意见" @input="config.phrases=($event.target as HTMLTextAreaElement).value.split('\n').map(x=>x.trim()).filter(Boolean).slice(0,12)"/></label></template></section>
 <section><h3>签字意见显示</h3><label class="check"><input v-model="config.hideHistory" type="checkbox">不显示历史意见正文</label><p>审批人、节点、处理结果和时间仍保留，隐藏正文由接口控制。</p><label>意见显示范围<el-select v-model="config.visibleNodes" multiple filterable clearable placeholder="全部节点" aria-label="意见显示范围"><el-option v-for="n in nodes" :key="n.id" :value="n.id" :label="n.name"/></el-select></label><label class="check"><input v-model="config.hidePeer" type="checkbox">当前节点操作人不能互看意见正文</label><p>参与过该节点的操作人只可查看自己的意见正文；其他人员按所在节点的显示范围查看。</p></section>
 <label class="check sync"><input v-model="sync" type="checkbox">应用时同步到全部节点</label><small>仅修改流程草稿，保存并发布后生效。</small>
</div></template>
<style scoped>.opinion-editor{color:#425d80}.opinion-editor section{border:1px solid #dfe7f2;border-radius:8px;padding:20px;margin-bottom:18px}.opinion-editor h3{margin:0 0 18px;font-size:14px}.opinion-editor label{display:grid;gap:9px;font-size:12px;margin:15px 0}.opinion-editor input:not([type=checkbox]):not(.el-select__input),.opinion-editor select,.opinion-editor textarea{width:100%;box-sizing:border-box;border:1px solid #d7e2f1;background:#fff;border-radius:5px;color:#456080;padding:10px;font:inherit}.opinion-editor .check{display:flex;align-items:center;gap:9px}.opinion-editor small,.opinion-editor p{font-size:11px;color:#8195b0;line-height:1.8}.opinion-editor .sync{margin-bottom:6px}</style>
