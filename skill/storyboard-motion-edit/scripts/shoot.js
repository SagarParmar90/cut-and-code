// node shoot.js PROJECT SKILL look|out FRAMES   FRAMES: 1,2,3 or @ for build/todo.json
const http=require('http'),fs=require('fs'),path=require('path'),os=require('os'),{launch,HOME}=require('./browser.js');
const MIME={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.css':'text/css','.svg':'image/svg+xml','.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp','.gif':'image/gif','.woff2':'font/woff2','.woff':'font/woff','.ttf':'font/ttf','.otf':'font/otf','.glb':'model/gltf-binary','.mp4':'video/mp4'};
(async()=>{
 if(process.argv[2]==='--check'){const b=await launch(true);await b.close();return}
 const [,,P,SK,dir,list]=process.argv,pr=JSON.parse(fs.readFileSync(path.join(P,'project.json')));
 const frames=[...new Set(list==='@'?JSON.parse(fs.readFileSync(path.join(P,'build/todo.json'))):list.split(',').map(Number))].sort((a,b)=>a-b);
 const roots={project:P,assets:path.join(SK,'assets'),three:path.join(HOME,'node_modules/three')};
 const srv=http.createServer((q,r)=>{const [,k,...rest]=decodeURIComponent(q.url.split('?')[0]).split('/'),root=roots[k],f=root&&path.resolve(root,rest.join('/'));
  if(!f||!f.startsWith(path.resolve(root)+path.sep)){r.writeHead(404);return r.end()}
  fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':MIME[path.extname(f).toLowerCase()]||'application/octet-stream'});r.end(d)})});
 await new Promise(r=>srv.listen(0,'127.0.0.1',r));
 const out=path.join(P,'build',dir);fs.mkdirSync(out,{recursive:true});const url=`http://127.0.0.1:${srv.address().port}/assets/index.html`;
 const b=await launch(true),caps={},errs=new Set(),n=Math.max(1,Math.min(+process.env.SME_WORKERS||4,Math.max(2,os.cpus().length-1),Math.ceil(frames.length/3)));let next=0;const t0=Date.now();
 const quit=async m=>{console.error('STOP: '+m);await b.close();srv.close();process.exit(1)};
 try{await Promise.all([...Array(n)].map(async()=>{const p=await b.newPage({viewport:{width:pr.W,height:pr.H}});
  p.on('pageerror',e=>errs.add(e.message));p.on('response',r=>{if(r.status()===404&&!/favicon/.test(r.url()))errs.add('file not found: '+r.url().replace(/^https?:\/\/[^/]+/,''))});p.on('console',m=>{if(m.type()==='error'&&!/404/.test(m.text()))errs.add(m.text().slice(0,300))});
  await p.goto(url);await p.waitForFunction('window.ready||window.failed',null,{timeout:60000});const f=await p.evaluate('window.failed');if(f)throw Error(f);
  while(next<frames.length){const i=frames[next++];caps[i]=await p.evaluate(i=>seek(i),i);await p.screenshot({path:path.join(out,String(i).padStart(5,'0')+'.jpg'),type:'jpeg',quality:94});
   if(next%100===0)console.log(`${next}/${frames.length} frames, ${Math.round((Date.now()-t0)/1000)} s`)}}))}
 catch(e){return quit(e.message.split('\n').slice(0,4).join('\n')+(errs.size?'\n'+[...errs].join('\n'):''))}
 if(dir==='out'){const f=path.join(P,'build/caps.json');let old={};try{old=JSON.parse(fs.readFileSync(f))}catch{}fs.writeFileSync(f,JSON.stringify({...old,...caps}))}
 if(errs.size)return quit('the page reported problems:\n'+[...errs].join('\n'));
 console.log(`Done: ${frames.length} frames in ${Math.round((Date.now()-t0)/1000)} s`);await b.close();srv.close()
})().catch(e=>{console.error('STOP: '+e.message);process.exit(1)});
