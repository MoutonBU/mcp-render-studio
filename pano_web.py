"""Single-file, offline panorama viewer. Embed pixels only, no project data."""
import base64
from pathlib import Path
from io import BytesIO
from PIL import Image

PAGE = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>MOT Studio · 360°</title>
<style>
body{margin:0;background:#101214;color:white;font:15px system-ui}
canvas{display:block;width:100vw;height:100vh;touch-action:none;cursor:grab}
canvas:active{cursor:grabbing}nav{position:fixed;bottom:4%;left:50%;transform:translateX(-50%);
display:flex;align-items:center;gap:10px;background:#0b1013df;border-radius:18px;padding:9px 16px;white-space:nowrap}
button{background:#ccf676;color:#101214;border:none;border-radius:10px;padding:9px;cursor:pointer}
#msg{position:fixed;top:10%;width:100%;text-align:center}
</style><canvas aria-label="Drag or use arrow keys to look around"></canvas>
<nav>MOT 360° <button id=minus>−</button><button id=plus>+</button>
<button id=reset>Reset</button><button id=full>Full screen</button></nav>
<div id=msg>Loading panorama…</div><script>
const c=document.querySelector('canvas'),g=c.getContext('webgl',{antialias:false}),
msg=document.querySelector('#msg'),im=new Image();
function fail(s){msg.textContent=s;throw Error(s)}
if(!g)fail('Enable WebGL to view this panorama.');
const program=g.createProgram();
function shader(type,src){
 let s=g.createShader(type);g.shaderSource(s,src);g.compileShader(s);
 if(!g.getShaderParameter(s,g.COMPILE_STATUS))fail('This browser cannot display the panorama.');
 g.attachShader(program,s);
}
shader(g.VERTEX_SHADER,'attribute vec2 pos;void main(){gl_Position=vec4(pos,0.,1.);}');
shader(g.FRAGMENT_SHADER,`precision highp float;
uniform vec2 res;uniform vec3 cam;uniform sampler2D pano;
void main(){
 vec2 q=(2.*gl_FragCoord.xy-res)*cam.z/res.x;
 float z=cos(cam.y)-q.y*sin(cam.y),y=sin(cam.y)+q.y*cos(cam.y);
 vec2 uv=vec2(fract(.5+(atan(q.x,z)+cam.x)/6.2831853),.5-atan(y,length(vec2(q.x,z)))/3.14159265);
 gl_FragColor=texture2D(pano,uv);
}`);
g.linkProgram(program);if(!g.getProgramParameter(program,g.LINK_STATUS))fail('WebGL viewer unavailable.');
g.useProgram(program);
let v=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,v);
g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);
let pos=g.getAttribLocation(program,'pos');g.enableVertexAttribArray(pos);
g.vertexAttribPointer(pos,2,g.FLOAT,false,0,0);
let t=g.createTexture();g.bindTexture(g.TEXTURE_2D,t);
for(let k of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,k,g.CLAMP_TO_EDGE);
g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR);
let yaw=0,pitch=0,fov=85,ready=false,start=null;
function draw(){
 if(!ready)return;
 pitch=Math.max(-1.57079,Math.min(1.57079,pitch));fov=Math.max(25,Math.min(115,fov));
 g.uniform2f(g.getUniformLocation(program,'res'),c.width,c.height);
 g.uniform3f(g.getUniformLocation(program,'cam'),yaw,pitch,Math.tan(fov*Math.PI/360));
 g.drawArrays(g.TRIANGLES,0,3);
}
function size(){
 c.width=innerWidth*Math.min(2,devicePixelRatio);c.height=innerHeight*Math.min(2,devicePixelRatio);
 g.viewport(0,0,c.width,c.height);draw()
}
onresize=size;
c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);start=e};
c.onpointerup=c.onpointercancel=()=>start=null;
c.onpointermove=e=>{if(start){let s=fov*.01745/c.clientWidth;yaw-=(e.clientX-start.clientX)*s;
 pitch+=(e.clientY-start.clientY)*s;start=e;draw()}};
c.onwheel=e=>{e.preventDefault();fov+=Math.sign(e.deltaY)*5;draw()};
onkeydown=e=>{if(e.key=='ArrowLeft')yaw-=.08;if(e.key=='ArrowRight')yaw+=.08;
 if(e.key=='ArrowUp')pitch+=.08;if(e.key=='ArrowDown')pitch-=.08;draw()};
document.querySelector('#plus').onclick=()=>{fov-=8;draw()};
document.querySelector('#minus').onclick=()=>{fov+=8;draw()};
document.querySelector('#reset').onclick=()=>{yaw=pitch=0;fov=85;draw()};
document.querySelector('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
im.onload=()=>{
 let source=im,m=g.getParameter(g.MAX_TEXTURE_SIZE);
 if(im.width>m){source=document.createElement('canvas');source.width=m;source.height=m/2;
 source.getContext('2d').drawImage(im,0,0,m,m/2)}
 g.texImage2D(g.TEXTURE_2D,0,g.RGB,g.RGB,g.UNSIGNED_BYTE,source);
 if(g.getError())fail('Texture too large for this device.');
 ready=true;msg.hidden=true;size()
};
im.onerror=()=>fail('Unable to read panorama.');
im.src='data:image/jpeg;base64,DATA_HERE';
</script></html>"""


def export(source,dest):
    if Path(source).resolve()==Path(dest).resolve():
        raise ValueError("Choose a separate HTML file.")
    buf = BytesIO()
    with Image.open(source) as im:
        if im.width!=2*im.height:
            raise ValueError("Choose a 2:1 panorama.")
        im.convert("RGB").save(buf,"JPEG",quality=95,subsampling=0)
    Path(dest).write_text(PAGE.replace("DATA_HERE",base64.b64encode(buf.getvalue()).decode()),encoding="utf8")
