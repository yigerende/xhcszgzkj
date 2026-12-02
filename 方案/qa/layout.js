(() => {
 const q=s=>document.querySelector(s);
 const rect=s=>{const r=q(s).getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y),width:Math.round(r.width),height:Math.round(r.height)};};
 return {viewport:{width:innerWidth,height:innerHeight},documentWidth:document.documentElement.scrollWidth,noHorizontalOverflow:document.documentElement.scrollWidth<=innerWidth,product:rect('#product-stage'),phone:rect('.phone-device'),visibleFocusExit:!q('#mobile-presentation').hidden&&getComputedStyle(q('.mobile-focus-exit')).display!=='none',bodyClass:document.body.className};
})()
