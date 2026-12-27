// A small vector and a small curve, so that heavy work can run off the screen thread without the 3D library
export class V{constructor(x=0,y=0,z=0){this.x=x;this.y=y;this.z=z}
  set(x,y,z){this.x=x;this.y=y;this.z=z;return this}copy(a){this.x=a.x;this.y=a.y;this.z=a.z;return this}clone(){return new V(this.x,this.y,this.z)}
  subVectors(a,b){this.x=a.x-b.x;this.y=a.y-b.y;this.z=a.z-b.z;return this}addScaledVector(a,k){this.x+=a.x*k;this.y+=a.y*k;this.z+=a.z*k;return this}multiplyScalar(k){this.x*=k;this.y*=k;this.z*=k;return this}
  negate(){this.x=-this.x;this.y=-this.y;this.z=-this.z;return this}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}
  normalize(){const l=this.length()||1;this.x/=l;this.y/=l;this.z/=l;return this}distanceTo(a){const x=this.x-a.x,y=this.y-a.y,z=this.z-a.z;return Math.sqrt(x*x+y*y+z*z)}dot(a){return this.x*a.x+this.y*a.y+this.z*a.z}
  crossVectors(a,b){const x=a.y*b.z-a.z*b.y,y=a.z*b.x-a.x*b.z,z=a.x*b.y-a.y*b.x;this.x=x;this.y=y;this.z=z;return this}
  angleTo(a){const d=Math.sqrt(this.lengthSq()*a.lengthSq());return d===0?Math.PI/2:Math.acos(Math.min(1,Math.max(-1,this.dot(a)/d)))}}
// A line through points (Catmull-Rom). ten undefined: centripetal, so it never loops; a number: how round the bends are. The factors of each piece are worked out once
export class Curve{constructor(P,ten){this.P=P;this.t=ten;this.c=new Array(P.length-1)}
  seg(i){let c=this.c[i];if(c)return c;const P=this.P,l=P.length,p1=P[i],p2=P[i+1],p0=i>0?P[i-1]:new V(2*P[0].x-P[1].x,2*P[0].y-P[1].y,2*P[0].z-P[1].z),p3=i+2<l?P[i+2]:new V(2*P[l-1].x-P[l-2].x,2*P[l-1].y-P[l-2].y,2*P[l-1].z-P[l-2].z),o=c=this.c[i]=new Float64Array(12);let f;
    const put=(k,a,b,t0,t1)=>{o[k]=a;o[k+1]=t0;o[k+2]=-3*a+3*b-2*t0-t1;o[k+3]=2*a-2*b+t0+t1};
    if(this.t===undefined){const d=(a,b)=>Math.pow((a.x-b.x)**2+(a.y-b.y)**2+(a.z-b.z)**2,.25);let d0=d(p0,p1),d1=d(p1,p2),d2=d(p2,p3);if(d1<1e-4)d1=1;if(d0<1e-4)d0=d1;if(d2<1e-4)d2=d1;f=(k,a,b,q,e)=>put(k,b,q,((b-a)/d0-(q-a)/(d0+d1)+(q-b)/d1)*d1,((q-b)/d1-(e-b)/(d1+d2)+(e-q)/d2)*d1)}
    else{const t=this.t;f=(k,a,b,q,e)=>put(k,b,q,t*(q-a),t*(e-b))}
    f(0,p0.x,p1.x,p2.x,p3.x);f(4,p0.y,p1.y,p2.y,p3.y);f(8,p0.z,p1.z,p2.z,p3.z);return c}
  getPoint(t,r=new V){const l=this.P.length,p=(l-1)*t;let i=Math.floor(p),w=p-i;if(w===0&&i===l-1){i=l-2;w=1}const c=this.seg(i);r.x=c[0]+w*(c[1]+w*(c[2]+w*c[3]));r.y=c[4]+w*(c[5]+w*(c[6]+w*c[7]));r.z=c[8]+w*(c[9]+w*(c[10]+w*c[11]));return r}
  getTangent(t,r=new V){const a=Math.max(0,t-1e-4),b=Math.min(1,t+1e-4),p=this.getPoint(a,A);const x=p.x,y=p.y,z=p.z;this.getPoint(b,r);r.x-=x;r.y-=y;r.z-=z;return r.normalize()}
  getLength(){let s=0,x,y,z;for(let k=0;k<=200;k++){const p=this.getPoint(k/200,A);if(k)s+=Math.hypot(p.x-x,p.y-y,p.z-z);x=p.x;y=p.y;z=p.z}return s}}
const A=new V;
