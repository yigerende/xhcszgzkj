import {ElMessageBox} from 'element-plus'
export async function confirmWorkspace(message:string){try{await ElMessageBox.confirm(message,'操作确认',{confirmButtonText:'确定',cancelButtonText:'取消'});return true}catch{return false}}
