/** Shanghai calendar dates, independent of the browser's local timezone. */
export function shanghaiToday(now=new Date()){
 return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(now)
}
export type CalendarPeriod='week'|'month'|'quarter'|'year'
const iso=(d:Date)=>d.toISOString().slice(0,10)
export function calendarWindow(period:CalendarPeriod, anchor:string, offset=0, today=shanghaiToday()){
 const start=new Date(anchor+'T00:00:00Z')
 if(period==='week')start.setUTCDate(start.getUTCDate()-(start.getUTCDay()+6)%7+7*offset)
 else {
  const months=period==='year'?12:period==='quarter'?3:1
  start.setUTCDate(1)
  start.setUTCMonth(Math.floor(start.getUTCMonth()/months)*months+offset*months)
 }
 const end=new Date(start)
 if(period==='week')end.setUTCDate(end.getUTCDate()+6)
 else {
  end.setUTCMonth(end.getUTCMonth()+(period==='year'?12:period==='quarter'?3:1))
  end.setUTCDate(0)
 }
 return {from:iso(start),to:iso(end)>today?today:iso(end)}
}
export function portalPeriod(value:string,now=new Date()){
 const today=shanghaiToday(now)
 const period=value==='week'||value==='quarter'||value==='year'?value:value==='month'||value==='calendarMonth'?'month':'year'
 return calendarWindow(period,today,0,today)
}
export function periodCaption(period:string, from:string, to:string){
 if(period==='week')return from+' 至 '+to
 if(period==='year')return from.slice(0,4)+' 年'
 if(period==='quarter')return from.slice(0,4)+' 年 第 '+Math.ceil(Number(from.slice(5,7))/3)+' 季度'
 return from.slice(0,7).replace('-',' 年 ')+' 月'
}
