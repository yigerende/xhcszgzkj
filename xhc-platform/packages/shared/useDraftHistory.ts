import {computed,ref,watch,nextTick} from 'vue'

/** Session-local editing history. Never restores server versions or publication state. */
export function useDraftHistory<T>(read:()=>T|undefined,apply:(value:T)=>void,paused:()=>boolean=()=>false){
 const revision=ref(0),restoring=ref(false)
 let states:string[]=[],index=-1,ready=false,inputTarget:EventTarget|null=null,lastTarget:EventTarget|null=null,lastTime=0
 // PostgreSQL JSONB reorders object keys. A save response is not an edit.
 const serialize=()=>{const value=read();return value===undefined?undefined:JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(k=>[k,item[k]])):item)}
 function reset(){const value=serialize();states=value?[value]:[];index=states.length-1;ready=!!value;lastTarget=null;revision.value++}
 function record(){if(!ready||restoring.value||paused())return;const value=serialize();if(!value||value===states[index])return;const now=performance.now(),merge=inputTarget&&inputTarget===lastTarget&&now-lastTime<700&&index===states.length-1&&index>0
  states.splice(index+1);if(merge)states[index]=value;else{states.push(value);index++}
  let bytes=states.reduce((n,s)=>n+s.length*2,0);while(states.length>2&&(states.length>40||bytes>8*1024*1024)){bytes-=states.shift()!.length*2;index--}
  lastTarget=inputTarget;lastTime=now;revision.value++
 }
 function boundary(){record();inputTarget=null;lastTarget=null}
 function input(event:Event){inputTarget=event.target}
 async function move(delta:number){if(restoring.value)return;record();const target=index+delta;if(target<0||target>=states.length)return;restoring.value=true;index=target;lastTarget=null;inputTarget=null;try{apply(JSON.parse(states[index]!));await nextTick()}finally{restoring.value=false;revision.value++}}
 watch([read,paused],record,{deep:true,flush:'post'})
 return {reset,boundary,input,undo:()=>move(-1),redo:()=>move(1),restoring,canUndo:computed(()=>{revision.value;return index>0}),canRedo:computed(()=>{revision.value;return index>=0&&index<states.length-1})}
}
