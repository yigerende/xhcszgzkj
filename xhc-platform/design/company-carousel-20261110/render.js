import * as THREE from 'three';
// Original, deterministic 3D artwork. No customer product, performance claim,
// third-party brand, screenshot or real business data appears in these scenes.
const variant=Number(new URLSearchParams(location.search).get('scene')||1);
const scene=new THREE.Scene(),lightScene=variant===2;
scene.background=new THREE.Color(lightScene?'#d8e3ef':'#071322');
scene.fog=new THREE.Fog(scene.background,22,65);
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setSize(2400,960);renderer.setPixelRatio(1);renderer.shadowMap.enabled=true;
renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.toneMapping=THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure=lightScene?.85:1.15;document.body.append(renderer.domElement);
const camera=new THREE.PerspectiveCamera(35,2.5,.1,150);
camera.position.set(12,12.8,18);camera.lookAt(-.7,0,0);
scene.add(new THREE.HemisphereLight(lightScene?0xf8fcff:0x9fcfff,lightScene?0x9dacc0:0x08162e,2.2));
function light(color,power,pos){const l=new THREE.DirectionalLight(color,power);l.position.set(...pos);scene.add(l);return l}
const key=light(0xe5f2ff,4,[3,16,5]);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.camera.left=-18;key.shadow.camera.right=18;key.shadow.camera.top=18;key.shadow.camera.bottom=-18;key.shadow.bias=-.0005;key.shadow.normalBias=.05;
light(lightScene?0xffffff:0x1e88ff,4,[-8,8,-7]);light(0x72d9ff,3,[12,4,3]);
const envScene=new THREE.Scene();envScene.background=new THREE.Color('#a6c1dc');
for(const [x,y,z] of [[0,5,0],[-5,1,0],[4,2,3]]){const m=new THREE.Mesh(new THREE.PlaneGeometry(5,5),new THREE.MeshBasicMaterial({color:0xffffff}));m.position.set(x,y,z);m.lookAt(0,0,0);envScene.add(m)}
const pmrem=new THREE.PMREMGenerator(renderer);scene.environment=pmrem.fromScene(envScene,.08).texture;
function material(color,metal=.3,rough=.28){return new THREE.MeshStandardMaterial({color,metalness:metal,roughness:rough})}
const floor=new THREE.Mesh(new THREE.PlaneGeometry(160,160),material(lightScene?0xd6e1ed:0x081525,.35,.45));floor.rotation.x=-Math.PI/2;floor.position.y=-.1;floor.receiveShadow=true;scene.add(floor);
function rounded(w,h,d,r=.1){const s=new THREE.Shape(),x=-w/2,y=-d/2;
 s.moveTo(x+r,y);s.lineTo(x+w-r,y);s.quadraticCurveTo(x+w,y,x+w,y+r);s.lineTo(x+w,y+d-r);s.quadraticCurveTo(x+w,y+d,x+w-r,y+d);s.lineTo(x+r,y+d);s.quadraticCurveTo(x,y+d,x,y+d-r);s.lineTo(x,y+r);s.quadraticCurveTo(x,y,x+r,y);
 const g=new THREE.ExtrudeGeometry(s,{depth:h,bevelEnabled:true,bevelSegments:3,steps:1,bevelSize:Math.min(r/2,.045),bevelThickness:.025,curveSegments:10});g.rotateX(-Math.PI/2);return g}
