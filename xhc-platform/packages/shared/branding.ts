import {loadSystemAddresses} from './system-addresses'
import {ref} from 'vue'
import {applySystemTheme,installSystemTheme} from './system-theme'
import {api} from './api'
export type BrandMark='AI'|'SPARK_X'|'CHIP'|'MONOGRAM'|'XIN'
export type BrandTheme='OCEAN'|'ROYAL'|'GRAPHITE'
export interface BrandSettings {assistantName:string;assistantMark:BrandMark;assistantTheme:BrandTheme;assistantMotion:boolean;faviconMark:BrandMark;faviconTheme:BrandTheme}
export interface BrandDisplay extends BrandSettings {version:number;systemThemeSuite?:'current'|'clarity'|'operations';assistantImageUrl:string;faviconImageUrl:string}
export const defaultBrand:BrandSettings={assistantName:'芯华超助手',assistantMark:'SPARK_X',assistantTheme:'OCEAN',assistantMotion:true,faviconMark:'MONOGRAM',faviconTheme:'OCEAN'}
export const branding=ref<BrandDisplay>({...defaultBrand,version:1,assistantImageUrl:'',faviconImageUrl:''})
let pending:Promise<void>|undefined,lastLoad=0,installed=false
export function applyBranding(value:BrandDisplay){
 branding.value=value
 applySystemTheme(value.systemThemeSuite)
 let icon=document.querySelector<HTMLLinkElement>('link[rel="icon"]')
 if(!icon){icon=document.createElement('link');icon.rel='icon';document.head.append(icon)}
 icon.removeAttribute('type');icon.href='/api/branding/favicon?v='+value.version
}
export async function reloadBranding(){
 if(pending)return pending
 pending=api<BrandDisplay>('/branding').then(value=>{applyBranding(value);lastLoad=Date.now()}).catch(()=>{/* A cosmetic fetch never blocks login or authorized navigation. */}).finally(()=>pending=undefined)
 return pending
}
export function installBranding(){
 if(installed)return;installed=true;installSystemTheme();void reloadBranding();void loadSystemAddresses()
 // Display-only state; refresh on returning to an app, never poll or cache permissions.
 const refresh=()=>{if(document.visibilityState==='visible'&&Date.now()-lastLoad>15000){void reloadBranding();void loadSystemAddresses(true)}}
 document.addEventListener('visibilitychange',refresh);window.addEventListener('focus',refresh)
}
