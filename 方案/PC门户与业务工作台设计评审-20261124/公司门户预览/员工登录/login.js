'use strict'
const examples = {
  20: {volts: [5, 9], amps: '2.22'},
  30: {volts: [5, 9, 15], amps: '2'},
  65: {volts: [5, 9, 15, 20], amps: '3.25'}
}
const options = Array.from(document.querySelectorAll('[data-watt]'))
const selector = document.querySelector('.power-options')
const motion = matchMedia('(prefers-reduced-motion: no-preference)')
const rotationMs = 5000
let rotationTimer
let selectedIndex = 0

function selectPower(button) {
  selectedIndex = options.indexOf(button)
  const watts = Number(button.dataset.watt)
  const {volts, amps} = examples[watts]
  selector.style.setProperty('--offset', (100 * selectedIndex) + '%')
  for (const option of options) option.setAttribute('aria-pressed', String(option === button))

  // Each plateau spans one voltage label. The highlight follows this same path.
  const steps = volts.map((voltage, index) => {
    const y = 40 - voltage * 1.65
    const end = 240 * (index + 1) / volts.length
    return (index === 0 ? 'M0 ' : 'V') + y + ' H' + end
  }).join(' ')
  document.querySelector('#voltage-line').setAttribute('d', steps)
  document.querySelector('#voltage-area').setAttribute('d', steps + ' V42 H0 Z')
  const labels = volts.map(voltage => {
    const label = document.createElement('span')
    label.textContent = voltage + ' V'
    return label
  })
  document.querySelector('#volt-labels').replaceChildren(...labels)
  document.querySelector('#pair').textContent = volts.at(-1) + ' V × ' + amps + ' A'
  document.querySelector('#meter').style.setProperty('--ratio', String(watts / 65))
}
function restartRotation() {
  window.clearInterval(rotationTimer)
  if (document.hidden || !motion.matches) return
  rotationTimer = window.setInterval(() => {
    selectPower(options[(selectedIndex + 1) % options.length])
  }, rotationMs)
}
for (const button of options) {
  button.addEventListener('click', () => {
    selectPower(button)
    restartRotation()
  })
}
selectPower(options[0])

const today = new Date()
const formatDay = options => new Intl.DateTimeFormat('zh-CN', {timeZone: 'Asia/Shanghai', ...options}).format(today)
document.querySelector('#day').textContent = formatDay({month: '2-digit', day: '2-digit'})
document.querySelector('#weekday').textContent = formatDay({weekday: 'long'})

for (const button of document.querySelectorAll('[data-entry]')) {
  button.addEventListener('click', () => {
    const notice = document.querySelector('#notice')
    const link = document.createElement('a')
    link.href = 'http://127.0.0.1:5173/'
    link.target = '_blank'
    link.rel = 'noopener'
    link.textContent = '打开员工登录页'
    notice.replaceChildren(button.dataset.entry + '请在员工系统中使用。', link)
    notice.hidden = false
  })
}

const video = document.querySelector('video')
function syncPlayback() {
  restartRotation()
  if (motion.matches && !document.hidden) video.play().catch(() => {})
  else video.pause()
}
motion.addEventListener('change', syncPlayback)
document.addEventListener('visibilitychange', syncPlayback)
syncPlayback()