function box(parent,x,y,z,w,h,d,color,r=.08){const m=new THREE.Mesh(rounded(w,h,d,r),material(color));m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m}
function line(parent,points,color=0x379ef6,width=.018){const curve=new THREE.CatmullRomCurve3(points.map(p=>new THREE.Vector3(...p)),false,'catmullrom',0);const m=new THREE.Mesh(new THREE.TubeGeometry(curve,Math.max(8,points.length*8),width,5,false),new THREE.MeshBasicMaterial({color}));parent.add(m);return m}
function glow(x,y,z,color=0x31aaff,size=1){const c=document.createElement('canvas');c.width=c.height=64;const ctx=c.getContext('2d'),g=ctx.createRadialGradient(32,32,0,32,32,32);g.addColorStop(0,'rgba(255,255,255,.9)');g.addColorStop(.12,'rgba(70,170,255,.65)');g.addColorStop(1,'rgba(30,100,255,0)');ctx.fillStyle=g;ctx.fillRect(0,0,64,64);const tex=new THREE.CanvasTexture(c),s=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,color,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}));s.position.set(x,y,z);s.scale.set(size,size,size);scene.add(s)}
function label(parent,text,x,y,z,size=.4,color='#c7e7ff'){
 const c=document.createElement('canvas');c.width=1024;c.height=256;const ctx=c.getContext('2d');ctx.font='600 100px Arial';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=color;ctx.fillText(text,512,128);
 const t=new THREE.CanvasTexture(c),m=new THREE.Mesh(new THREE.PlaneGeometry(size*4,size),new THREE.MeshBasicMaterial({map:t,transparent:true,depthWrite:false}));m.rotation.x=-Math.PI/2;m.position.set(x,y,z);parent.add(m)}
function logo(parent,x,y,z,size=1,color=0x80c6ff){for(const pts of [[[5,6],[14,6],[22,18],[14,30],[5,30],[13,18]],[[23,6],[31,6],[23,18],[31,30],[23,30],[15,18]]]){const s=new THREE.Shape();pts.forEach(([px,pz],i)=>{const p=[(px-18)/36*size,(18-pz)/36*size];i?s.lineTo(...p):s.moveTo(...p)});s.closePath();const g=new THREE.ExtrudeGeometry(s,{depth:.012,bevelEnabled:false});g.rotateX(-Math.PI/2);const m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({color}));m.position.set(x,y,z);parent.add(m)}}
function chip(parent,x,z,scale=1,brand=true){const g=new THREE.Group();g.position.set(x,0,z);g.scale.setScalar(scale);parent.add(g);
 box(g,0,.02,0,4.5,.12,4.5,lightScene?0xeaf3ff:0x0d243c,.18);
 box(g,0,.2,0,3.85,.16,3.85,0x2994e8,.16);box(g,0,.4,0,3.45,.15,3.45,0x182636,.15);box(g,0,.58,0,3.15,.32,3.15,lightScene?0x387bd3:0x142b45,.15);box(g,0,.91,0,2.96,.035,2.96,lightScene?0x629ee4:0x1d354f,.13);
 for(let i=0;i<13;i++){const p=-1.42+i*.235;for(const sign of [-1,1]){box(g,p,.35,sign*1.94,.1,.07,.45,0xb9cbdc,.015);box(g,sign*1.94,.35,p,.45,.07,.1,0xb9cbdc,.015)}}
 if(brand){logo(g,0,.97,-.1,1.85);label(g,'XINHUACHAO',0,.98,.95,.18)}
 for(const sign of [-1,1])line(g,[[sign*1.8,.42,-1.8],[sign*1.8,.42,1.8]],0x47b9ff,.018);return g}
