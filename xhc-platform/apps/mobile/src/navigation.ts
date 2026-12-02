import {rootMenu} from '../../../packages/shared/menu-tree'
import { computed } from 'vue'
import { useAuth, type Menu } from '../../../packages/shared/auth'

export function useMobileNavigation() {
  const auth = useAuth()
  const pages = computed(() => (auth.user?.menus ?? []).filter((menu): menu is Menu & {path:string} => !!menu.path))
  const page = (key: string) => pages.value.find(menu => menu.pageKey === key)
  const tabs = computed(() => ['home', 'tasks', 'requests', 'applications', 'assistant'].map(key => page(key)).filter((menu): menu is Menu & {path:string} => !!menu))
  const groups = computed(() => (auth.user?.menus ?? []).filter(menu => menu.kind === 'TOP_MENU').map(top => ({
    ...top, items: pages.value.filter(menu => rootMenu(auth.user?.menus||[],menu.id)?.id===top.id),
  })).filter(group => group.items.length))
  return { pages, page, tabs, groups }
}
