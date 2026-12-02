export const scanFormats = { QR_CODE:'二维码', CODE_128:'Code 128', CODE_39:'Code 39', EAN_13:'EAN-13', EAN_8:'EAN-8', DATA_MATRIX:'Data Matrix', ITF:'ITF', UPC_A:'UPC-A', UPC_E:'UPC-E' } as const
export interface ScanConfiguration { formats:(keyof typeof scanFormats)[]; mode:'TEXT'|'JSON'|'URL_PARAM'; key?:string; prefix?:string }
export function parseScan(raw:string, config:ScanConfiguration):string {
 if (!raw || raw.length>4096) throw new Error('识别内容为空或超过 4096 字，请检查标签。')
 let value:unknown=raw.trim()
 if(config.mode==='JSON') {
  let data:unknown;try{data=JSON.parse(raw)}catch{throw new Error('该字段要求 JSON 标签，请检查标签格式。')}
  const key=config.key||''
  if(!data||typeof data!=='object'||Array.isArray(data)||!Object.hasOwn(data,key)||['__proto__','constructor','prototype'].includes(key))throw new Error('标签中没有配置的 JSON 字段：'+key)
  value=(data as Record<string,unknown>)[key]
 } else if(config.mode==='URL_PARAM') {
  let url:URL;try{url=new URL(raw)}catch{throw new Error('该字段要求带参数的网址标签。')}
  if(!['https:','http:'].includes(url.protocol))throw new Error('仅支持 HTTP / HTTPS 标签中的参数。')
  const values=url.searchParams.getAll(config.key||'')
  if(values.length!==1)throw new Error('标签参数缺失或重复：'+config.key)
  value=values[0]
 }
 if(typeof value!=='string'&&typeof value!=='number')throw new Error('标签值必须是文本或数字。')
 let text=String(value).trim()
 if(config.prefix){if(!text.startsWith(config.prefix))throw new Error('标签前缀不匹配，应以 '+config.prefix+' 开头。');text=text.slice(config.prefix.length).trim()}
 if(!text||text.length>200||/[\u0000-\u001f\u007f]/.test(text))throw new Error('填入值须为 1–200 字的单行内容。')
 return text
}
