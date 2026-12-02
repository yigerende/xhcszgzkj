/** Exact rational arithmetic for UI previews. Server recalculation is authoritative. */
export type Decimal=[bigint,bigint]
const abs=(n:bigint)=>n<0n?-n:n
function gcd(a:bigint,b:bigint):bigint{a=abs(a);b=abs(b);while(b){[a,b]=[b,a%b]}return a||1n}
function reduced(n:bigint,d:bigint):Decimal{if(!d)throw Error('公式除数不能为零');if(d<0n){n=-n;d=-d}if(abs(n)>d*10n**24n)throw Error('计算超出范围');const g=gcd(n,d);return [n/g,d/g]}
export function decimal(value:unknown):Decimal{let text=String(value??0);if(/e/i.test(text)&&Number.isFinite(Number(text)))text=Number(text).toFixed(12).replace(/0+$/,'').replace(/\.$/,'');if(!/^-?\d+(\.\d+)?$/.test(text))throw Error('计算来源必须是数字');return reduced(BigInt(text.replace('.','')),10n**BigInt((text.split('.')[1]||'').length))}
export const add=(a:Decimal,b:Decimal)=>reduced(a[0]*b[1]+b[0]*a[1],a[1]*b[1])
export const subtract=(a:Decimal,b:Decimal)=>reduced(a[0]*b[1]-b[0]*a[1],a[1]*b[1])
export const multiply=(a:Decimal,b:Decimal)=>reduced(a[0]*b[0],a[1]*b[1])
export const compare=(a:Decimal,b:Decimal)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0
export function rounded(a:Decimal,scale:number):Decimal{const factor=10n**BigInt(scale),n=a[0]*factor,sign=n<0n?-1n:1n;return [((abs(n)*2n+a[1])/(a[1]*2n))*sign,factor]}
export function asNumber(a:Decimal){return Number(a[0])/Number(a[1])}
type Node=(fields:(key:string)=>Decimal)=>Decimal
export function compile(expression:string):{dependencies:Set<string>;run:Node}{
 if(!expression?.trim()||expression.length>1000)throw Error('请填写有效公式')
 let at=0,nodes=0,depth=0;const dependencies=new Set<string>()
 function spaces(){while(at<expression.length&&/\s/.test(expression[at]!))at++}
 function take(c:string){spaces();if(expression[at]===c){at++;return true}return false}
 function node(n:Node){if(++nodes>128)throw Error('公式计算项过多');return n}
 function sum():Node{let n=term();for(;;){if(take('+')){const a=n,b=term();n=node(f=>add(a(f),b(f)))}else if(take('-')){const a=n,b=term();n=node(f=>subtract(a(f),b(f)))}else return n}}
 function term():Node{let n=atom();for(;;){if(take('*')){const a=n,b=atom();n=node(f=>multiply(a(f),b(f)))}else if(take('/')){const a=n,b=atom();n=node(f=>{const x=a(f),y=b(f);return rounded(reduced(x[0]*y[1],x[1]*y[0]),18)})}else return n}}
 function atom():Node{if(++depth>16)throw Error('公式嵌套过深');try{
  if(take('-')){const n=atom();return node(f=>{const x=n(f);return [-x[0],x[1]]})}if(take('+'))return atom()
  if(take('(')){const n=sum();if(!take(')'))throw Error('括号不匹配');return n}
  spaces();const start=at
  if(/[0-9.]/.test(expression[at]||' ')){while(/[0-9.]/.test(expression[at]||' '))at++;const raw=expression.slice(start,at);if(!/^\d{1,12}(\.\d{1,6})?$/.test(raw))throw Error('常量格式无效');const n=decimal(raw);return node(()=>n)}
  while(/[a-zA-Z0-9_]/.test(expression[at]||' '))at++;const name=expression.slice(start,at)
  if(take('(')){
   if(!['MIN','MAX','ABS','ROUND'].includes(name))throw Error('不支持的函数')
   const args=[sum()];while(take(',')){if(args.length>=8)throw Error('函数参数过多');args.push(sum())}if(!take(')'))throw Error('括号不匹配')
   if(name==='ABS'&&args.length!==1||name==='ROUND'&&args.length!==2||['MIN','MAX'].includes(name)&&args.length<2)throw Error('函数参数错误')
   return node(f=>{const v=args.map(n=>n(f));if(name==='ABS')return [abs(v[0]![0]),v[0]![1]];if(name==='ROUND'){const s=asNumber(v[1]!);if(!Number.isInteger(s)||s<0||s>6)throw Error('小数位须为 0–6');return rounded(v[0]!,s)}return v.reduce((a,b)=>name==='MIN'?(compare(a,b)<0?a:b):(compare(a,b)>0?a:b))})
  }
  if(!/^[a-z][a-z0-9_]{0,39}$/.test(name)||['constructor','prototype','__proto__'].includes(name))throw Error('字段标识无效');dependencies.add(name);return node(f=>f(name))
 }finally{depth--}}
 const run=sum();spaces();if(at!==expression.length)throw Error('公式含不支持的字符');return {dependencies,run}
}
