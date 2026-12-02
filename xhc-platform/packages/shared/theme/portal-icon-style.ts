import type {InjectionKey, Ref} from 'vue'

export const softPortalIcons: InjectionKey<Readonly<Ref<boolean>>> = Symbol('softPortalIcons')

// Ink and halo stay paired by business symbol, including when widgets change position.
const inks:Record<string,string>={}
for(const [ink,names] of [
 ['#087eea','trendUp growth kanban clipboardCheck clipboard form ledger contract check calendar table'],
 ['#009dbb','wallet creditCard bank receipt truck cart customer handshake'],
 ['#eaa207','package warehouse box archive coin coins sun'],
 ['#e78140','boxes clock attendance bell shield'],
 ['#8554d7','award badge flask chip testTube target goal flag'],
 ['#188cb0','users organization addressBook briefcase building network'],
 ['#bd882b','folder folderOpen file bookOpen']
]){
 for(const name of names.split(' '))inks[name]=ink
}
export function portalIconInk(name:string){return inks[name]||'#2584d6'}

// Compact solid silhouettes with negative-space details for the most-used dashboard metrics.
export const solidGlyphs:Record<string,string>={
 growth:'<path d="M3 4h18v14H3z" fill="currentColor"/><path d="M2.5 3.5h19M8 21h8m-4-3v3" stroke="currentColor" stroke-width="2.1"/><path d="m6 13.5 4-4 3 2.4 4.8-5" fill="none" stroke="white" stroke-width="1.8"/>',
 wallet:'<path d="M3 7V5.8c0-1.1.7-2 1.8-2.2l12-2 .6 3.6H20v2z" fill="currentColor" opacity=".62"/><rect x="2" y="6" width="20" height="15" rx="3" fill="currentColor"/><path d="M22 10.2h-6a3.1 3.1 0 0 0 0 6.2h6" fill="white" opacity=".94"/><circle cx="16.4" cy="13.3" r="1.15" fill="currentColor"/>',
 package:'<path d="m12 1.4 10 5.3v10.6l-10 5.4-10-5.4V6.7z" fill="currentColor"/><path d="m3 7.3 9 4.8 9-4.8M12 12v9M7.3 4.8l9.3 5v3.5" stroke="white" stroke-width="1.45" fill="none"/>',
 clock:'<circle cx="12" cy="12" r="9.8" fill="currentColor"/><path d="M12 5.8v6.6l4.4 2.3" stroke="white" stroke-width="2" fill="none"/>',
 award:'<path d="m6.8 13.6-2 9 5-2.3 2.3 2.4 1.5-8.8zm5.8.6 2.3 8.6 2-2.5 4.8 1.5-3.4-9z" fill="currentColor" opacity=".68"/><circle cx="12" cy="9" r="7.8" fill="currentColor"/><path d="m12 4.4 1.35 2.8 3.1.5-2.25 2.15.5 3.05-2.7-1.46-2.75 1.46.52-3.05L7.5 7.7l3.1-.5z" fill="white"/>',
 users:'<circle cx="9" cy="7.1" r="4.1" fill="currentColor"/><path d="M1.6 20v-1.8a7.4 7.4 0 0 1 14.8 0V20z" fill="currentColor"/><g fill="currentColor" opacity=".62"><circle cx="17.1" cy="8" r="3.1"/><path d="M17.8 19.8v-1.6a8.9 8.9 0 0 0-2.5-6.2c4.2-.8 7.3 2.1 7.3 5.6v2.2z"/></g>',
 sun:'<circle cx="12" cy="12" r="5" fill="currentColor"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2" fill="none" stroke="currentColor" stroke-width="2"/>',
 info:'<circle cx="12" cy="12" r="10" fill="currentColor"/><circle cx="12" cy="7.1" r="1.45" fill="white"/><path d="M12 11v6" stroke="white" stroke-width="2.3"/>'
}
