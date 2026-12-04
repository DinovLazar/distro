// storybook brushes
const W=innerWidth,H=innerHeight,S=W/3840;
const cv=document.getElementById('c'); cv.width=W; cv.height=H; const g=cv.getContext('2d');
let seed=+(new URLSearchParams(location.search).get('seed')||17);
const rnd=()=>{seed=(seed*16807)%2147483647;return (seed-1)/2147483646;};
const rr=(a,b)=>a+(b-a)*rnd();
const perm=[...Array(1024)].map(()=>rnd());
const vn=x=>{const i=Math.floor(x),f=x-i,u=f*f*(3-2*f);return perm[i&1023]*(1-u)+perm[(i+1)&1023]*u;};
const fbm=(x,o=4)=>{let s=0,a=0.5,f=1;for(let i=0;i<o;i++){s+=a*vn(x*f+i*31.7);a*=0.5;f*=2.03;}return s;};
const hex=h=>[parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)];
const mix=(a,b,t)=>{a=typeof a==='string'?hex(a):a;b=typeof b==='string'?hex(b):b;return a.map((v,i)=>v+(b[i]-v)*t);};
const rgb=(c,al=1)=>{c=typeof c==='string'?hex(c):c;return `rgba(${c.map(v=>Math.round(Math.max(0,Math.min(255,v)))).join(',')},${al})`;};
const INK='#2b2420';
const P=(x,y)=>[x*S,y*S]; // design coords are 3840x2160
function catmull(pts,closed=true,n=6){const out=[];const L=pts.length;const get=i=>closed?pts[(i+L)%L]:pts[Math.max(0,Math.min(L-1,i))];
  const lim=closed?L:L-1; for(let i=0;i<lim;i++){const p0=get(i-1),p1=get(i),p2=get(i+1),p3=get(i+2);
  for(let k=0;k<n;k++){const t=k/n,t2=t*t,t3=t2*t;out.push([0,1].map(j=>0.5*((2*p1[j])+(-p0[j]+p2[j])*t+(2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t2+(-p0[j]+3*p1[j]-3*p2[j]+p3[j])*t3)));}}
  if(!closed) out.push(pts[L-1]); return out;}
function pathOf(pts,closed=true){const p=new Path2D(); p.moveTo(pts[0][0]*S,pts[0][1]*S); for(const q of pts) p.lineTo(q[0]*S,q[1]*S); if(closed)p.closePath(); return p;}
// variable-width wobbly ink line
function ink(pts,w=5,closed=true,col=INK,al=0.92){
  const q=closed?pts.concat([pts[0]]):pts; const ph=rnd()*100;
  g.strokeStyle=rgb(col,al); g.lineCap='round'; g.lineJoin='round';
  let acc=0;
  for(let i=1;i<q.length;i++){const a=q[i-1],b=q[i]; const d=Math.hypot(b[0]-a[0],b[1]-a[1]); acc+=d;
    const lw=w*(0.55+0.75*fbm(acc/140+ph)); g.lineWidth=lw*S; g.beginPath(); g.moveTo(a[0]*S,a[1]*S); g.lineTo(b[0]*S,b[1]*S); g.stroke();}
}
// textured fill: base fill + dabs (shade at bottom-right, light at top-left) inside clip
function texFill(pts,base,opt={}){
  const p=pathOf(pts); g.fillStyle=rgb(base); g.fill(p);
  const xs=pts.map(a=>a[0]),ys=pts.map(a=>a[1]); const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  const w=x1-x0,h=y1-y0; const dark=opt.dark||mix(base,'#1f2a1c',0.35), light=opt.light||mix(base,'#fff8e0',0.3);
  g.save(); g.clip(p);
  if(opt.grad!==false){let lg=g.createLinearGradient(x0*S,y0*S,x1*S*0.3+x0*S*0.7,y1*S); lg.addColorStop(0,rgb(light,0.35)); lg.addColorStop(0.5,rgb(base,0)); lg.addColorStop(1,rgb(dark,0.35)); g.fillStyle=lg; g.fillRect(x0*S,y0*S,w*S,h*S);}
  const n=opt.dabs??Math.min(900,Math.max(12,(w*h)/(opt.dabArea||2600)));
  const ds=opt.dabSize||[10,34];
  for(let i=0;i<n;i++){const x=x0+rnd()*w,y=y0+rnd()*h; const ty=(y-y0)/h, tx=(x-x0)/w; const shade=ty*0.7+tx*0.3+ (rnd()-0.5)*0.5;
    const r=rr(...ds); const c=shade>0.62?dark:(shade<0.32?light:null); if(!c) continue;
    g.fillStyle=rgb(c,rr(opt.dabAlpha?opt.dabAlpha[0]:0.3,opt.dabAlpha?opt.dabAlpha[1]:0.6)); g.beginPath(); g.ellipse(x*S,y*S,r*S,r*rr(0.55,0.9)*S,rnd()*3,0,7); g.fill();}
  if(opt.hatch){g.strokeStyle=rgb(opt.hatch.col||dark,0.45); g.lineWidth=(opt.hatch.w||2.5)*S; for(let i=0;i<opt.hatch.n;i++){const x=x0+rnd()*w,y=y0+h*(0.45+0.55*rnd()); const l=rr(20,60); g.beginPath(); g.moveTo(x*S,y*S); g.lineTo((x+l*0.3)*S,(y-l)*S); g.stroke();}}
  g.restore();
  if(opt.ink!==false) ink(pts,opt.inkW||5);
}
// scalloped blob for foliage clumps / clouds
function blob(cx,cy,rx,ry,bumps=9,depth=0.14,rot=0){const pts=[];const ph=rnd()*6;const n=bumps*10;
  for(let i=0;i<n;i++){const t=i/n*Math.PI*2; const b=Math.pow(Math.abs(Math.sin(t*bumps/2+ph)),0.6); const r=1-depth+depth*b+0.04*(rnd()-0.5);
    const x=Math.cos(t)*rx*r, y=Math.sin(t)*ry*r; pts.push([cx+x*Math.cos(rot)-y*Math.sin(rot), cy+x*Math.sin(rot)+y*Math.cos(rot)]);}
  return pts;}
// canopy: cluster of clumps, back to front
function canopy(cx,cy,R,cols,opt={}){
  const k=opt.k||7; const cl=[];
  for(let i=0;i<k;i++){const a=rnd()*Math.PI*2, d=Math.sqrt(rnd())*R*0.55; cl.push([cx+Math.cos(a)*d*1.2, cy+Math.sin(a)*d*0.7, R*rr(0.45,0.7)]);}
  cl.sort((a,b)=>a[1]-b[1]);
  cl.forEach(([x,y,r],i)=>{const c=mix(cols[0],cols[1],Math.min(1,(y-cy+R)/(2*R))); texFill(blob(x,y,r,r*rr(0.75,0.95),Math.round(rr(7,11)),0.16), c,{dabSize:[r*0.06,r*0.16],dabArea:r*r*0.012,inkW:opt.inkW||4.5});});
}
// tree trunk: polygon from a spine with width
function trunk(spine,w0,w1,col,grain=true){
  const L=[],R=[]; const n=spine.length;
  for(let i=0;i<n;i++){const a=spine[Math.max(0,i-1)],b=spine[Math.min(n-1,i+1)]; let dx=b[0]-a[0],dy=b[1]-a[1]; const l=Math.hypot(dx,dy)||1; dx/=l;dy/=l;
    const t=i/(n-1); const w=(w0+(w1-w0)*t)*(1+0.08*(rnd()-0.5)); L.push([spine[i][0]-dy*w,spine[i][1]+dx*w]); R.push([spine[i][0]+dy*w,spine[i][1]-dx*w]);}
  const poly=L.concat(R.reverse());
  texFill(poly,col,{grad:true,dabs:0,inkW:6});
  if(grain){g.save(); g.clip(pathOf(poly));
    for(let k=0;k<7;k++){const off=rr(-0.8,0.8); const pts=spine.map((p,i)=>{const t=i/(n-1); const w=w0+(w1-w0)*t; const a=spine[Math.max(0,i-1)],b=spine[Math.min(n-1,i+1)]; let dx=b[0]-a[0],dy=b[1]-a[1]; const l=Math.hypot(dx,dy)||1; return [p[0]-dy/l*w*off+6*Math.sin(i*0.7+k), p[1]+dx/l*w*off];});
      const s0=Math.floor(rnd()*n*0.5), s1=Math.min(n,s0+Math.floor(rr(0.3,0.7)*n)); ink(pts.slice(s0,s1),rr(2,3.5),false,mix(col,'#2a1a12',0.55),0.8);}
    // knot
    const ki=Math.floor(n*rr(0.3,0.6)); const kp=spine[ki]; const kw=(w0+(w1-w0)*ki/(n-1))*0.35; ink(blob(kp[0],kp[1],kw,kw*1.6,5,0.05),3,true,mix(col,'#2a1a12',0.6));
    g.restore();}
  return poly;
}
function pine(x,yb,h,col,inkW=3.5){const w=h*0.28; const pts=[]; const tiers=5;
  pts.push([x,yb-h]); for(let i=1;i<=tiers;i++){const t=i/tiers; const yy=yb-h+h*t*0.92; const ww=w*t; pts.push([x+ww,yy]); if(i<tiers) pts.push([x+ww*0.45,yy-h*0.02]);}
  const R=pts.slice(1); const Lp=R.map(([a,b])=>[2*x-a,b]).reverse(); const poly=[pts[0],...R,[x+w*0.12,yb],[x-w*0.12,yb],...Lp];
  texFill(poly,col,{dabSize:[h*0.02,h*0.05],dabArea:h*h*0.004,inkW});}
function grassTufts(x0,x1,yf,n,col,h=[30,70]){g.lineCap='round';for(let i=0;i<n;i++){const x=rr(x0,x1),y=yf(x); const hh=rr(...h); const lean=rr(-0.5,0.5);
  g.strokeStyle=rgb(INK,0.85); g.lineWidth=5*S; const q=[[x,y],[x+lean*hh*0.5,y-hh*0.6],[x+lean*hh,y-hh]];
  g.beginPath(); g.moveTo(q[0][0]*S,q[0][1]*S); g.quadraticCurveTo(q[1][0]*S,q[1][1]*S,q[2][0]*S,q[2][1]*S); g.stroke();
  g.strokeStyle=rgb(col); g.lineWidth=2.5*S; g.stroke();}}
function grain(amt=10){const id=g.getImageData(0,0,W,H),d=id.data; for(let i=0;i<d.length;i+=4){const n=(Math.random()-0.5)*amt; d[i]+=n; d[i+1]+=n; d[i+2]+=n;} g.putImageData(id,0,0);}
function paper(){ // subtle paper texture blotches
  g.save(); g.globalCompositeOperation='multiply'; g.filter=`blur(${30*S}px)`; for(let i=0;i<60;i++){g.fillStyle=`rgba(${200+rnd()*40},${190+rnd()*40},${170+rnd()*40},0.08)`; g.beginPath(); g.arc(rnd()*W,rnd()*H,rr(100,400)*S,0,7); g.fill();} g.restore();}
