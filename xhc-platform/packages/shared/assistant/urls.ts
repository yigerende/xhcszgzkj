import {systemUrl} from '../system-addresses'
type Client='assistant'|'assistant-mobile'|'portal'|'mobile'
/** Addresses are configured in base settings; credentials and permissions remain at the destination. */
export function clientUrl(client:Client):string {
 return systemUrl(({assistant:'agent_pc','assistant-mobile':'agent_mobile',portal:'pc',mobile:'mobile'} as const)[client])
}
