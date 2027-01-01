// Shared engine: speaker, captions, fonts, timing. Scenes live in the project's scenes.js.
const get=async f=>(await fetch('/project/'+f)).json();
const [pr,plan,brand,E,W,FACES]=await Promise.all(['project.json','plan.json','brand.json','build/edl.json','build/cap.json','build/faces.json'].map(get));
const {W:VW,H:VH,SW,SH,fps}=pr,N=E.panels.length-1,U=Math.min(VW,VH)/1080,$=i=>document.getElementById(i);
/* easing and helpers */
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),lp=(a,b,k)=>a+(b-a)*k,pg=(t,a,d)=>cl((t-a)/d),eo=k=>1-(1-k)**4,io=k=>k<.5?4*k*k*k:1-(-2*k+2)**3/2,
 bk=k=>k<=0?0:k>=1?1:1+2.4*(k-1)**3+1.4*(k-1)**2,sp1=(t,a,f=2.6,d=7)=>t<a?0:1-Math.exp(-d*(t-a))*Math.cos(2*Math.PI*f*(t-a));
let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const el=e=>{const r=typeof e==='string'?$(e):e;if(!r)throw Error('scenes.js: no element with id "'+e+'"');return r},tr=(e,s)=>{el(e).style.transform=s},op=(e,o)=>{el(e).style.opacity=o};
const clean=s=>s.toLowerCase().replace(/[^\p{L}\p{N}\p{M}]/gu,'');
const word=(p,w,n=0)=>{const h=W.filter(x=>x.p===p&&clean(x.w)===clean(w))[n];if(!h)throw Error(`scenes.js: the word "${w}" (number ${n+1}) is not spoken in panel ${p+1}. Spoken there: ${W.filter(x=>x.p===p).map(x=>x.w).join(' ')}`);return h.s};
/* brand */
const C={accent:'#f5b92e',hot:'#ffc83a',text:'#f8efdc',caption:'#fff8e8',ink:'#1b1410',bg:'#1b0a12',flash:'#ffe7ae',...brand.colors},root=document.documentElement.style;
for(const k in C)root.setProperty('--'+k,C[k]);
const fam={};for(const role of['display','serif']){const f=brand.fonts?.[role];if(f?.files?.length){fam[role]=f.family||'Brand '+role;for(const x of f.files){const a=new FontFace(fam[role],`url(/project/${x.file})`,{weight:String(x.weight||400),style:x.style||'normal'});await a.load().catch(()=>{throw Error('brand font could not be loaded: '+x.file)});document.fonts.add(a)}}}
const display=(fam.display?`"${fam.display}",`:'')+'"Inter Tight","Noto Deva","Noto Gujr",sans-serif',serif=(fam.serif?`"${fam.serif}",`:'')+'Playfair,serif';
root.setProperty('--display',display);root.setProperty('--serif',serif);
await Promise.all([700,800,900].flatMap(w=>[`${w} 9px ${display}`]).concat(`9px ${serif}`,`italic 9px ${serif}`).map(f=>document.fonts.load(f,'Aaअआઅઆ')));
/* stage */
$('st').style.width=VW+'px';$('st').style.height=VH+'px';for(const i of['sp','cut']){$(i).width=VW;$(i).height=VH}
const PW=Math.round(250*U),PH=Math.round(330*U);{const p=$('pip');p.width=PW;p.height=PH;p.style.cssText=`left:${50*U}px;top:${VH*.589}px;width:${PW}px;height:${PH}px;border-radius:${38*U}px;border:${4*U}px solid #fff9;box-shadow:0 24px 50px #0009;display:none`}
const svgbg=(c,f,s,l)=>`url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' width='${VW}' height='${VH}'><filter id='a' x='0' y='0' width='100%' height='100%'><feTurbulence type='fractalNoise' baseFrequency='${f}' numOctaves='5' seed='${s}'/><feDiffuseLighting lighting-color='${c}' surfaceScale='${l}'><feDistantLight azimuth='235' elevation='58'/></feDiffuseLighting></filter><rect width='100%' height='100%' filter='url(#a)'/></svg>`)}")`;
{const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),d=x.createImageData(256,256);for(let i=0;i<d.data.length;i+=4){d.data[i]=d.data[i+1]=d.data[i+2]=rnd()*255;d.data[i+3]=255}x.putImageData(d,0,0);$('grain').style.background=`url(${c.toDataURL()}) 0 0/384px`}seed=7;
/* speaker */
const cache=new Map(),load=u=>{if(!cache.has(u)){cache.set(u,new Promise((r,j)=>{const i=new Image;i.onload=()=>r(i);i.onerror=()=>j(Error('missing image '+u));i.src=u}));if(cache.size>40)cache.delete(cache.keys().next().value)}return cache.get(u)};
const sx=$('sp').getContext('2d'),cx=$('cut').getContext('2d'),px=$('pip').getContext('2d');
/* v: s = scale, x = source x shown at the screen centre, y = screen y of the source top, dx = push sideways, top = card top, join = source y where the cut-out melts back into the plate */
function spk(im,mt,v,mode){const X=VW/2-v.x*v.s+(v.dx||0),w=SW*v.s,h=SH*v.s,card=mode==='card',R=56*U,join=v.y+(v.join??SH*.64)*v.s;
 sx.save();if(card){sx.beginPath();sx.roundRect(0,v.top,VW,VH,[R,R,0,0]);sx.clip()}
 if(v.y>0&&!card)sx.drawImage(im,0,0,SW,3,X,-2,w,v.y+4);sx.drawImage(im,X,v.y,w,h);
 if(!card){const g=sx.createLinearGradient(0,VH*.625,0,VH);g.addColorStop(0,'#0000');g.addColorStop(1,'#000a');sx.fillStyle=g;sx.fillRect(0,0,VW,VH)}sx.restore();
 if(mt){cx.save();cx.beginPath();cx.rect(0,0,VW,card?v.top+2:join);cx.clip();cx.drawImage(mt,X,v.y,w,h);cx.restore();
  if(!card){cx.globalCompositeOperation='destination-out';const g=cx.createLinearGradient(0,join-120*U,0,join);g.addColorStop(0,'#0000');g.addColorStop(1,'#000');cx.fillStyle=g;cx.fillRect(0,join-120*U,VW,121*U);cx.globalCompositeOperation='source-over'}}}
