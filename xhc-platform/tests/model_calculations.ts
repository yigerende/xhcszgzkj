import assert from 'node:assert/strict'
import {calculate} from '../packages/shared/model-calculations.ts'
import type {ModelField} from '../packages/shared/model-api.ts'

const field=(key:string,type:ModelField['type']='number'):ModelField=>({key,label:key,type,required:false,width:1,options:[]})
const item=field('quantity'),price=field('price','money'),amount={...field('amount','money'),calculation:{op:'MULTIPLY' as const,left:'quantity',right:'price',scale:2}}
const items={...field('items','subtable'),config:{fields:[item,price,amount]}}
const total={...field('total','money'),calculation:{op:'SUM' as const,table:'items',field:'amount',scale:2}}
assert.equal(calculate({fields:[items,total]},{items:[{quantity:3,price:12.35},{quantity:2,price:1.01}]}).total,39.07)
const values={...field('rows','subtable'),config:{fields:[field('value')]}}
const rounded={...field('total','money'),calculation:{op:'SUM' as const,table:'rows',field:'value',scale:2}}
assert.equal(calculate({fields:[values,rounded]},{rows:[{value:.004},{value:.004}]}).total,.01,'Sum before rounding, matching server BigDecimal')
assert.equal(calculate({fields:[values,rounded]},{rows:[{value:-.004},{value:-.004}]}).total,-.01,'Negative HALF_UP')
assert.equal(calculate({fields:[item,price,amount]},{quantity:.1,price:.2}).amount,.02)
assert.equal(calculate({fields:[item,price,amount]},{quantity:1e-6,price:10000}).amount,.01)
assert.equal(calculate({fields:[{...rounded,readOnly:true}]},{total:39.07}).total,39.07,'Protected result does not recalculate from hidden source')
console.log('6 decimal preview checks passed')
