import type {InjectionKey} from 'vue'
// Test documents may edit local data but may never upload/download real files.
export const formSandbox:InjectionKey<boolean>=Symbol('form-sandbox')
