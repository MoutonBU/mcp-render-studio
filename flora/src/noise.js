// smooth random field, 0 to 1
const H=(x,y,z)=>{let h=Math.imul(x,374761393)+Math.imul(y,668265263)+Math.imul(z,1274126177)|0;h=Math.imul(h^h>>>13,1103515245);return((h^h>>>16)>>>0)/4294967296};
export function field(x,y,z){const X=Math.floor(x),Y=Math.floor(y),Z=Math.floor(z),s=t=>t*t*(3-2*t),a=s(x-X),b=s(y-Y),c=s(z-Z),l=(p,q,t)=>p+(q-p)*t;return l(l(l(H(X,Y,Z),H(X+1,Y,Z),a),l(H(X,Y+1,Z),H(X+1,Y+1,Z),a),b),l(l(H(X,Y,Z+1),H(X+1,Y,Z+1),a),l(H(X,Y+1,Z+1),H(X+1,Y+1,Z+1),a),b),c)}
