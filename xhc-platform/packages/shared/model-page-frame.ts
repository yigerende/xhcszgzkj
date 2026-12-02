/** Presentation only. Every route and domain request still requires current authorization. */
export const embeddedModelPage = window.parent !== window && new URLSearchParams(window.location.search).get('modelPage') === '1'
