<script setup lang="ts">
import { ref } from 'vue'
import FeishuLogin from '../../../../packages/shared/FeishuLogin.vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../../../../packages/shared/auth'
import EmployeeLoginShowcase from '../../../../packages/shared/EmployeeLoginShowcase.vue'
import Icon from '../../../../packages/shared/Icon.vue'

const auth = useAuth(), route = useRoute(), router = useRouter()
const username = ref(''), password = ref(''), busy = ref(false), error = ref('')
const passwordVisible = ref(false)
async function login() {
  if (busy.value) return
  if (!username.value.trim() || !password.value) { error.value = '请输入企业账号和密码'; return }
  busy.value = true; error.value = ''
  try {
    await auth.login(username.value.trim(), password.value)
    password.value = ''
    if (!auth.user) throw new Error(auth.error || '登录状态未建立，请重新登录')
    if (route.path!=='/'&&!auth.canPath(route.path)) await router.replace('/no-access')
  } catch (e) { error.value = (e as Error).message }
  finally { busy.value = false }
}
</script>

<template>
  <main class="m-login">
    <div class="login-layout">
      <EmployeeLoginShowcase/>
      <section class="login-card" aria-labelledby="mobile-login-title">
        <h2 id="mobile-login-title">员工登录</h2>
        <div v-if="error || auth.error" class="m-error" role="alert">{{error || auth.error}}</div>
        <form @submit.prevent="login" :aria-busy="busy">
          <div class="login-field">
            <label for="username">企业账号</label>
            <input id="username" v-model="username" autocomplete="username" autocapitalize="none" enterkeyhint="next"
                   :spellcheck="false" placeholder="请输入企业账号" :disabled="busy" required>
          </div>
          <div class="login-field">
            <label for="password">登录密码</label>
            <div class="password-field">
              <input id="password" v-model="password" :type="passwordVisible ? 'text' : 'password'"
                     autocomplete="current-password" enterkeyhint="go" placeholder="请输入登录密码" :disabled="busy" required>
              <button type="button" class="password-toggle" :aria-label="passwordVisible ? '隐藏密码' : '显示密码'"
                      :disabled="busy" @click="passwordVisible = !passwordVisible">
                <Icon name="eye"/><i v-if="passwordVisible" aria-hidden="true"/>
              </button>
            </div>
          </div>
          <van-button class="login-submit" block type="primary" native-type="submit" :loading="busy">登录工作空间</van-button>
        </form>
        <FeishuLogin mobile/>
      </section>
    </div>
  </main>
</template>

<style scoped>
.m-login {
  min-height: 100svh;
  padding: calc(20px + env(safe-area-inset-top)) max(16px, env(safe-area-inset-right)) calc(24px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left));
  background: radial-gradient(ellipse at 92% 8%,#dce9fa80,transparent 45%),linear-gradient(145deg,#f5f9fe,#edf3fb 70%,#f7fafc);
}
.login-layout {
  display: grid; gap: 16px; align-content: start;
  width: min(100%, 480px); margin: 0 auto;
}
.login-card {
  min-width: 0; padding: 21px clamp(17px,5vw,30px) 22px;
  background: #ffffffb3; border-radius: 20px; border: 1px solid #d8e3f080;
  box-shadow: 0 6px 24px #233e6808;
}
.login-card h2 { margin: 0 0 16px; font-size: 23px; line-height: 1.25; color: #203752; }
.login-card form { display: grid; gap: 12px; }
.login-field { display: grid; gap: 5px; min-width: 0; }
.login-field label { font-size: 13px; font-weight: 550; color: #415872; }
.login-field input {
  width: 100%; height: 45px; border: 1px solid #d7e1ee; border-radius: 9px; padding: 0 13px;
  background: #f8fafd; color: #223950; font-size: 16px;
}
.login-field input::placeholder { color: #62758c; font-size: 14px; }
.login-field input:focus-visible { outline: 2px solid #4877c9; outline-offset: 1px; }
.password-field { position: relative; }
.password-field input { padding-right: 48px; }
.password-toggle {
  position: absolute; inset: 0 1px 0 auto; width: 44px;
  display: grid; place-items: center; padding: 0; border: 0; border-radius: 8px;
  background: transparent; color: #607790;
}
.password-toggle .icon { width: 18px; height: 18px; }
.password-toggle i { position: absolute; width: 19px; height: 1.5px; background: currentColor; transform: rotate(-42deg); }
.login-submit { min-height: 46px; margin-top: 4px; font-size: 15px; font-weight: 600; }
@media (max-height: 650px) and (max-width: 600px) {
  .m-login { padding-top: max(12px,env(safe-area-inset-top)); }
  .login-layout { gap: 11px; }
  .login-card { padding-block: 16px; }
}
@media (min-width: 901px) {
  .m-login { display: grid; align-content: center; padding: 42px 5vw; }
  .login-layout { width: min(100%,1200px); grid-template-columns: minmax(0,1.5fr) minmax(310px,1fr); align-items: center; gap: clamp(36px,6vw,90px); }
  .login-card { padding: 32px; }
}
</style>
