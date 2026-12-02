<script setup lang="ts">
import { ref } from 'vue'
import LoginWaterScene from './LoginWaterScene.vue'
import EmployeeLoginShowcase from './EmployeeLoginShowcase.vue'
import LoginPowerPanel from './LoginPowerPanel.vue'
import FeishuLogin from './FeishuLogin.vue'
import {useRouter,useRoute} from 'vue-router'
import { useAuth } from './auth'
import Logo from './Logo.vue'
import Icon from './Icon.vue'

const props=defineProps<{ admin?: boolean }>()
const router=useRouter(),route=useRoute()
const auth = useAuth()
const username = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
const help = ref(false)
const year = new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', year: 'numeric' }).format(new Date()).replace('年', '')

async function login() {
  if (busy.value) return
  error.value = ''
  if (!username.value.trim() || !password.value) {
    error.value = '请输入账号和密码'
    return
  }
  busy.value = true
  try {
    await auth.login(username.value.trim(), password.value)
    password.value = ''
    if(!props.admin && auth.user && route.path==='/' && !auth.canPath('/')) {
      const top=auth.user.menus.find(m=>m.kind==='TOP_MENU')
      await router.replace(top?.path||auth.user.menus.find(m=>m.parentId===top?.id&&m.path)?.path||'/no-access')
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="xhc-login" :class="{ 'xhc-login--admin': admin }">
    <div class="xhc-login-atmosphere" aria-hidden="true"><div class="xhc-login-glow"/><div class="xhc-login-grid"/></div>

    <header class="xhc-login-header">
      <div class="xhc-login-brand"><span class="xhc-login-logo"><Logo/></span><div><strong>芯华超</strong><span>XINHUACHAO</span></div><i/><p>企业协同平台</p></div>
      <div class="xhc-login-edition"><span/>{{ admin ? '管理控制台' : '企业数字工作空间' }}</div>
    </header>

    <main class="xhc-login-main">
      <section v-if="admin" class="xhc-login-story" aria-label="芯华超企业协同平台">
        <h1>让协作有序，<br><span>让业务向前。</span></h1>
        <LoginWaterScene/>
      </section>
      <EmployeeLoginShowcase v-else>
        <LoginPowerPanel/>
      </EmployeeLoginShowcase>

      <section class="xhc-login-card" aria-labelledby="xhc-login-title">
        <div class="xhc-login-card-top"><span class="xhc-login-card-symbol"><Icon :name="admin ? 'shield' : 'building'"/></span></div>
        <div class="xhc-login-card-heading"><h2 id="xhc-login-title">{{ admin ? '登录管理中心' : '员工登录' }}</h2></div>
        <div v-if="error || auth.error" class="xhc-login-error" role="alert"><Icon name="info"/><span>{{ error || auth.error }}</span></div>
        <form class="xhc-login-form" @submit.prevent="login" :aria-busy="busy">
          <div class="xhc-login-field"><label for="username">企业账号</label><el-input id="username" v-model="username" class="xhc-login-input" size="large" placeholder="请输入企业账号" autocomplete="username" :disabled="busy" autocapitalize="none" :spellcheck="false"><template #prefix><svg class="xhc-field-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.5"/><path d="M5 20v-2a7 7 0 0 1 14 0v2"/></svg></template></el-input></div>
          <div class="xhc-login-field"><label for="password">登录密码</label><el-input id="password" v-model="password" class="xhc-login-input" type="password" size="large" show-password placeholder="请输入登录密码" autocomplete="current-password" :disabled="busy"><template #prefix><svg class="xhc-field-icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="10" width="14" height="11" rx="2.5"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/></svg></template></el-input></div>
          <div class="xhc-login-form-meta"><span><Icon name="shield"/>企业身份验证</span><button type="button" @click="help=true">登录遇到问题？</button></div>
          <el-button class="xhc-login-submit" type="primary" size="large" native-type="submit" :loading="busy"><span>{{ busy ? '正在登录…' : admin ? '登录管理中心' : '登录工作空间' }}</span><Icon v-if="!busy" name="arrowRight"/></el-button>
        </form><FeishuLogin v-if="!admin"/>
        <div class="xhc-login-card-footer"><span/><p>{{ admin ? '仅限已获授权的管理员访问' : '账号由企业管理员统一分配' }}</p><span/></div>
      </section>
    </main>

    <footer class="xhc-login-footer"><span>© {{year}} 芯华超 · 企业协同平台</span></footer>
    <el-dialog v-model="help" title="登录帮助" width="min(440px,92vw)" class="xhc-login-help"><p>请使用企业管理员为你分配的账号登录。如果忘记密码或账号无法使用，请联系企业管理员处理。</p><p v-if="admin">管理中心仅向已授予管理权限的账号开放。</p><template #footer><el-button type="primary" @click="help=false">我知道了</el-button></template></el-dialog>
  </div>
</template>

<style scoped>
.xhc-login{--login-blue:#315ed0;--login-ink:#20334f;position:relative;isolation:isolate;display:flex;flex-direction:column;min-height:100svh;overflow:hidden;background:#f6f8fc;color:var(--login-ink);font-family:"Segoe UI","Microsoft YaHei","PingFang SC",sans-serif;-webkit-font-smoothing:antialiased}
.xhc-login-atmosphere{position:absolute;inset:0;z-index:-1;pointer-events:none;overflow:hidden;background:radial-gradient(ellipse at 96% 10%,#eaf0fc 0,transparent 42%),linear-gradient(116deg,#f0f5fc 0%,#f8fafc 56%,#f6f8fc 100%)}
.xhc-login-glow{position:absolute;width:70vw;height:70vw;left:-24vw;top:10%;border-radius:50%;background:radial-gradient(circle,#dce8fb7d 0,#e7effc66 40%,transparent 70%);animation:xhc-atmosphere 24s ease-in-out infinite alternate;will-change:transform}
.xhc-login-grid{position:absolute;inset:0;background-image:linear-gradient(#7393c707 1px,transparent 1px),linear-gradient(90deg,#7393c707 1px,transparent 1px);background-size:64px 64px;mask-image:linear-gradient(110deg,#000 5%,transparent 65%)}
.xhc-login-header{position:relative;display:flex;align-items:center;justify-content:space-between;padding:36px 4.2vw;gap:24px;flex-shrink:0}
.xhc-login-brand{display:flex;align-items:center;gap:13px}.xhc-login-logo{display:grid;place-items:center;width:43px;height:43px;color:#355fbd}.xhc-login-logo svg{width:43px;height:43px}.xhc-login-brand strong{display:block;font-size:23px;line-height:1.3;font-weight:700;letter-spacing:3px;color:#203652}.xhc-login-brand div>span{display:block;margin-top:4px;font-size:7px;letter-spacing:2.3px;color:#8092ac}.xhc-login-brand i{width:1px;height:25px;background:#d8e0ed;margin:0 8px 0 10px}.xhc-login-brand p{font-size:13px;letter-spacing:1px;color:#687b96}.xhc-login-edition{display:flex;align-items:center;gap:9px;font-size:12px;color:#7a8aa2;letter-spacing:.5px}.xhc-login-edition>span{width:5px;height:5px;background:#7e99c9;border-radius:50%}
.xhc-login-main{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 438px;align-items:center;gap:70px;width:100%;max-width:1350px;margin:auto;padding:36px 55px 58px;flex:1}
.xhc-login-story{align-self:center;min-width:0;padding-top:10px}.xhc-login-story h1{font-size:clamp(38px,3.4vw,54px);line-height:1.5;letter-spacing:2px;font-weight:600;color:var(--login-ink);margin:0}.xhc-login-story h1>span{color:#3c65b0}
.xhc-login-card{position:relative;background:#ffffffed;border:1px solid #fff;outline:1px solid #e4eaf580;border-radius:18px;padding:36px 39px 28px;box-shadow:0 20px 70px #3153810b,0 2px 8px #27477404;animation:xhc-card-enter .65s ease-out both;align-self:center;margin-top:-5px}.xhc-login-card:before{content:"";position:absolute;height:3px;width:44px;border-radius:0 0 3px 3px;top:0;left:39px;background:#5b80cf}.xhc-login-card-top{display:flex;align-items:center;gap:10px;color:#9aa8bc;font-size:8px;letter-spacing:1.7px;font-weight:500}.xhc-login-card-symbol{display:grid;place-items:center;width:32px;height:32px;background:#eff4fc;border:1px solid #e5edf9;border-radius:9px;color:#6689ca}.xhc-login-card-symbol :deep(.icon){width:17px;height:17px}.xhc-login-card-heading{margin:28px 0 31px}.xhc-login-card-heading h2{font-size:29px;line-height:1.5;font-weight:600;letter-spacing:1px;color:#233650;margin:0}
.xhc-login-field+.xhc-login-field{margin-top:23px}.xhc-login-field>label{display:block;color:#4e617d;font-size:12px;font-weight:500;letter-spacing:.4px;margin-bottom:10px}.xhc-login-input :deep(.el-input__wrapper){padding:1px 15px;min-height:49px;background:#fafbfd;box-shadow:0 0 0 1px #e1e7f1 inset;border-radius:7px;transition:box-shadow .2s,background .2s}.xhc-login-input :deep(.el-input__wrapper:hover){box-shadow:0 0 0 1px #b6c9e8 inset;background:#fff}.xhc-login-input :deep(.el-input__wrapper.is-focus){box-shadow:0 0 0 1px #7799d9 inset,0 0 0 3px #4e7ad80b;background:#fff}.xhc-login-input :deep(.el-input__inner){height:47px;font-size:13px;letter-spacing:.3px;color:#334b6b;font-family:inherit;border:0;background:transparent}.xhc-login-input :deep(.el-input__inner::placeholder){color:#adb8c9;font-size:12px}.xhc-login-input :deep(.el-input__prefix-inner){margin-right:3px}.xhc-login-input :deep(.el-input__password){color:#a3b2c7;font-size:16px}.xhc-field-icon{width:17px;height:17px;stroke:#96a8c4;fill:none;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.xhc-login-form-meta{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:17px;font-size:11px}.xhc-login-form-meta>span{display:flex;align-items:center;gap:5px;color:#98a6bb}.xhc-login-form-meta :deep(.icon){width:12px;height:12px;color:#98acc8}.xhc-login-form-meta>button{font-size:11px;padding:3px 0;color:#7188ad;background:transparent;border:0;transition:color .2s}.xhc-login-form-meta>button:hover{color:#315ed0}.xhc-login-form-meta>button:focus-visible{outline:2px solid #7195da;outline-offset:4px;border-radius:2px}
.xhc-login-submit.el-button{height:49px;min-height:49px;width:100%;margin:26px 0 0;border-radius:7px;border:1px solid #315ed0;background:linear-gradient(100deg,#3a69d6,#315dcb);color:#fff;box-shadow:0 5px 13px #315ed01a;font-family:inherit;font-size:13px;font-weight:500;letter-spacing:2px;transition:transform .2s,box-shadow .2s,background .2s;padding:0 20px}.xhc-login-submit.el-button:hover{background:linear-gradient(100deg,#4473df,#3866d4);border-color:#3968d5;box-shadow:0 7px 17px #315ed026;transform:translateY(-1px)}.xhc-login-submit.el-button:active{transform:translateY(0)}.xhc-login-submit :deep(.icon){width:16px;height:16px;margin-left:17px;color:#dce6ff}.xhc-login-submit.el-button:focus-visible{outline:3px solid #9fb9ec;outline-offset:3px}.xhc-login-card-footer{display:flex;align-items:center;gap:12px;margin-top:29px}.xhc-login-card-footer>span{height:1px;flex:1;background:#edf1f6}.xhc-login-card-footer p{font-size:10px;color:#a6b1c2;white-space:nowrap;letter-spacing:.3px}
.xhc-login-error{display:flex;align-items:flex-start;gap:9px;padding:11px 12px;border:1px solid #f0d9d6;background:#fff8f7;border-radius:6px;font-size:12px;color:#b46661;line-height:1.7;margin:-11px 0 22px}.xhc-login-error :deep(.icon){width:15px;height:15px;flex-shrink:0;margin-top:2px}.xhc-login-footer{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:23px 4.2vw 28px;color:#9aa8bb;font-size:10px;letter-spacing:.5px;flex-shrink:0}.xhc-login-help p{font-size:13px;line-height:2;color:#6b7f9a;margin-bottom:12px}
@keyframes xhc-atmosphere{from{transform:translate3d(0,0,0) scale(1)}to{transform:translate3d(7%,4%,0) scale(1.08)}}
@keyframes xhc-card-enter{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
@media(min-width:901px){.xhc-login-story h1{display:none}}
@media(min-width:1600px){.xhc-login-main{max-width:1450px;gap:110px;grid-template-columns:minmax(0,1fr) 460px}.xhc-login-card{padding:42px 43px 33px}.xhc-login-story h1{font-size:57px}.xhc-login-card-heading{margin-bottom:36px}.xhc-login-header{padding-top:43px}}
@media(max-width:1150px){.xhc-login-main{gap:45px;padding:35px 50px 55px;grid-template-columns:minmax(0,1fr) 398px}.xhc-login-card{padding:32px}.xhc-login-story h1{font-size:40px}.xhc-login-card-heading h2{font-size:27px}}
@media(max-width:900px){.xhc-login-main{grid-template-columns:1fr;max-width:580px;padding:25px 35px 45px;gap:32px;flex:0;margin:auto}.xhc-login-story{text-align:center;padding-top:0}.xhc-login-story h1{font-size:29px;line-height:1.55;letter-spacing:1px}.xhc-login-story h1 br{display:none}.xhc-login-card{width:100%;margin:0;padding:30px 35px}.xhc-login-card-heading{margin-top:22px;margin-bottom:27px}.xhc-login-card-top{font-size:7px}.xhc-login-header{padding:27px 30px}.xhc-login-footer{padding:20px 30px 25px;font-size:9px}.xhc-login-brand p{font-size:11px}.xhc-login-edition{font-size:10px}}
@media(max-width:520px){.xhc-login-header{padding:24px 24px 18px}.xhc-login-brand{gap:8px}.xhc-login-logo,.xhc-login-logo svg{width:33px;height:33px}.xhc-login-brand strong{font-size:20px;letter-spacing:2px}.xhc-login-brand div>span{font-size:6px;letter-spacing:1.3px}.xhc-login-brand i,.xhc-login-brand p{display:none}.xhc-login-edition{font-size:10px;letter-spacing:0}.xhc-login-main{padding:20px 22px 28px;gap:24px}.xhc-login-story h1{font-size:25px}.xhc-login-card{padding:25px 25px 23px;border-radius:13px}.xhc-login-card:before{left:25px}.xhc-login-card-heading{margin:19px 0 25px}.xhc-login-card-heading h2{font-size:26px}.xhc-login-field+.xhc-login-field{margin-top:21px}.xhc-login-card-footer{margin-top:25px}.xhc-login-card-footer p{font-size:9px}.xhc-login-footer{justify-content:center;text-align:center;padding:14px 20px 23px;font-size:9px}.xhc-login-footer>span:last-child{display:none}.xhc-login-glow{width:120vw;height:120vw;left:-30vw;top:10%}}
@media(max-height:780px) and (min-width:901px){.xhc-login-header{padding-top:25px;padding-bottom:20px}.xhc-login-footer{padding-top:15px;padding-bottom:20px}.xhc-login-main{padding-top:10px;padding-bottom:20px}.xhc-login-card{padding:27px 35px 23px}.xhc-login-card-heading{margin:20px 0 22px}.xhc-login-field+.xhc-login-field{margin-top:18px}.xhc-login-submit.el-button{margin-top:21px}.xhc-login-card-footer{margin-top:23px}}
@media(prefers-reduced-motion:reduce){.xhc-login-glow,.xhc-login-card{animation:none!important}.xhc-login-submit.el-button,.xhc-login-input :deep(.el-input__wrapper){transition:none}.xhc-login-submit.el-button:hover{transform:none}}
</style>
