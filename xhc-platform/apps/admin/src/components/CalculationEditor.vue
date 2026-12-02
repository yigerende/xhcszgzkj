<script setup lang="ts">
import {computed} from 'vue'
import type {ModelField} from '../../../../packages/shared/model-api'
import {compile} from '../../../../packages/shared/decimal-expression'
const props=defineProps<{field:ModelField;fields:ModelField[];child?:boolean}>()
const numeric=computed(()=>props.fields.filter(f=>f.key!==props.field.key&&['number','money'].includes(f.type)))
const rawNumeric=computed(()=>numeric.value.filter(f=>!f.calculation))
const tables=computed(()=>props.fields.filter(f=>f.type==='subtable'))
const error=computed(()=>{if(props.field.calculation?.op!=='EXPRESSION')return '';try{const p=compile(props.field.calculation.expression||'');if([...p.dependencies].some(k=>!numeric.value.some(f=>f.key===k)))return '公式引用了不存在、非数字或当前字段。';return ''}catch(e){return (e as Error).message}})
function change(op:string){if(!op){delete props.field.calculation;return}props.field.calculation=op==='EXPRESSION'?{op,expression:'',scale:2}:op==='BRACKETS'?{op,input:'',bands:[{max:null,rate:1,deduction:0}],scale:2}:op==='SUM'?{op,table:'',field:'',scale:2}:{op:'MULTIPLY',left:'',right:'',scale:2}}
function band(){const rows=props.field.calculation?.bands;if(rows&&rows.length<20)rows.splice(rows.length-1,0,{max:0,rate:0,deduction:0})}
</script>
<template>
 <el-form-item label="计算方式"><el-select :model-value="field.calculation?.op||''" @change="change"><el-option value="" label="手工填写"/><el-option value="MULTIPLY" label="两字段相乘"/><el-option v-if="!child" value="SUM" label="明细列合计"/><el-option value="EXPRESSION" label="算术公式"/><el-option value="BRACKETS" label="分段计算"/></el-select></el-form-item>
 <template v-if="field.calculation">
  <template v-if="field.calculation.op==='EXPRESSION'">
   <el-form-item label="公式"><el-input v-model="field.calculation.expression" type="textarea" :rows="4" maxlength="1000" placeholder="MAX(0, base + allowance - deduction)"/></el-form-item>
   <el-select placeholder="插入数字字段" :model-value="''" @change="field.calculation!.expression=(field.calculation!.expression||'')+$event"><el-option v-for="f in numeric" :key="f.key" :value="f.key" :label="f.label+' · '+f.key"/></el-select>
   <p class="hint">支持加减乘除、括号、MIN / MAX / ABS / ROUND。可引用其他计算字段，发布时检查循环。</p><p v-if="error" class="error">{{error}}</p>
  </template>
  <template v-else-if="field.calculation.op==='BRACKETS'">
   <el-form-item label="计算基数"><el-select v-model="field.calculation.input"><el-option v-for="f in numeric" :key="f.key" :value="f.key" :label="f.label"/></el-select></el-form-item>
   <p class="hint">命中第一档「基数 ≤ 上限」后，结果 = 基数 × 系数 − 扣减。最后一档无上限。</p>
   <section v-for="(b,i) in field.calculation.bands" :key="i" class="band"><header><b>第 {{i+1}} 档</b><el-button v-if="i<field.calculation.bands!.length-1" link type="danger" @click="field.calculation!.bands!.splice(i,1)">删除</el-button></header><el-form-item v-if="i<field.calculation.bands!.length-1" label="上限（含）"><el-input-number v-model="b.max" :precision="2" :controls="false"/></el-form-item><span v-else>上限：不限</span><el-form-item label="系数"><el-input-number v-model="b.rate" :precision="6" :controls="false"/></el-form-item><el-form-item label="扣减"><el-input-number v-model="b.deduction" :precision="2" :controls="false"/></el-form-item></section>
   <el-button size="small" :disabled="(field.calculation.bands?.length||0)>=20" @click="band">＋ 添加一档</el-button>
  </template>
  <template v-else-if="field.calculation.op==='MULTIPLY'"><el-form-item v-for="key in (['left','right'] as const)" :key="key" :label="key==='left'?'乘数':'被乘数'"><el-select v-model="field.calculation[key]"><el-option v-for="f in rawNumeric" :key="f.key" :value="f.key" :label="f.label"/></el-select></el-form-item></template>
  <template v-else><el-form-item label="明细表"><el-select v-model="field.calculation.table" @change="field.calculation!.field='' "><el-option v-for="f in tables" :key="f.key" :value="f.key" :label="f.label"/></el-select></el-form-item><el-form-item label="合计字段"><el-select v-model="field.calculation.field"><el-option v-for="f in tables.find(t=>t.key===field.calculation?.table)?.config?.fields?.filter(f=>['number','money'].includes(f.type))||[]" :key="f.key" :value="f.key" :label="f.label"/></el-select></el-form-item></template>
  <el-form-item label="结果小数位"><el-input-number v-model="field.calculation.scale" :min="0" :max="field.type==='money'?2:6" :precision="0"/></el-form-item><small class="hint">保存时由服务器精确计算；修改公式需发布版本。</small>
 </template>
</template>
<style scoped>.el-select,.el-input-number{width:100%}.hint{font-size:11px;color:#8293ad;line-height:1.8}.error{color:#c45656;font-size:12px}.band{padding:12px;background:#f7f9fc;border:1px solid #e3eaf3;border-radius:6px;margin:10px 0}.band header{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}.band span{font-size:12px;color:#71849d}.band .el-form-item{margin-bottom:10px}</style>
