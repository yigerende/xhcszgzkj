<script setup lang="ts">
import LoginWaterScene from './LoginWaterScene.vue'
</script>

<template>
  <div class="showcase">
    <section class="hero" aria-labelledby="employee-platform-title">
      <div class="copy">
        <h1 id="employee-platform-title"><span class="display-name" lang="en">XHC</span><span class="system-name">业务管理系统</span></h1>
        <p>订单跟进 · 研发协作 · 采购审批</p>
      </div>
      <LoginWaterScene compact/>
    </section>
    <slot/>
  </div>
</template>

<style scoped>
@font-face {
  font-family: "XHC Wordmark";
  src: url("./assets/brand-title.woff") format("woff");
  font-display: swap;
}
.showcase { min-width: 0; container-type: inline-size; }
.hero { display: grid; grid-template-columns: .76fr 1.24fr; align-items: center; gap: 10px; }
.copy h1 { margin: 0; display: grid; justify-items: start; gap: 8px; }
.display-name {
 font: 400 clamp(56px,9.6cqw,79px)/1 "XHC Wordmark",Arial,sans-serif;
 letter-spacing: -.045em; color: #244c92;
}
@supports (background-clip: text) {
 .display-name { background: linear-gradient(108deg,#172e65 6%,#305bc1 46%,#1a89a1 94%); background-clip: text; color: transparent; }
}
@media(forced-colors: active) { .display-name { background: none; color: CanvasText; } }
.system-name { color: #223c5a; font-size: clamp(22px,3.9cqw,32px); font-weight: 600; line-height: 1.3; letter-spacing: .12em; }
.copy p { margin: 17px 0 0; color: #526882; font-size: clamp(12px,1.8cqw,14px); line-height: 1.7; }
@media (max-width: 1080px) {
 .hero { grid-template-columns: 1fr; gap: 12px; }
 .copy h1 { display: flex; flex-wrap: wrap; align-items: baseline; gap: 12px; }
 .display-name { font-size: 42px; }
 .system-name { font-size: 21px; }
 .copy p { margin-top: 6px; }
}
@media (max-width: 900px) {
 .showcase { display: contents; }
 .hero { grid-row: 1; }
 .display-name { font-size: 36px; }
 .system-name { font-size: 19px; }
 .copy p { font-size: 12px; }
}
</style>
