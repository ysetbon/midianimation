// node render.js engine.wasm play.json out.f32 parts length [person] [seat]
const fs=require('fs');const [,,eng,play,out,parts,len,person='0',seat='0']=process.argv;
const R=48000,m=new WebAssembly.Module(fs.readFileSync(eng)),w={};for(const i of WebAssembly.Module.imports(m))(w[i.module]??={})[i.name]=()=>0;
const p=new WebAssembly.Instance(m,w).exports;p._initialize();p.start(R,+parts,0,+seat,+person,0);
const L=JSON.parse(fs.readFileSync(play)),act=([,k,n,v])=>k===4?p.on(n,v):k===0?p.off(n,v):k===1?p.touch(n,v):k===2?p.pedal(v):k===3?p.soft(v):p.sostenuto(v);
const N=Math.round(+len*R),o=new Float32Array(N*2);let d=0,a=0;const c=Date.now();
while(d<N){while(a<L.length&&Math.round(L[a][0]*R)<=d)act(L[a++]);let n=Math.min(512,N-d);if(a<L.length)n=Math.max(1,Math.min(n,Math.round(L[a][0]*R)-d));o.set(new Float32Array(p.memory.buffer,p.render(n),n*2),d*2);d+=n;}
fs.writeFileSync(out,Buffer.from(o.buffer));console.log(out,'computed',len,'s in',(Date.now()-c)/1000,'s');
