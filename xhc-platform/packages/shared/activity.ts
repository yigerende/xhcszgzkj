import { ref, watch } from 'vue'
import type { Router } from 'vue-router'
import type { Pinia } from 'pinia'
import { useAuth } from './auth'
import { api } from './api'

type Activity = { page: string; action: string; control: string }
const pages = new Set(['notices','calendar','delegations','flow-operations','crm','browsers','messages','home','records','requests','assistant','applications','knowledge','workspace','portals','navigation','models','ledgers','integrations','settings','organization','permissions','forms','workflows','agent','audit','system-themes','mobile-preview','mobile-applications','modules','feishu','model-view','ledger','manage'])
const controls = new Set(['page','button','link','field','select','tab','preview','cancel','submit','save','reload','filter','history','detail','pagination','layout'])
const pending: { actor: string; event: Activity }[] = []
export const activityProblem = ref('')
let sending = false, currentActor = ''
let dropped = 0
let layoutReporter: ((action:'change'|'cancel',control:'layout')=>void)|undefined
let documentReporter: ((action:'click'|'preview',control:'link'|'button'|'tab'|'preview')=>void)|undefined
/** Trusted sandboxed guide frames report only enumerated controls, never document contents. */
export function reportDocumentActivity(control:'link'|'button'|'tab'|'preview'){documentReporter?.(control==='preview'?'preview':'click',control)}
/** Pointer gestures share the same bounded, privacy-safe client telemetry queue. */
export function reportLayoutActivity(action:'change'|'cancel') { layoutReporter?.(action,'layout') }
export async function retryActivity() {
  if (sending || !currentActor) return
  sending = true
  try {
    while (pending.length) {
      const next = pending[0]!
      if (next.actor !== currentActor) { pending.shift(); dropped++; continue }
      await api('/activity/events', { method: 'POST', body: JSON.stringify(next.event), keepalive: true })
      if (pending[0] === next) pending.shift()
    }
    activityProblem.value = dropped ? `有 ${dropped} 条界面操作未能同步，请联系管理员核对。` : ''
  } catch {
    if(pending.length)activityProblem.value = `界面操作记录尚有 ${pending.length} 条未同步，请保持页面打开并重试。`
  } finally { sending = false }
}
/** Give the current identity's last UI events time to finish before ending its session. */
export async function flushActivityBeforeLogout(){
  const deadline=Date.now()+2000
  while(sending&&Date.now()<deadline)await new Promise(resolve=>setTimeout(resolve,25))
  if(!sending&&pending.length)await Promise.race([retryActivity(),new Promise(resolve=>setTimeout(resolve,Math.max(1,deadline-Date.now())))])
}
export function installActivity(router: Router, pinia: Pinia) {
  const auth = useAuth(pinia)
  function report(action: string, control: string) {
    if (!auth.user) return
    const page = router.currentRoute.value.path.split('/')[1] || 'home'
    if (!pages.has(page)) return
    if (pending.length >= 100) { pending.shift(); dropped++ }
    pending.push({ actor: auth.user.username, event: { page, action, control } })
    void retryActivity()
  }
  layoutReporter=report
  documentReporter=report
  watch(() => auth.user?.username, actor => {
    currentActor = actor || ''
    // Never attribute one account's queued telemetry to a different account.
    if (!actor) { dropped += pending.length; pending.length = 0 }
    else report('navigate', 'page')
  })
  router.afterEach((to, from, failure) => { if (!failure && to.path !== from.path) report('navigate', 'page') })
  document.addEventListener('click', event => {
    const target = event.target instanceof Element ? event.target.closest('[data-audit],button,a,[role="tab"]') : null
    if (!target || target.closest('[data-audit-ignore]')) return
    const configured = target.getAttribute('data-audit')
    const control = configured && controls.has(configured) ? configured : target.tagName === 'A' ? 'link' : target.getAttribute('role') === 'tab' ? 'tab' : 'button'
    report(control === 'preview' || control === 'cancel' ? control : 'click', control)
  }, true)
  document.addEventListener('change', event => {
    const target = event.target
    if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement)) return
    if (target.type === 'password' || target.closest('[data-audit-ignore]')) return
    report('change', target instanceof HTMLSelectElement ? 'select' : 'field')
  }, true)
  window.addEventListener('online', () => { void retryActivity() })
  document.addEventListener('drop', () => { report('change', 'layout') }, true)
  document.addEventListener('dragstart', event => {
    if (event.target instanceof Element && event.target.closest('[data-audit="layout"]')) report('change', 'layout')
  }, true)
  document.addEventListener('dragend', event => {
    if (event.dataTransfer?.dropEffect === 'none' && event.target instanceof Element && event.target.closest('[data-audit="layout"]')) report('cancel', 'layout')
  }, true)
}
