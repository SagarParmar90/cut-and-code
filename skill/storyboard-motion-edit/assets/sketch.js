// Hand-drawn helpers for storyboard panels. Everything returns SVG text. Canvas size is w x h (270x480 for 9:16).
module.exports=({w,h,accent='#e9b93a'})=>{
const esc=t=>String(t).replace(/&(?!\w+;)/g,'&amp;').replace(/</g,'&lt;');
const text=(x,y,size,t,anchor='middle',extra='')=>`<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}" fill="#1c1c1c" stroke="none" ${extra}>${esc(t)}</text>`;
const rect=(x,y,w,h,r=3,fill='none',extra='')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" ${extra}/>`;
const line=(d,extra='')=>`<path d="${d}" fill="none" ${extra}/>`;
const arrow=(x1,y1,x2,y2)=>{const a=Math.atan2(y2-y1,x2-x1),p=k=>`${x2-11*Math.cos(a+k)} ${y2-11*Math.sin(a+k)}`;return `<path d="M${x1} ${y1}L${x2} ${y2}M${p(.5)}L${x2} ${y2}L${p(-.5)}" fill="none" stroke="#d2452f" stroke-width="2.6"/>`};
const speaker=(x,y,s=1)=>`<g transform="translate(${x} ${y}) scale(${s})"><path d="M-78 120Q-76 58 -24 48L-20 30H20L24 48Q76 58 78 120" fill="#fffdf6"/><ellipse cx="0" cy="-6" rx="34" ry="42" fill="#fffdf6"/><path d="M-34 -14Q-30 -54 2 -52Q36 -50 34 -12Q22 -34 -4 -32Q-24 -30 -34 -14Z" fill="#ddd6c4"/><path d="M-14 -6v5M14 -6v5M-10 16Q0 23 10 16" fill="none"/></g>`;
const window=(x=14,y=h-106)=>`<g>${rect(x,y,72,92,8,'#fffdf6')}<svg x="${x}" y="${y}" width="72" height="92" viewBox="0 0 72 92">${speaker(36,42,.52)}</svg></g>`;
const tag=(x,y,t,s=1)=>`<g transform="translate(${x} ${y}) scale(${s})"><path d="M-46 -18H34L52 0L34 18H-46Z" fill="${accent}"/><circle cx="36" cy="0" r="4" fill="#fffdf6"/>${text(-8,9,25,t)}</g>`;
const calculator=(x,y,s,t)=>`<g transform="translate(${x} ${y}) scale(${s})">${rect(-60,-86,120,172,10,'#fffdf6')}${rect(-48,-74,96,36,4,'#ece5d2')}${text(42,-48,22,t,'end')}${[0,1,2,3].map(r=>[0,1,2].map(c=>rect(-46+c*33,-26+r*26,25,18,4)).join('')).join('')}</g>`;
const card=(x,y,w,h,t,fill='#fffdf6')=>rect(x,y,w,h,6,fill)+text(x+w/2,y+h/2+9,Math.min(30,w*1.9/Math.max(4,String(t).length)),t);
const auto=p=>{const t=p.onscreen||'',sz=Math.min(54,w*1.75/Math.max(4,t.length)),m=p.presenter||'none',k=h/480;
 return (m==='full'?speaker(w/2,h*.56,1.35*k):m==='card'?rect(-4,h*.55,w+8,h*.5,14,'#fffdf6')+speaker(w/2,h*.74,.95*k):m==='pip'?window():'')+(t?text(w/2,h*(m==='none'?.48:.17),sz,t):'')+(m!=='full'&&!t?rect(w*.15,h*.12,w*.7,h*.35,8)+text(w/2,h*.31,22,'graphic'):'')+arrow(w*.9,h*.3,w*.9,h*.15)};
return{w,h,accent,text,rect,line,arrow,speaker,window,tag,calculator,card,auto}};
