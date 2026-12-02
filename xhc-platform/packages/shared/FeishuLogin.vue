<script setup lang="ts">
import {onBeforeUnmount, onMounted, ref} from 'vue'
import {useRoute} from 'vue-router'
import {api} from './api'

const props = defineProps<{mobile?: boolean}>()
const route = useRoute()
const enabled = ref(false)
const checking = ref(false)
const feedback = ref('')
const lifetime = new AbortController()
const inFeishu = /Feishu|Lark/i.test(navigator.userAgent)

async function checkLogin(manual: boolean) {
  if (checking.value) return
  checking.value = true
  feedback.value = ''
  try {
    const status = await api<{enabled: boolean}>('/auth/feishu/status', {signal: lifetime.signal, cache: 'no-store'})
    if (lifetime.signal.aborted) return
    enabled.value = status.enabled
    if (!status.enabled) {
      if (manual) feedback.value = '飞书登录尚未启用，请使用企业账号登录。'
      return
    }
    if (!manual) {
      const key = 'xhc-feishu-attempt:' + route.fullPath
      if (!inFeishu || sessionStorage.getItem(key)) return
      sessionStorage.setItem(key, '1')
    }
    const query = new URLSearchParams({surface: props.mobile ? 'mobile' : 'pc', next: route.fullPath})
    window.location.assign('/api/auth/feishu/login?' + query)
  } catch {
    if (manual && !lifetime.signal.aborted) feedback.value = '暂时无法连接飞书登录服务，请重试或使用企业账号登录。'
  } finally {
    checking.value = false
  }
}

onMounted(() => {
  if (props.mobile || inFeishu) void checkLogin(false)
})
onBeforeUnmount(() => lifetime.abort())
</script>

<template>
  <button v-if="!mobile || enabled" class="feishu-login" type="button" :disabled="checking" @click="checkLogin(true)">
    <svg v-if="!mobile" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true">
      <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>
      <path d="M14 13v4h4v4h3m0-8v3m-7 4v1"/>
    </svg>
    {{ mobile ? '使用飞书身份登录' : '飞书扫码登录' }}
  </button>
  <p v-if="feedback" class="feishu-feedback" role="status">{{ feedback }}</p>
</template>

<style scoped>
.feishu-login {
  width: 100%; min-height: 44px; margin-top: 10px; display: flex; align-items: center; justify-content: center; gap: 9px;
  border: 1px solid #cfdbeb; border-radius: 7px; background: #fbfcff; color: #304a68; font-weight: 500; line-height: 1.4;
  font-family: inherit; font-size: 14px; cursor: pointer;
}
.feishu-login svg { width: 17px; height: 17px; color: #2674be; }
.feishu-login:hover { background: #f1f6ff; border-color: #a2bddf; }
.feishu-login:focus-visible { outline: 2px solid #517aca; outline-offset: 3px; }
.feishu-login:disabled { cursor: progress; }
.feishu-feedback { margin: 8px 0 0; color: #53647c; font-size: 12px; line-height: 1.6; }
</style>
