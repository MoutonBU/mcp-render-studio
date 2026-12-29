// MaterialX, the open material standard that Houdini (Karma), Maya, Arnold, RenderMan and Omniverse read.
// One small description of a material is written twice: as a shading network inside the USD file and as a .mtlx document beside it.
const f=v=>+(+v).toFixed(4),esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
const UT={color3:'color3f',float:'float',vector2:'float2',vector3:'float3',filename:'asset',string:'string',boolean:'bool',integer:'int',surfaceshader:'token'};
/* a leaf is so thin that a good part of the light comes out on the other side, yellower than it went in: TH is that part, SC its colour */
const TH0=.42;let TR=1;/* the slider of the plant: 1 as in nature, 0 none */export const setThrough=v=>{TR=v};const SC=[.72,.84,.34];
// m: {color:[r,g,b], map, opacity, normal, ns, rough, roughMap, spec, leaf, petal, vc}. The files are paths. Returns the nodes, the last one being the surface
export function mtlxNodes(m){const N=[],n=(name,def,cat,type,...inp)=>{N.push({name,def,cat,type,in:inp});return{c:name}};
  const uv=m.map||m.normal||m.roughMap||m.opacity?n('mtlx_uv','ND_geompropvalue_vector2','geompropvalue','vector2',['geomprop','string','st']):null;
  const img=(name,file,type,space)=>n(name,'ND_image_'+type,'image',type,['file','filename',file,space],['texcoord','vector2',uv],...(m.opacity?[['uaddressmode','string','clamp'],['vaddressmode','string','clamp']]:[]));
  let col=m.map?img('mtlx_color',m.map,'color3','srgb_texture'):null;if(m.vc){const v=n('mtlx_shade','ND_geompropvalue_color3','geompropvalue','color3',['geomprop','string','displayColor'],['default','color3',[1,1,1]]);col=col?n('mtlx_shaded','ND_multiply_color3','multiply','color3',['in1','color3',col],['in2','color3',v]):v}
  const thin=(m.leaf||m.petal)&&TR>.01,TH=Math.min(.8,TH0*TR),tint=(name,k)=>{const c=m.color.map((v,i)=>v*(Array.isArray(k)?k[i]:k));return col?n(name,'ND_multiply_color3','multiply','color3',['in1','color3',col],['in2','color3',c]):c};
  const base=tint('mtlx_tint',thin?1/(1-TH):1),back=thin?tint('mtlx_through',SC.map(v=>v*(m.petal?1.15:.95)*Math.min(TR,1.9)/TH)):null;
  let rough=m.rough;if(m.roughMap){const t=img('mtlx_rough_map',m.roughMap,'color3','raw'),g=n('mtlx_rough_g','ND_extract_color3','extract','float',['in','color3',t],['index','integer',1]);rough=n('mtlx_rough','ND_multiply_float','multiply','float',['in1','float',g],['in2','float',m.rough])}
  const nor=m.normal?n('mtlx_normal','ND_normalmap','normalmap','vector3',['in','vector3',img('mtlx_normal_map',m.normal,'vector3','raw')],['scale','float',m.ns??1]):null,op=m.opacity?img('mtlx_opacity',m.opacity,'color3','raw'):null;
  n('mtlx_surface','ND_standard_surface_surfaceshader','standard_surface','surfaceshader',['base','float',m.glass?0:1],['base_color','color3',base],['specular','float',m.spec??1],['specular_roughness','float',rough],['specular_IOR','float',m.glass?1.33:1.5],...(m.glass?[['transmission','float',1]]:[]),
    ...(thin?[['subsurface','float',TH],['subsurface_color','color3',back],['thin_walled','boolean',true]]:[]),...(op?[['opacity','color3',op]]:[]),...(nor?[['normal','vector3',nor]]:[]));return N}
// as shaders inside a USD material. S: the path of the material
export function mtlxUsd(nodes,S,I){const val=(t,v,sp)=>v&&v.c?null:t==='filename'?`@${v}@ (colorSpace = "${sp}")`:t==='string'?`"${v}"`:t==='boolean'?(v?1:0):Array.isArray(v)?`(${v.map(f).join(', ')})`:f(v);
  return nodes.map(e=>`${I}def Shader "${e.name}"\n${I}{\n${I}  uniform token info:id = "${e.def}"\n${e.in.map(([k,t,v,sp])=>v&&v.c?`${I}  ${UT[t]} inputs:${k}.connect = <${S}/${v.c}.outputs:out>\n`:`${I}  ${UT[t]} inputs:${k} = ${val(t,v,sp)}\n`).join('')}${I}  ${UT[e.type]} outputs:out\n${I}}\n`).join('')}
// as a MaterialX document of its own: list is [[name, nodes], ...]
export function mtlxDoc(list,title){const T='  ';let s=`<?xml version="1.0"?>\n<!-- ${esc(title).replace(/--/g,'-')}, MOT Flora -->\n<materialx version="1.38" colorspace="lin_rec709">\n`;
  for(const[name,nodes]of list){for(const e of nodes){const id=name+'_'+e.name.replace('mtlx_','');s+=`${T}<${e.cat} name="${id}" type="${e.type}">\n${e.in.map(([k,t,v,sp])=>`${T}  <input name="${k}" type="${t}" ${v&&v.c?`nodename="${name}_${v.c.replace('mtlx_','')}"`:`value="${t==='boolean'?!!v:Array.isArray(v)?v.map(f).join(', '):t==='filename'||t==='string'?esc(v):f(v)}"${t==='filename'?` colorspace="${sp==='raw'?'none':sp}"`:''}`}/>\n`).join('')}${T}</${e.cat}>\n`}
    s+=`${T}<surfacematerial name="${name}" type="material">\n${T}  <input name="surfaceshader" type="surfaceshader" nodename="${name}_surface"/>\n${T}</surfacematerial>\n`}
  return s+'</materialx>\n'}
