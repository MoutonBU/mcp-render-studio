// Living wood is never a drawn curve. Where a branch leaves, the limb turns a little the other way; where a bud died it makes an elbow; and it
// never curls round into a hook. This walks over the finished skeleton and gives every limb those corners. All side branches move with their limb.
const cl=(x,a,b)=>x<a?a:x>b?b:x;
export function crook({n,par,mainC,lat,X,Y,Z,rad,free},g,R,H){if(!(g>0))return;
  const dx=new Float32Array(n),dy=new Float32Array(n),dz=new Float32Array(n),ox=Float32Array.from(X.subarray?X.subarray(0,n):X.slice(0,n)),oy=Float32Array.from(Y.subarray?Y.subarray(0,n):Y.slice(0,n)),oz=Float32Array.from(Z.subarray?Z.subarray(0,n):Z.slice(0,n));
  // limbs, parents first
  const starts=[];for(let i=0;i<n;i++)if(par[i]<0||mainC[par[i]]!==i)starts.push(i);
  for(const s of starts){const p=par[s],c=[];if(p>=0)c.push(p);for(let i=s;i>=0;i=mainC[i])c.push(i);const m=c.length;const bx=p>=0?dx[p]:0,by=p>=0?dy[p]:0,bz=p>=0?dz[p]:0;if(m<3||free&&free(s)){for(let k=p>=0?1:0;k<m;k++){dx[c[k]]=bx;dy[c[k]]=by;dz[c[k]]=bz}continue}
    // 1. straighten what curls: the heading may leave the mean heading of the limb so far by no more than this
    const q=[[ox[c[0]],oy[c[0]],oz[c[0]]]],sl=[0];let hx=0,hy=0,hz=0;for(let k=1;k<m;k++){let ex=ox[c[k]]-ox[c[k-1]],ey=oy[c[k]]-oy[c[k-1]],ez=oz[c[k]]-oz[c[k-1]];let l=Math.hypot(ex,ey,ez)||1e-6;ex/=l;ey/=l;ez/=l;if(k>2&&!(free&&free(c[k]))){const hm=Math.hypot(hx,hy,hz)||1,ax=hx/hm,ay=hy/hm,az=hz/hm,co=ex*ax+ey*ay+ez*az,lim=.66;if(co<lim){let tx=ex-ax*co,ty=ey-ay*co,tz=ez-az*co;const tm=Math.hypot(tx,ty,tz)||1,si=Math.sqrt(1-lim*lim)/tm;ex=ax*lim+tx*si;ey=ay*lim+ty*si;ez=az*lim+tz*si;/* what ran back on itself is simply shorter */l*=cl(.12+.88*(co+.2)/(lim+.2),.12,1)}}const w=k<3?1:.35;hx=hx*(1-.10*w)+ex*w;hy=hy*(1-.10*w)+ey*w;hz=hz*(1-.10*w)+ez*w;const a=q[k-1];q.push([a[0]+ex*l,a[1]+ey*l,a[2]+ez*l]);sl.push(sl[k-1]+l)}
    const L=sl[m-1];
    // 2. corners: at every real fork, and at elbows in between, closer together on thin wood
    const v=[[0,0,0,0]];let last=0,elb=(.35+.65*R())*cl(rad[c[Math.min(1,m-1)]]*9,.35,H*.13);const trunk=p<0;
    for(let k=1;k<m-1;k++){const i=c[k];if(free&&free(i))break;const r=rad[i],ds=sl[k]-last,b=lat[i],real=b>=0&&rad[b]>r*.34&&ds>r*2.4,el=ds>elb;if(!real&&!el)continue;const t=q[k+1],u=q[k-1];let tx=t[0]-u[0],ty=t[1]-u[1],tz=t[2]-u[2];const tm=Math.hypot(tx,ty,tz)||1;tx/=tm;ty/=tm;tz/=tm;let px,py,pz,h;
      if(real){px=ox[b]-ox[i];py=oy[b]-oy[i];pz=oz[b]-oz[i];h=.24*Math.pow(rad[b]/r,1.1)*(.7+.6*R())}else{const a=R()*6.283,z=R()*2-1,s=Math.sqrt(1-z*z);px=Math.cos(a)*s;py=z*.8;pz=Math.sin(a)*s;h=.16*(.5+R())}
      const co=px*tx+py*ty+pz*tz;px-=tx*co;py-=ty*co;pz-=tz*co;const pm=Math.hypot(px,py,pz)||1;h*=g*Math.min(ds,elb*1.2)*(trunk?.32:1);h=Math.min(h,H*.045*g,ds*.26,Math.max(.12*r,ds*.10)+H*.006);v.push([sl[k],px/pm*h,py/pm*h,pz/pm*h]);last=sl[k];elb=(.55+.9*R())*cl(r*9,.30,H*.13)}
    v.push([L,0,0,0]);let j=0;for(let k=p>=0?1:0;k<m;k++){while(j<v.length-2&&v[j+1][0]<sl[k])j++;const a=v[j],b=v[j+1],t=cl((sl[k]-a[0])/((b[0]-a[0])||1),0,1),i=c[k];dx[i]=bx+q[k][0]-ox[i]+a[1]+(b[1]-a[1])*t;dy[i]=by+q[k][1]-oy[i]+a[2]+(b[2]-a[2])*t;dz[i]=bz+q[k][2]-oz[i]+a[3]+(b[3]-a[3])*t}}
  for(let i=0;i<n;i++)if(par[i]>=0){X[i]=ox[i]+dx[i];Y[i]=Math.max(Math.min(oy[i],H*.02),oy[i]+dy[i]);Z[i]=oz[i]+dz[i]}}
