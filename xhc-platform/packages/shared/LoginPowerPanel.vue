<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, ref} from 'vue'

const profiles = [
  {watts: 20, name: '手机快充', volts: [5, 9], amps: '2.22', icon: 'M9 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z M11 18h2'},
  {watts: 30, name: '平板快充', volts: [5, 9, 15], amps: '2', icon: 'M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z M10 18h4'},
  {watts: 65, name: '笔记本供电', volts: [5, 9, 15, 20], amps: '3.25', icon: 'M5 4.5h14.5q1 0 1 1.5v11h-17V6q0-1.5 1.5-1.5z M3.5 17l-1.8 3h20.6l-1.8-3'}
]
const index = ref(0)
const profile = computed(() => profiles[index.value])
const steps = computed(() => {
  const volts = profile.value.volts
  return volts.map((v, i) => {
    const y = 40 - v * 1.65
    const end = 240 * (i + 1) / volts.length
    return (i === 0 ? 'M0 ' : 'V') + y + ' H' + end
  }).join(' ')
})
const motion = matchMedia('(prefers-reduced-motion: no-preference)')
let timer: number | undefined
function restartRotation() {
  window.clearInterval(timer)
  if (!document.hidden && motion.matches) {
    timer = window.setInterval(() => { index.value = (index.value + 1) % profiles.length }, 5000)
  }
}
function selectProfile(selected: number) {
  index.value = selected
  restartRotation()
}
onMounted(() => {
  restartRotation()
  document.addEventListener('visibilitychange', restartRotation)
  motion.addEventListener('change', restartRotation)
})
onBeforeUnmount(() => {
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange', restartRotation)
  motion.removeEventListener('change', restartRotation)
})
</script>

<template>
<section class="power-panel" aria-labelledby="employee-power-title">
  <header class="power-header"><h2 id="employee-power-title">快充方案</h2><span>USB PD 示例</span></header>
  <div class="power-options" role="group" aria-label="选择快充方案功率" :style="{'--offset': index * 100 + '%'}">
    <button v-for="(item, i) in profiles" :key="item.watts" type="button"
            :aria-pressed="i === index" @click="selectProfile(i)">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="item.icon"/></svg>
      <span><b>{{item.watts}}<small> W</small></b><span>{{item.name}}</span></span>
    </button>
  </div>
  <div class="readouts">
    <figure>
      <figcaption>最高功率组合</figcaption>
      <p class="pair">{{profile.volts.at(-1)}} V × {{profile.amps}} A</p>
      <div class="meter" :style="{'--ratio': profile.watts / 65}"></div>
      <div class="scale"><span>0 W</span><span>65 W</span></div>
    </figure>
    <figure>
      <figcaption>固定输出档位</figcaption>
      <div class="plot">
        <svg viewBox="0 0 240 42" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id="login-voltage-fill" x2="0" y2="1">
              <stop stop-color="#88d6d1" stop-opacity=".6"/><stop offset="1" stop-color="#a1d9eb" stop-opacity=".12"/>
            </linearGradient>
            <path id="login-voltage-line" :d="steps" pathLength="100"/>
          </defs>
          <path :d="steps + ' V42 H0 Z'" fill="url(#login-voltage-fill)"/>
          <use href="#login-voltage-line" class="voltage-track"/>
          <use href="#login-voltage-line" class="current-trail"/>
        </svg>
        <div class="volt-labels"><span v-for="v in profile.volts" :key="v">{{v}} V</span></div>
      </div>
    </figure>
  </div>
</section>
</template>

