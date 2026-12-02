for (const slot of document.querySelectorAll('[data-icon]')) {
  const drawing = ICONS[slot.dataset.icon]
  if (drawing) slot.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" focusable="false">'+drawing+'</svg>'
}

const agenda = [
  [['10:30','跨部门周会','会议室 A']],
  [['09:30','样品交付碰头会','线上会议'],['14:00','65 W 双口快充样机联调','研发实验室'],['16:30','客户应用反馈复盘','会议室 B']],
  [['10:00','140 W 验证样机评审','研发实验室']],
  [['15:00','评估板齐套确认','供应链会议室']],
  [['11:00','应用工程答疑','会议室 A']], [], []
]
function selectDay(day) {
  const events=document.getElementById('events')
  events.replaceChildren()
  for (const control of document.querySelectorAll('[data-day]')) control.setAttribute('aria-pressed',String(Number(control.dataset.day)===day))
  for (const [time,name,place] of agenda[day]) {
    const row=document.createElement('button')
    row.className='event'
    row.dataset.title=name
    row.dataset.detail=time+'　'+place
    row.innerHTML='<time>'+time+'</time><b>'+name+'<small>'+place+'</small></b>'
    events.append(row)
  }
  if (!agenda[day].length) {
    const empty=document.createElement('p')
    empty.textContent='当天暂无日程'
    events.append(empty)
  }
}
if (document.getElementById('events')) selectDay(1)
const dialog=document.querySelector('dialog')
document.addEventListener('click',event=>{
  const day=event.target.closest('[data-day]')
  if (day) return selectDay(Number(day.dataset.day))
  const target=event.target.closest('[data-detail]')
  if (!target) return
  document.getElementById('detail-title').textContent=target.dataset.title
  const body=document.getElementById('detail-body')
  body.replaceChildren(...target.dataset.detail.split('|').map(text=>{
    const line=document.createElement('p')
    line.textContent=text
    return line
  }))
  dialog.showModal()
})
dialog.querySelector('button').addEventListener('click',()=>dialog.close())
dialog.addEventListener('click',event=>{
  if(event.target!==dialog)return
  const rect=dialog.getBoundingClientRect()
  if(event.clientX<rect.left || event.clientX>rect.right || event.clientY<rect.top || event.clientY>rect.bottom)dialog.close()
})

