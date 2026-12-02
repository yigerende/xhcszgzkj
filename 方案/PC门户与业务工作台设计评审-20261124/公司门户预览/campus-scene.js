/* The landscape is painted once per resize. Only the three turbine rotors animate. */
(() => {
  const scene = document.querySelector('.landscape');
  const canvas = scene.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const width = 1600, height = 280;
  const turbines = [[1000,91,44],[1108,63,65],[906,139,26]];
  function gradient(x,y,X,Y,stops) {
    const g=ctx.createLinearGradient(x,y,X,Y);
    stops.forEach(([pos,color])=>g.addColorStop(pos,color));
    return g;
  }
  function polygon(points, fill, stroke) {
    ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
    ctx.closePath();ctx.fillStyle=fill;ctx.fill();
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=.8;ctx.stroke()}
  }
  function line(x,y,X,Y,color,w=1) {
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);ctx.strokeStyle=color;ctx.lineWidth=w;ctx.stroke();
  }
  function hill(y,amplitude,phase,color) {
    const pts=[[0,height]];
    for(let x=0;x<=width;x+=8)pts.push([x,y+amplitude*(Math.sin(x/124+phase)*.6+Math.cos(x/42+phase)*.2+Math.sin(x/249)*.5)]);
    polygon([...pts,[width,height]],color);
  }
  function tower(x,base,w,h,depth,shade){
    const top=base-h,dy=depth*.55;
    polygon([[x,top],[x+w,top],[x+w,base],[x,base]],gradient(x,top,x+w,base,[[0,'#f7fdff'],[.3,shade],[.85,'#6d9ab8'],[1,'#c6e0ea']]));
    polygon([[x+w,top],[x+w+depth,top-dy],[x+w+depth,base-dy],[x+w,base]],gradient(x+w,0,x+w+depth,0,[[0,'#5684a5'],[.7,'#a4cbde'],[1,'#e6f7fb']]));
    polygon([[x,top],[x+depth,top-dy],[x+w+depth,top-dy],[x+w,top]],'#effaff');
    for(let k=3;k<w;k+=5)line(x+k,top,x+k,base,'#f1fbff80',1.4);
    for(let k=5;k<h;k+=7)line(x,top+k,x+w,top+k,'#f4fcff88',1.3);
  }
  function draw(){
    const ratio=Math.min(devicePixelRatio||1,2);
    canvas.width=Math.round(scene.clientWidth*ratio);canvas.height=Math.round(scene.clientHeight*ratio);
    ctx.setTransform(canvas.width/width,0,0,canvas.height/height,0,0);
    ctx.fillStyle=gradient(120,250,1250,-350,[[0,'#edf7ff'],[.39,'#d6edfc'],[.73,'#a9d9f6'],[1,'#7cbef0']]);ctx.fillRect(0,0,width,height);
    let seed=38615;const random=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
    for(const [x,y,scale] of [[170,60,.8],[587,45,.75],[869,73,.5],[1110,32,.8],[1360,63,1],[1510,16,.7]]){
      for(let i=0;i<34;i++){const cx=x+random()*135*scale,cy=y+random()*15,rad=(10+random()*22)*scale;const g=ctx.createRadialGradient(cx,cy,1,cx,cy,rad);g.addColorStop(0,'#ffffffaa');g.addColorStop(.6,'#ffffff68');g.addColorStop(1,'#ffffff00');ctx.fillStyle=g;ctx.fillRect(cx-rad,cy-rad,rad*2,rad*2)}
    }
    hill(211,19,1,'#b9d5e6');hill(225,15,5,'#c2dce8');
    for(let i=0;i<35;i++){const x=1030+i*18+random()*8;tower(x,234,9+random()*16,15+random()*55,5,'#c3e2ed')}
    for(const t of [[1195,235,25,96,10],[1241,230,23,127,10],[1283,234,17,106,7],[1317,230,32,151,11],[1362,235,28,125,12],[1410,235,22,173,9],[1467,228,25,102,12]])tower(...t,'#9cc6e5');
    hill(244,9,2,'#a4c6bd');hill(262,15,4,'#b9d5ce');
    for(const [x,y,r] of turbines)polygon([[x-1.7,y],[x+2,y],[x+3.6,244],[x-3.7,244]],gradient(x-3,0,x+4,0,[[0,'#85a6ba'],[.4,'#f4fcff'],[.7,'#fff'],[1,'#a6becc']]));
    // Foreground photovoltaic modules, spaced in three perspective rows.
    for(let row=0;row<3;row++)for(let col=0;col<6;col++){
      const x=889-row*33+col*49,y=244+row*13-col*1.25;
      const a=[x+14,y],b=[x+56,y-1],c=[x+45,y+10],d=[x,y+11];
      polygon([a,b,c,d],gradient(x,y,x+37,y+13,[[0,'#a9defb'],[.5,'#4f89b7'],[1,'#265e8c']]),'#d3edfa');
      for(let z=1;z<4;z++){const t=z/4;line(a[0]+42*t,a[1]-t,d[0]+45*t,d[1]-t,'#b7d9eb',.75)}
      line((a[0]+d[0])/2,(a[1]+d[1])/2,(b[0]+c[0])/2,(b[1]+c[1])/2,'#b6d9ea',.65);
    }
    // Low-rise energy laboratory and glazing.
    tower(1260,277,180,49,52,'#eef7fa');
    polygon([[1260,228],[1312,200],[1495,200],[1440,229]],'#f6fbff');
    ctx.fillStyle='#c7deec';ctx.fillRect(1260,229,181,4);
    for(let i=0;i<15;i++){ctx.fillStyle=i%3?'#96b4c4':'#bed8e4';ctx.fillRect(1268+i*11,241,7,17)}
    for(let i=0;i<64;i++){
      const x=1468+random()*166,y=209+random()*70,r=6+random()*19;
      ctx.fillStyle='#729188';ctx.fillRect(x-1,y+2,2,r*1.3);
      const g=ctx.createRadialGradient(x-r*.38,y-r*.48,0,x,y,r);
      g.addColorStop(0,'#add083');g.addColorStop(.5,'#71a46a');g.addColorStop(1,'#477c66');ctx.fillStyle=g;
      ctx.fillStyle=g;
      for(let j=0;j<19;j++){
        const angle=random()*Math.PI*2,ring=Math.sqrt(random())*r*.77;
        const cx=x+Math.cos(angle)*ring,cy=y+Math.sin(angle)*ring;
        ctx.beginPath();ctx.arc(cx,cy,r*(.20+random()*.22),0,Math.PI*2);ctx.fill();
      }
      for(let j=0;j<26;j++){
        const xx=x+(random()-.55)*r*1.6,yy=y+(random()-.63)*r;
        if((xx-x)**2+(yy-y)**2<r*r*.65){ctx.fillStyle=random()>.45?'#c1d99773':'#52826466';ctx.fillRect(xx,yy,1.8,1.1)}
      }
    }
    const haze=gradient(0,0,1100,0,[[0,'#eef7ffdd'],[.64,'#e9f5fead'],[1,'#e9f5fe00']]);ctx.fillStyle=haze;ctx.fillRect(0,0,width,height);
  }
  for(const [i,[x,y,r]] of turbines.entries()){
    const rotor=document.createElement('i');rotor.className='rotor';rotor.style.cssText='left:'+x/16+'%;top:'+y/2.8+'%;width:'+r/8+'%;height:'+r/1.4+'%;--speed:'+(22+i*5)+'s;--delay:'+(-7*i)+'s';
    rotor.innerHTML='<span><b></b><b></b><b></b></span>';scene.append(rotor);
  }
  new ResizeObserver(draw).observe(scene);draw();
})();