let seed=391;function rand(){seed=(seed*1664525+1013904223)>>>0;return seed/4294967296}
function circuitry(centerX=4,centerZ=0,spread=1){for(let i=0;i<22;i++){const z=(i-11)*.22,extent=6+rand()*6;for(const sign of [-1,1]){const pts=[[centerX+sign*2.25*spread,.045,centerZ+z],[centerX+sign*(3+rand()),.045,centerZ+z],[centerX+sign*(4+rand()),.045,centerZ+z+(i-11)*.27],[centerX+sign*extent,.045,centerZ+z+(i-11)*.27]];line(scene,pts,i%5===0?0x59c7ff:lightScene?0x7ba3c8:0x164169,i%5===0?.022:.012);if(i%5===0)glow(...pts[2],0x459fff,.7)}}}
function pad(x,z,w=3,d=3){box(scene,x,0,z,w,.16,d,lightScene?0xecf2fa:0x122d49,.22);box(scene,x,.18,z,w*.92,.06,d*.92,lightScene?0xc1d7ef:0x214869,.17)}
if(variant===1){chip(scene,4.1,.2,1.25);circuitry(4.1,.2,1.25);
 for(let i=0;i<100;i++){let x=-5+rand()*19,z=-13+rand()*23;if(Math.abs(x-4)<3.8&&Math.abs(z)<3.5)continue;box(scene,x,0,z,.18+rand()*.45,.09+rand()*.15,.16+rand()*.5,rand()>.5?0x172b42:0x22384c,.025)}
 glow(4,1.4,.1,0x89dcff,5);glow(7,.3,-4,0x43acff,3);
}else if(variant===2){camera.position.set(13,15,20);camera.lookAt(-.7,0,0);chip(scene,3.5,0,.7);circuitry(3.5,0,.7);
 // Generic charging adapter, phone, desktop supply and LED application modules.
 pad(7.5,-3.6,3.2,3);box(scene,7.5,.25,-3.6,1.5,1.45,1.5,0xf6f8fd,.28);box(scene,7.5,1.73,-3.6,.75,.04,.26,0x1c3650,.1);box(scene,7.5,1.78,-3.6,.5,.012,.13,0x4e9ce6,.05);label(scene,'USB-C',7.5,.27,-2.55,.24,'#406aa1');
 pad(8,1.4,3.6,4.6);const phone=box(scene,8,.27,1.4,1.9,.15,3.5,0x294364,.23);box(scene,8,.45,1.4,1.7,.02,3.25,0x3286da,.18);logo(scene,8,.49,1.4,1.05,0xe7f8ff);
 pad(3.2,4.3,3.5,2.7);box(scene,3.2,.28,4.3,2.4,.6,1.65,0xf8faff,.2);for(let j=0;j<6;j++)box(scene,2.4+j*.29,.91,4.3,.08,.025,.9,0x87a7c6,.01);label(scene,'POWER',3.2,.31,5.3,.2,'#406aa1');
 pad(1,-4.8,3.3,2.8);const bulb=new THREE.Mesh(new THREE.SphereGeometry(.6,32,24),material(0xf6fbff,.05,.18));bulb.position.set(1,1.1,-4.8);bulb.castShadow=true;scene.add(bulb);box(scene,1,.3,-4.8,.7,.3,.7,0xb2c8dc,.14);label(scene,'LIGHTING',1,.27,-3.8,.2,'#406aa1');
}else if(variant===3){chip(scene,3.6,.7,.85);circuitry(3.6,.7,.85);
 for(let i=0;i<3;i++){const x=1.7+i*3.2,z=-3.5+(i%2)*.3;pad(x,z,2.7,3.1);const g=new THREE.Group();g.position.set(x,.25,z);g.rotation.x=-.28;scene.add(g);box(g,0,0,0,2.15,1.9,.16,0x173e61,.13);box(g,0,.12,.1,1.94,1.58,.07,0x275984,.08);for(let j=0;j<4;j++){const pts=[];for(let k=0;k<30;k++)pts.push([-.8+k*.055,.55+j*.25+Math.sin(k*.6+j)*.09,.18]);line(g,pts,j===0?0x63d8cf:0x6aace4,.012)}label(scene,['DESIGN','VERIFY','DELIVER'][i],x,.28,z+1.2,.22)}
 pad(7.5,3.8,3.1,2.5);chip(scene,7.5,3.8,.38,false);label(scene,'COLLABORATION',7.5,.26,4.8,.18);glow(3.6,1,.7,0x53c8ff,3.2);
}else{chip(scene,4.2,0,.76);circuitry(4.2,0,.76);
 for(const [x,z,h] of [[1,4.4,1.2],[6.1,4.5,.9],[9,0,1.8],[6.8,-4.2,1.25],[1.7,-4.7,.8]]){pad(x,z,2.65,2.6);for(let i=0;i<3;i++){box(scene,x,.26+i*.3,z,1.65,.16,1.5,0x1d537c,.12);line(scene,[[x-.68,.45+i*.3,z+.74],[x+.68,.45+i*.3,z+.74]],0x6ac9fa,.015)}const top=box(scene,x,1.2,z,1.55,h*.35,1.4,0x2d76a7,.12);logo(scene,x,1.23+h*.35,z,.8,0xb2e8ff);glow(x,1.3,z,0x4bcaff,1);line(scene,[[4.2,.09,0],[x,.09,0],[x,.09,z]],0x66c4fa,.025)}
}
// A transparent vignette keeps composition readable without baking any copy.
renderer.render(scene,camera);window.__sceneReady=true;
