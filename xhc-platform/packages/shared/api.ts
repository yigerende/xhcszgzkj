import {shallowRef} from 'vue'
export const requestProblem=shallowRef<{kind:'session'|'offline'|'timeout';message:string}|null>(null)
export class ApiError extends Error {
  constructor(public status: number, message: string, public body?: any) { super(message) }
}
let csrf: { token: string; headerName: string } | null = null
let surface: 'portal' | 'admin' = 'portal'
let mobileClient=false
export function configureSurface(value: 'portal' | 'admin', mobile=false) { surface = value;mobileClient=mobile }
/** Bounded requests retain caller cancellation. Mutations are never retried automatically. */
async function request(url:string,options:RequestInit={},timeout=60000){
 const controller=new AbortController(),abort=()=>controller.abort(options.signal?.reason)
 let timedOut=false
 const timer=setTimeout(()=>{timedOut=true;controller.abort()},timeout)
 options.signal?.addEventListener('abort',abort,{once:true});if(options.signal?.aborted)abort()
 try{return await fetch(url,{...options,signal:controller.signal})}
 catch(e){
  if(options.signal?.aborted)throw e
  const write=!['GET','HEAD','OPTIONS'].includes((options.method||'GET').toUpperCase())
  const suffix=write?'当前输入已保留。操作结果尚未确认，请先核对状态，勿重复提交。':'请检查网络后重新加载。'
  const message=timedOut?'请求等待超时。'+suffix:navigator.onLine?'服务连接中断。'+suffix:'网络已断开。'+suffix
  requestProblem.value={kind:timedOut?'timeout':'offline',message}
  throw new ApiError(timedOut?408:0,message,{uncertain:write})
 }finally{clearTimeout(timer);options.signal?.removeEventListener('abort',abort)}
}
function httpError(status:number,body:any){
 const fallback=status===401?'登录已过期，请重新验证身份；当前输入会保留。':status===403?'当前权限不允许此操作，请联系管理员。':status===409?'数据已被更新。当前输入已保留，请核对最新版本后再保存。':status===422||status===400?'请检查填写内容后重试。':`请求失败（${status}）`
 if(status===401)requestProblem.value={kind:'session',message:fallback}
 return new ApiError(status,body.message||fallback,body)
}
export async function refreshCsrf() {
  const response = await request('/api/auth/csrf', { credentials: 'same-origin' })
  if (!response.ok) throw new ApiError(response.status, '服务暂时不可用')
  csrf = await response.json()
}
export async function api<T = any>(url: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('X-XHC-Surface', surface)
  if(mobileClient)headers.set('X-XHC-Client','mobile')
  if (options.body && !(options.body instanceof URLSearchParams)&&!(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  if (!['GET', 'HEAD', 'OPTIONS'].includes(options.method || 'GET')) {
    if (!csrf) await refreshCsrf()
    headers.set(csrf!.headerName, csrf!.token)
  }
  const response = await request('/api' + url, { ...options, headers, credentials: 'same-origin' })
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw httpError(response.status,body)
  return body as T
}
export const formatDate = (value: string) => value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'

/** Multipart upload with byte progress; success only after the server confirms storage. */
export async function uploadFile<T=any>(url:string,file:File,onProgress:(percent:number)=>void,signal:AbortSignal):Promise<T>{
 if(!csrf)await refreshCsrf()
 if(signal.aborted)throw new DOMException('上传已取消','AbortError')
 return new Promise<T>((resolve,reject)=>{
  const xhr=new XMLHttpRequest(),abort=()=>xhr.abort(),done=()=>signal.removeEventListener('abort',abort)
  xhr.open('POST','/api'+url);xhr.withCredentials=true;xhr.timeout=120000
  xhr.setRequestHeader('X-XHC-Surface',surface);xhr.setRequestHeader(csrf!.headerName,csrf!.token)
  xhr.upload.onprogress=e=>{if(e.lengthComputable)onProgress(Math.min(99,Math.round(e.loaded/e.total*100)))}
  xhr.onload=()=>{done();let body:any={};try{body=JSON.parse(xhr.responseText)}catch{}if(xhr.status>=200&&xhr.status<300){onProgress(100);resolve(body)}else reject(httpError(xhr.status,body))}
  xhr.onerror=()=>{done();reject(new ApiError(0,'上传连接中断，请重新选择或重试文件。'))}
  xhr.ontimeout=()=>{done();reject(new ApiError(408,'上传超时，文件尚未关联到文档，可重试。'))}
  xhr.onabort=()=>{done();reject(new DOMException('上传已取消','AbortError'))}
  signal.addEventListener('abort',abort,{once:true});const form=new FormData();form.append('file',file);xhr.send(form)
 })
}
export const statusText = (status: string) => ({ PENDING: '审批中', APPROVED: '已通过', REJECTED: '已拒绝' }[status] || status)

export async function download(url:string,name:string){const response=await request('/api'+url,{credentials:'same-origin',headers:{'X-XHC-Surface':surface}});if(!response.ok){const body=await response.json().catch(()=>({}));throw httpError(response.status,body)}const blob=await response.blob(),href=URL.createObjectURL(blob),a=document.createElement('a');a.href=href;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),1000)}
