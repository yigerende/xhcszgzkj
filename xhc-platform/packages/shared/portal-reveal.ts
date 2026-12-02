import type {ObjectDirective} from 'vue'

const selector = '[data-widget]:not(.pb-metric-group), .pb-metric, .portal-motion-preview .portal-widget, .portal-motion-preview .chart-sketch'
const cleanups = new WeakMap<HTMLElement, () => void>()

function observeSections(root: HTMLElement, mode: string) {
  cleanups.get(root)?.()
  if (mode !== 'dynamic' || !window.IntersectionObserver) return

  const preference = window.matchMedia('(prefers-reduced-motion: reduce)')
  let visibility: IntersectionObserver | undefined
  let changes: MutationObserver | undefined
  function register(node: Element) {
    if (node.matches(selector)) visibility?.observe(node)
    for (const section of node.querySelectorAll(selector)) visibility?.observe(section)
  }
  function stop() {
    visibility?.disconnect()
    changes?.disconnect()
    for (const section of root.querySelectorAll<HTMLElement>('[data-portal-seen]')) {
      delete section.dataset.portalSeen
      section.style.removeProperty('--portal-delay')
    }
  }
  function start() {
    stop()
    if (preference.matches) return
    visibility = new IntersectionObserver(entries => {
      const visible = entries.filter(entry => entry.isIntersecting)
      visible.sort((a,b) => a.boundingClientRect.top - b.boundingClientRect.top || a.boundingClientRect.left - b.boundingClientRect.left)
      visible.forEach(({target}, index) => {
        visibility?.unobserve(target)
        if (!(target instanceof HTMLElement) || !root.contains(target)) return
        target.style.setProperty('--portal-delay', Math.min(index, 3) * 16 + 'ms')
        target.dataset.portalSeen = ''
      })
    })
    register(root)
    changes = new MutationObserver(records => {
      for (const record of records) {
        for (const node of record.removedNodes) {
          if (!(node instanceof Element)) continue
          visibility?.unobserve(node)
          for (const section of node.querySelectorAll(selector)) visibility?.unobserve(section)
        }
        for (const node of record.addedNodes) if (node instanceof Element) register(node)
      }
    })
    changes.observe(root, {childList:true, subtree:true})
  }
  start()
  preference.addEventListener('change', start)
  cleanups.set(root, () => {
    stop()
    preference.removeEventListener('change', start)
    cleanups.delete(root)
  })
}

export const vPortalReveal: ObjectDirective<HTMLElement,string> = {
  mounted(el, {value}) { observeSections(el, value) },
  updated(el, {value,oldValue}) { if (value !== oldValue) observeSections(el,value) },
  unmounted(el) { cleanups.get(el)?.() }
}