<style scoped>
.power-panel {
 --panel-pad: clamp(15px,3.1cqw,26px);
 margin: 16px 0 0; padding: 18px var(--panel-pad) 19px;
 border: 1px solid #ffffff69; border-radius: 22px;
 background: radial-gradient(ellipse at 93% 94%,#cde8e743,transparent 58%),linear-gradient(115deg,#ffffff60,#f8fbff36);
 box-shadow: 0 6px 22px #34557b07;
}
.power-header { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.power-header h2 { margin: 0; font-size: 17px; font-weight: 650; letter-spacing: .02em; }
.power-header span,.scale { font-size: 11px; color: #536980; }
.power-options {
 position: relative; isolation: isolate; display: grid; grid-template-columns: repeat(3,minmax(0,1fr));
 margin: 13px 0 18px; padding: 4px; border-radius: 15px; background: #d8e4f188;
}
.power-options::before {
 content: ""; position: absolute; z-index: -1; inset: 4px auto 4px 4px;
 width: calc((100% - 8px)/3); transform: translateX(var(--offset,0%)); border-radius: 11px;
 background: #fff; box-shadow: 0 2px 7px #2c517b22;
}
.power-options button {
 display: flex; align-items: center; justify-content: center; gap: clamp(6px,1.4cqw,12px); min-height: 52px;
 cursor: pointer; font: inherit; border: 0; border-radius: 11px; padding: 5px; color: #4d647b; background: transparent; line-height: 1.15; text-align: left;
}
.power-options button > span { display: grid; gap: 3px; }
.power-options button > svg { width: 23px; height: 23px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.power-options b { font-size: 21px; font-weight: 650; font-variant-numeric: tabular-nums; }
.power-options small { font-size: 12px; }
.power-options button span span { font-size: 12px; }
.power-options button[aria-pressed=true] { color: #24508c; }
.power-options button:hover { color: #183972; }
.readouts { display: grid; grid-template-columns: .85fr 1.25fr; align-items: start; gap: clamp(16px,5cqw,52px); }
.readouts figure { margin: 0; min-width: 0; }
.readouts figcaption { font-size: 12px; font-weight: 600; color: #415b73; }
.plot { margin-top: 9px; }
.plot svg { display: block; width: 100%; height: 42px; overflow: hidden; }
.voltage-track,.current-trail { fill: none; stroke-linejoin: round; }
.voltage-track { stroke: #348997; stroke-width: 2; }
.current-trail { visibility: hidden; stroke: #1faeaf; stroke-width: 4; stroke-linecap: round; stroke-dasharray: 12 108; }
.volt-labels { display: flex; padding-top: 4px; }
.volt-labels span { flex: 1; text-align: center; font-size: 10px; color: #335b72; white-space: nowrap; }
.pair { font-size: clamp(20px,3.8cqw,30px); font-weight: 600; letter-spacing: -.03em; margin: 10px 0 6px; }
.meter { height: 7px; border-radius: 3px; overflow: hidden; background: #dce7f8; }
.meter::after { content: ""; display: block; height: 100%; background: linear-gradient(100deg,#3e6cda 25%,#7cc8fb 45%,#3766d7 65%); background-size: 230% 100%; border-radius: inherit; transform-origin: left; transform: scaleX(var(--ratio)); }
.scale { display: flex; justify-content: space-between; margin-top: 3px; }
@media(max-width: 420px) {
 .power-options button > svg { display: none; }
 .power-options button { text-align: center; }
 .readouts { grid-template-columns: .95fr 1fr; gap: 12px; }
 .pair { font-size: 18px; }
}
@media(prefers-reduced-motion: no-preference) {
 .power-options::before { transition: transform .55s cubic-bezier(.22,.8,.24,1); }
 .meter::after { transition: transform .55s ease; animation: power-sheen 3s linear infinite; }
 .current-trail { visibility: visible; animation: current-flow 3s linear infinite; }
 @keyframes current-flow { from { stroke-dashoffset: 12; } to { stroke-dashoffset: -108; } }
 @keyframes power-sheen { from { background-position: 155% 0; } to { background-position: -22% 0; } }
}

.power-options button:focus-visible { outline: 2px solid #387de0; outline-offset: 1px; }
@media (max-width: 900px) {
 .power-panel { --panel-pad: clamp(15px,3vw,22px); grid-row: 3; margin: 0; width: 100%; container-type: inline-size; }
}
</style>
