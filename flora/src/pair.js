// Two graphics cards. The program starts a second, hidden MOT Flora on the other card. For the Real light picture it gets the finished scene as one
// file, collects light with passes of its own, and sends the average back, where it is added to what this card has collected.
// For "Test and make pictures" it takes every other plant.
import{Tracer}from'./trace.js';
export function pair(H,C){const S={ready:false,id:0,sent:null,busy:false,why:'',on:true,wait:new Map,n:0};let mine=0;
  H.onSecond=(kind,o,bytes)=>{if(kind==='ready'){S.ready=true;S.why='';S.gpu=o.gpu;C.changed()}else if(kind==='gone'){S.ready=S.busy=false;S.sent=null;S.why=o.why||'';for(const w of S.wait.values())w[1](Error(S.why||'the second card stopped'));S.wait.clear();C.changed()}
    else if(kind==='part'){const T=C.T();if(S.busy&&T&&o.id===S.id&&o.age===T.age&&T.add(bytes,o.n,o.w,o.h)){mine+=o.n;C.added()}}
    else if(kind==='plant'){const w=S.wait.get(o.q);S.wait.delete(o.q);w?.[0](o.r)}
    else if(kind==='bad'){S.busy=false;S.why=o.why;C.changed()}};
  const file=async T=>{const n=++S.id,u=URL.createObjectURL(T.pack()),a=document.createElement('a');a.href=u;a.download=`mot2-scene-${n}.bin`;a.click();setTimeout(()=>URL.revokeObjectURL(u),6e4);return n};
  return{S,get mine(){return mine},start(){if(S.on)H.second('start',{})},
    async go(T,cam,max){if(!S.on)return;if(!S.ready){H.second('start',{});return}mine=0;const age=T.age;if(S.sent!==T.s){S.sent=T.s;S.busy=true;await file(T)}if(age!==T.age)return;S.busy=true;H.second('go',{id:S.id,age,w:T.rt.width,h:T.rt.height,max,state:T.state(cam)})},
    stop(){if(S.busy){S.busy=false;H.second('stop',{})}},end(){S.busy=false;S.sent=null;H.second('rest',{})},
    plant(name,dir,o){return new Promise((y,n)=>{const q=++S.n;S.wait.set(q,[y,n]);H.second('plant',{q,name,dir,...o})})}}}
// the hidden page on the second card
export function second(H,C){let T=null,job=0,scene=0;const tick=new MessageChannel,q=[];tick.port1.onmessage=()=>q.shift()?.();const next=()=>new Promise(y=>{q.push(y);tick.port2.postMessage(0)});
  const read=u=>new Promise((y,n)=>{const x=new XMLHttpRequest;x.open('GET',u);x.responseType='arraybuffer';x.onload=()=>x.response?.byteLength?y(x.response):n(Error('the scene file is empty'));x.onerror=()=>n(Error('the scene file could not be read'));x.send()});
  let line=Promise.resolve();
  async function light(o){const me=job;T??=new Tracer(C.ren);if(scene!==o.id){T.unpack(await read(o.file));scene=o.id;H.say('taken',{id:o.id})}if(me!==job)return;C.textures(T);T.size(o.w,o.h);T.setState(o.state);T.age=o.age;T.off=1<<20;let gap=900,at=performance.now(),all=0;
    while(me===job&&all<o.max){const t0=performance.now(),n=T.n;for(let i=0;i<(T.reps||1);i++){while(!T.step(null));}all+=T.n-n;T.sync();const ms=performance.now()-t0;T.reps=Math.max(1,Math.min(24,Math.round((T.reps||1)*Math.min(2,120/Math.max(1,ms)))));
      if(performance.now()-at>gap||all>=o.max){const b=T.half(),k=T.n;T.off+=k;T.n=0;T.tile=0;T.clean=true;at=performance.now();gap=Math.min(12000,gap*1.7);await H.say('part',{id:o.id,age:o.age,n:k,w:o.w,h:o.h},b)}await next()}}
  T=null;H.on=(kind,o)=>{if(kind==='go'){job++;line=line.then(()=>light(o)).catch(e=>{scene=0;H.say('bad',{why:e.message})})}else if(kind==='stop')job++;else if(kind==='rest'){job++;line=line.then(()=>{T?.free();scene=0})}
    else if(kind==='plant'){job++;line=line.then(()=>C.plant(o)).then(r=>H.say('plant',{q:o.q,r}),e=>H.say('plant',{q:o.q,r:{name:o.name,error:e.message}}))}};
  H.say('ready',{gpu:C.gpu()})}
