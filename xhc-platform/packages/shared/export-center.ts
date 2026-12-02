import {shallowRef} from 'vue'
export const exportContext=shallowRef<{name:string;specification:Record<string,unknown>}|null>(null)
export function openExport(name:string,specification:Record<string,unknown>){exportContext.value={name,specification:JSON.parse(JSON.stringify(specification))}}
