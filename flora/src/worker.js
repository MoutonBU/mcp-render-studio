// Growth runs here, off the screen thread, so the view stays smooth. Several copies share the photo search.
import{growMany,measure}from'./engine.js';
import{trial}from'./photo.js';import{barkRaw}from'./bark.js';
onmessage=e=>{const{id,op,a}=e.data;try{if(op==='grow'){const l=growMany(a),t=[];for(const T of l)for(const k of['par','mainC','lat','X','Y','Z','rad','light','born'])T[k]&&t.push(T[k].buffer);for(const T of l)if(T.out)t.push(T.out.buffer);postMessage({id,r:l},t)}else if(op==='bark'){const r=barkRaw(a.T,a.minR,a.o),t=[];for(const k in r){for(const q in r[k].a)t.push(r[k].a[q].buffer);t.push(r[k].i.buffer)}postMessage({id,r},t)}else if(op==='trial')postMessage({id,r:trial(a.p,a.M)})}catch(x){postMessage({id,err:String(x.message||x)})}};
