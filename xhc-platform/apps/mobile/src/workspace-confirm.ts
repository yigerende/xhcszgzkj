import {showConfirmDialog} from 'vant'
export async function confirmWorkspace(message:string){try{await showConfirmDialog({title:'操作确认',message});return true}catch{return false}}
