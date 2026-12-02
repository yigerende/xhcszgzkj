import type {ModelSchema,RecordData} from './model-api'
import {decimal,add,multiply,subtract,compare,rounded,asNumber,compile,type Decimal} from './decimal-expression'
/** Preview only; persisted values are always recomputed by the backend. */
export function calculate(schema:Pick<ModelSchema,'fields'>,input:RecordData):RecordData{
 const result={...input},done=new Set<string>(),path=new Set<string>(),fields=new Map(schema.fields.map(f=>[f.key,f]))
 for(const f of schema.fields)if(!f.readOnly&&f.type==='subtable'&&Array.isArray(result[f.key]))result[f.key]=(result[f.key] as RecordData[]).map(row=>calculate({fields:f.config?.fields||[]},row))
 function field(key:string):void{
  if(done.has(key))return;if(path.has(key))throw Error('计算字段循环引用');path.add(key)
  const f=fields.get(key),c=f?.calculation
  if(c&&!f?.readOnly){let value:Decimal=decimal(0)
   try{
    if(c.op==='EXPRESSION'){const p=compile(c.expression||'');for(const dep of p.dependencies)field(dep);value=p.run(k=>decimal(result[k]))}
    else if(c.op==='BRACKETS'){field(c.input!);const source=decimal(result[c.input!]);const b=c.bands?.find(b=>b.max===null||compare(source,decimal(b.max))<=0);if(!b)throw Error('分段未覆盖');value=subtract(multiply(source,decimal(b.rate)),decimal(b.deduction))}
    else if(c.op==='MULTIPLY'){field(c.left!);field(c.right!);value=multiply(decimal(result[c.left!]),decimal(result[c.right!]))}
    else for(const row of (result[c.table!] as RecordData[]||[]))value=add(value,decimal(row[c.field!]))
    result[key]=asNumber(rounded(value,c.scale))
   }catch{result[key]=null}
  }
  path.delete(key);done.add(key)
 }
 for(const key of fields.keys())field(key)
 return result
}