/* automatic framing from the face found in each panel */
const LAY=plan.panels.map((q,p)=>{const m=q.presenter||'none',F=FACES[p],tall=VH>VW,lowest=(tall?.80:.9)*VH;if(!F||m==='none'||m==='pip')return{m,F,cap:m==='pip'&&tall?VH*.589+PH+90*U:(tall?.77:.88)*VH};
 const cover=Math.max(VW/SW,VH/SH),card=m==='card',top=card?VH*.53:0,ch=VH-top,s=card?Math.max(VW/SW,ch/SH,Math.min(VH*.15/F.h,1.6*VW/SW)):Math.max(cover,Math.min(VH*.2/F.h,1.5*cover));
 const x=cl(F.cx,VW/2/s,SW-VW/2/s),y=card?cl(top+VH*.03-Math.max(0,F.top-F.h*.4)*s,VH-SH*s,top):cl(VH*.42-F.cy*s,VH-SH*s,0),chin=y+F.chin*s;
 
 /* captions go under the chin; if there is no room, above the card or above the head */
 const hair=y+(F.top-F.h*.4)*s,under=chin+80*U,room=under<=(card?.89*VH:lowest),cap=room?Math.max(under,(tall?.70:.8)*VH):card?top-85*U:hair>190*U?hair-80*U:lowest;
 return{m,F,s,x,y,top,chin,hair,cap}});
function presenter(f,o={}){const L=LAY[f.p];if(!f.im||L.m==='none')return;if(L.m==='pip')return pip(f,o);const k=(o.zoom||1)*(f.cut%2?1.04:1),s=L.s*k,y=L.chin-(L.F.chin*s);
 const yy=L.m==='card'?y:cl(y,VH-SH*s,0);spk(f.im,f.mt,{s,x:cl(L.x,VW/2/s,SW-VW/2/s),y:yy,top:L.top,join:Math.min(SH,L.F.chin+L.F.h*1.1),...o},L.m)}
/* small corner window on the speaker; x,y in output pixels */
function pip(f,o={}){const F=FACES[f.p],h=Math.min(SH,F.h*(o.room||2.3)),w=h*PW/PH,X=cl(F.cx-w/2,0,Math.max(0,SW-w)),Y=cl(F.cy-h*.46,0,SH-h);$('pip').style.display='block';if(o.x!=null)$('pip').style.left=o.x+'px';if(o.y!=null)$('pip').style.top=o.y+'px';
 px.drawImage(f.im,X,Y,w,h,0,0,PW,PH);tr('pip',`scale(${sp1(f.u,o.at||.1,2,8)})`)}
/* captions: short groups, one word at a time, key words bigger */
const KEY=new Set((plan.keywords||[]).flatMap(k=>k.split(/\s+/)).map(clean)),gr=[],FS=(brand.caption?.size||92)*U;
for(const w of W){if(w.hide||plan.panels[w.p].captions===false)continue;let g=gr.at(-1);const raw=w.w,z=g?.ws.at(-1);if(!g||g.p!==w.p||g.ws.length>=4||g.len+raw.length>17||/[.?!।]$/.test(z.w)||/,$/.test(z.w)&&g.ws.length>1||w.s-z.e>.45){g={p:w.p,ws:[],len:0};gr.push(g)}g.ws.push(w);g.len+=raw.length+1}
gr.forEach(g=>g.a=g.ws[0].s);gr.forEach((g,i)=>{const nx=gr[i+1];g.b=Math.min(nx?nx.a:1e9,g.ws.at(-1).e+.55,E.panels[g.p+1]/fps+.02);g.el=document.createElement('div');g.el.className='ab cap';g.k=g.ws.map(w=>KEY.has(clean(w.w)));
 g.ws.forEach((w,j)=>{const s=document.createElement('span');s.textContent=w.show??w.w.replace(/[.,]$/,'');if(g.k[j])s.style.fontSize='1.32em';g.el.append(s)});$('cap').append(g.el)});
