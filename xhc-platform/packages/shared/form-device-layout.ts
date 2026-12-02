import type {FormPresentation} from './form-presentation'
import type {ModelSchema} from './model-api'

export type FormDevice = 'pc'|'mobile'
export const layoutKeys=['removedFields','dividers','styleTemplate','horizontalPadding','mobileHorizontalPadding','title','description','columns','density','labelPosition','order','groupDisplay','printColumns','printOrientation'] as const
const fieldKeys=['label','help','group','format','width','tone'] as const
export type FormDeviceLayout = Pick<FormPresentation,typeof layoutKeys[number]> & {fields?:Record<string,Pick<NonNullable<FormPresentation['fields']>[string],typeof fieldKeys[number]>>}
const clone=<T,>(value:T):T=>JSON.parse(JSON.stringify(value))

/** Device overrides contain presentation only. Authorization and executable rules stay shared. */
export function devicePresentation(config:FormPresentation,mobile:boolean):FormPresentation {
  if(!mobile||!config.mobileLayout)return config
  const layout=config.mobileLayout,base={...config},fields:NonNullable<FormPresentation['fields']>={}
  for(const key of layoutKeys)delete (base as Record<string,unknown>)[key]
  for(const [key,value] of Object.entries(config.fields||{}))fields[key]=value.mode?{mode:value.mode}:{}
  for(const [key,value] of Object.entries(layout.fields||{}))fields[key]={...fields[key],...value}
  return {...base,...layout,fields}
}
export function snapshotLayout(config:FormPresentation,schema:ModelSchema):FormDeviceLayout {
  const result:FormDeviceLayout={title:'',description:'',columns:schema.columns||2,density:'comfortable',labelPosition:'top',horizontalPadding:32,mobileHorizontalPadding:16,groupDisplay:'sections',order:schema.fields.map(f=>f.key),fields:{}}
  for(const key of layoutKeys)if(config[key]!==undefined)(result as Record<string,unknown>)[key]=clone(config[key])
  result.fields=Object.fromEntries(schema.fields.map(f=>{
    const value=config.fields?.[f.key]||{},out:Record<string,unknown>={label:f.label,width:Math.min(value.width||f.width,result.columns||2),help:f.help||'',group:f.group||'',format:f.format||'default',tone:f.tone||'normal'}
    for(const key of fieldKeys)if(value[key]!==undefined)out[key]=value[key]
    return [f.key,out]
  }))
  // Detail-field presentation is stored under its qualified path. Keep its visual
  // settings while excluding permissions exactly as for main-form fields.
  for(const field of schema.fields)for(const child of field.config?.fields||[]){
    const path=field.key+'.'+child.key,value=config.fields?.[path]
    if(value)result.fields![path]=Object.fromEntries(fieldKeys.filter(key=>value[key]!==undefined).map(key=>[key,clone(value[key])]))
  }
  return result
}
export function replaceDeviceLayout(target:FormPresentation,source:FormPresentation,schema:ModelSchema,device:FormDevice|'both'):FormPresentation {
  let result=clone(target)
  // An explicit PC-only copy freezes the target's current mobile appearance.
  const mobile=snapshotLayout(devicePresentation(target,true),schema)
  if(device==='pc'||device==='both'){
    const layout=snapshotLayout(source,schema)
    for(const key of layoutKeys)delete (result as Record<string,unknown>)[key]
    const fields=clone(layout.fields||{}) as NonNullable<FormPresentation['fields']>
    for(const [key,value] of Object.entries(target.fields||{}))if(value.mode)fields[key]={...fields[key],mode:value.mode}
    result={...result,...layout,fields}
    result.mobileLayout=mobile
  }
  if(device==='mobile'||device==='both')result.mobileLayout=snapshotLayout(devicePresentation(source,true),schema)
  return result
}
