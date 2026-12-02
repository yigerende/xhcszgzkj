// Match Vite's relative .ts resolution when executing tests with Node's native type stripping.
import {registerHooks} from 'node:module'
import {existsSync} from 'node:fs'
registerHooks({resolve(specifier,context,nextResolve){
  if(specifier.startsWith('.')&&context.parentURL&&!/\.[cm]?[jt]sx?$/.test(specifier)){
    const candidate=new URL(specifier+'.ts',context.parentURL)
    if(existsSync(candidate))return nextResolve(candidate.href,context)
  }
  return nextResolve(specifier,context)
}})