gr.forEach(g=>{g.el.style.fontSize=FS+'px';const w=[...g.el.children].reduce((a,c)=>a+c.offsetWidth+FS*.27,0);g.fs=Math.min(FS,FS*VW*.88/w);g.el.style.fontSize=g.fs+'px'});
function captions(p,t){let box=null;gr.forEach(g=>{const on=t>=g.a-.02&&t<g.b-.02;g.el.style.display=on?'block':'none';if(!on)return;const act=g.ws.reduce((r,w,i)=>t>=w.s-.02?i:r,0);g.el.style.top=(plan.panels[p].captionY??LAY[p].cap)-g.fs/2+'px';
 [...g.el.children].forEach((s,i)=>{const k=pg(t,g.ws[i].s-.03,.14);s.style.opacity=.3+.7*k;s.style.transform=`translateY(${(1-eo(k))*14}px) scale(${lp(.86,1,bk(k))*(i===act?1.05:1)})`;s.style.color=i===act||g.k[i]&&i<act?C.hot:C.caption;const r=s.getBoundingClientRect();box=box?[Math.min(box[0],r.left),Math.min(box[1],r.top),Math.max(box[2],r.right),Math.max(box[3],r.bottom)]:[r.left,r.top,r.right,r.bottom]})});return box}
/* plain fallback look for a panel that has no drawing of its own yet */
const auto=document.createElement('div');auto.className='ab';auto.style.cssText=`left:6%;width:88%;top:5%;text-align:center;font-weight:900;line-height:.95;letter-spacing:-.03em;color:var(--accent);text-shadow:0 12px 44px #000a`;
function basic(f){presenter(f,{zoom:1+.012*f.u});const txt=plan.panels[f.p].onscreen||'';if(auto.textContent!==txt)auto.textContent=txt;const L=LAY[f.p],free=L.m==='full'&&L.cap>L.chin?Math.max(90*U,L.hair-VH*.05):1e9;auto.style.fontSize=Math.min(230*U,2100*U/Math.max(6,txt.length),free)+'px';auto.style.display=txt?'block':'none';if(txt){$('front').append(auto);tr(auto,`translateY(${(1-bk(pg(f.u,.12,.4)))*-40}%) scale(${lp(.8,1,sp1(f.u,.12,2.2,8))})`);op(auto,pg(f.u,.12,.12))}}
/* project scenes */
const api={$,tr,op,cl,lp,pg,eo,io,bk,sp1,rnd,word,W,E,plan,brand,C,VW,VH,SW,SH,U,fps,display,serif,spk,presenter,pip,basic,svgbg,load,sx,cx,px,LAY};
const S=await import('/project/scenes.js');for(const l of['back','mid','front'])if(S.layers?.[l])$(l).innerHTML=S.layers[l];
if(S.css){const s=document.createElement('style');s.textContent=S.css;document.head.append(s)}
await S.setup?.(api);const scenes=[...document.querySelectorAll('.sc')];
window.seek=async n=>{const t=n/fps,p=E.panels.findIndex((a,i)=>n>=a&&n<E.panels[i+1]),q=plan.panels[p],u=t-E.panels[p]/fps,D=(E.panels[p+1]-E.panels[p])/fps,src=E.frames[n],cut=E.cuts.findIndex(([a,A,B])=>n>=a&&n<a+B-A);
 scenes.forEach(s=>s.style.display=s.dataset.p.split(' ').includes(''+(p+1))?'block':'none');sx.clearRect(0,0,VW,VH);cx.clearRect(0,0,VW,VH);$('pip').style.display=auto.style.display='none';
 const has=pr.video&&(q.presenter||'none')!=='none',im=has?await load(`/project/build/f/${src}.jpg`):null,mt=has&&q.matte?await load(`/project/build/m/${src}.webp`):null;
 const f={n,t,p,no:p+1,u,D,src,cut,im,mt,first:cut===0||E.cuts[cut][0]===E.panels[p]};
 await(S.draw?S.draw(f,api):basic(f));const box=captions(p,t),c=pg(u,0,.24);tr('st',`scale(${p&&q.punch!==false?lp(1.07,1,eo(c)):1})`);op('fl',q.flash?.38*(1-pg(u,0,.2)):0);$('grain').style.backgroundPosition=`${(n*97)%384}px ${(n*53)%384}px`;
 await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));return box&&box.map(Math.round)};
await document.fonts.ready;window.ready=1;
