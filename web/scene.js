import * as T from './three.js'
export function build(){
 const scene=new T.Scene(),cam=new T.OrthographicCamera(-600,600,350,-350,1,4000)
 const el=document.getElementById('canvas')
 const renderer=new T.WebGLRenderer({alpha:true,antialias:true})
 renderer.setPixelRatio(Math.min(1.8,window.devicePixelRatio))
 el.append(renderer.domElement)
 const v=(x,y,z)=>new T.Vector3(y,z,x)
 const steel=0x9cadba,black=0x1e2d39,white=0xeeeeea,yellow=0xff9135,mint=0x77decb
 const colors={Azure:0x2384ef,Amber:0xffa62a,Mint:0x1dd9a0}
 const mats=new Map(),cube=new T.BoxGeometry(),cylinder=new T.CylinderGeometry(1,1,1,32)
 function mesh(g,c,w,h,d){
   if(!mats.has(c))mats.set(c,new T.MeshStandardMaterial({color:c,roughness:.55,metalness:.14}))
   let o=new T.Mesh(g,mats.get(c));o.scale.set(w,h,d);scene.add(o);return o
 }
 function box(c,x,y,z,dx,dy,dz){
  let o=mesh(cube,c,dy,dz,dx);o.position.copy(v(x,y,z));return o
 }
 function disc(c,x,y,z,r,h){
  let o=mesh(cylinder,c,r,h,r);o.position.copy(v(x,y,z));return o
 }
 const up=new T.Vector3(0,1,0)
 function between(o,a,b){
  o.position.lerpVectors(a,b,.5)
  const vec=b.clone().sub(a);o.scale.y=vec.length()
  o.quaternion.setFromUnitVectors(up,vec.normalize())
 }
 const sun=new T.DirectionalLight(0xfff4e0,2.3);sun.position.set(400,900,480)
 scene.add(sun,new T.HemisphereLight(0xfaffff,0xaac1db,1.68))
 box(black,254,0,-34,738,880,57)
 box(0x698091,254,0,-5,738,880,10)
 for(let x=-100;x<=600;x+=50)box(0x8399a7,x,0,.1,1,875,.2)
 for(let y=-400;y<=400;y+=50)box(0x8399a7,254,y,.1,732,1,.2)
 for(let y of [-216,216]){
   box(0x354958,356,y,0,397,310,1)
   for(const x of [157,555])box(steel,x,y,4,7,315,8)
   for(const d of [-155,155])box(steel,356,y+d,4,405,6,8)
 }
 for(let i=0;i<3;i++)for(let y of [143,281]){
   box(colors[['Azure','Amber','Mint'][i]],235+121*i,y,1,79,65,1)
   box(0x223643,235+121*i,y,2,74,60,1)
 }
 for(let x of [-88,590])for(let y of [-414,414])disc(black,x,y,2,10,4)
 const fixture=box(0xec8b36,370,0,79,140,64,158)
 const top=box(black,370,0,159,140,65,6)
 for(let i=0;i<7;i++)box(yellow,310+20*i,0,163,9,64,3)
 disc(black,0,0,10,92,20);disc(white,0,0,46,69,56);disc(black,0,0,82,64,16)
 const root=disc(white,0,0,119,54,65)
 const arm=mesh(cube,white,60,1,68),fore=mesh(cylinder,white,31,1,31),band=mesh(cylinder,yellow,32,1,32)
 const hand=mesh(cylinder,black,17,1,17),wrist=mesh(cylinder,steel,26,1,26)
 const grip=box(yellow,0,0,0,39,14,7)
 const suction=mesh(cylinder,black,14,1,14)
 const joints=[46,41,30].map(r=>[mesh(cylinder,black,r,2*r,r),mesh(cylinder,yellow,.66*r,2*r+5,.66*r)])
 const blocks=Array.from({length:6},()=>box(white,0,0,0,54,32,32))
 const line=new T.Line(new T.BufferGeometry(),new T.LineBasicMaterial({color:0x74fce4}))
 scene.add(line)
 function points(q){
   const [a,b,c]=q
   const axis=(r,z)=>v(Math.cos(a)*r,Math.sin(a)*r,z)
   const p=v(0,0,148),e=p.clone().add(axis(345*Math.cos(b),345*Math.sin(b)))
   const w=e.clone().add(axis(305*Math.cos(b+c),305*Math.sin(b+c)))
   return [p,e,w,w.clone().add(v(0,0,-110))]
 }
 let view=0,last=null
 document.getElementById('angle').onclick=()=>{view=(view+1)%3;if(last)render(...last)}
 function render(data,q,t,m){
   if(last?.[0]!==data){
    const pts=[]
    for(let move of data.moves)for(let i=0;i<=16;i++)pts.push(points(move.q0.map((v,j)=>v+(move.q1[j]-v)*i/16))[3])
    line.geometry.dispose();line.geometry=new T.BufferGeometry().setFromPoints(pts)
    const [min,max]=data.block
    fixture.position.copy(v((min[0]+max[0])/2,0,max[2]/2));fixture.scale.set(max[1]-min[1],max[2],max[0]-min[0])
    top.visible=max[2]<200
   }
   last=[data,q,t,m]
   const w=el.clientWidth,h=el.clientHeight,r=w/h
   renderer.setSize(w,h,false)
   const half=Math.max(view===2?408:415,view===1?665/r:581/r)
   cam.left=-half*r;cam.right=half*r;cam.top=half;cam.bottom=-half
   cam.position.set(...[[390,944,1370],[-920,765,1030],[0,1570,255]][view]);cam.lookAt(0,175,244);cam.updateProjectionMatrix()
   const [a,e,f,tip]=points(q)
   between(arm,a,e);between(fore,e,f);between(band,e.clone().lerp(f,.71),e.clone().lerp(f,.79))
   between(hand,f,tip);between(wrist,f,f.clone().lerp(tip,.45));between(suction,tip,tip.clone().lerp(f,.09))
   const lateral=v(-Math.sin(q[0]),Math.cos(q[0]),0)
   grip.position.copy(tip);grip.position.y+=10;grip.rotation.y=q[0]-q[5];root.rotation.y=q[0]
   joints.forEach((pair,i)=>pair.forEach(o=>{o.position.copy([a,e,f][i]);o.quaternion.setFromUnitVectors(up,lateral)}))
   data.parts.forEach((p,i)=>{
    let b=blocks[i],out=data.rows.find(x=>x.id===p.id&&x.release<=t)
    b.material=mats.get(colors[p.name])
    if(m.carry===p.id&&!out){b.position.copy(tip);b.position.y-=16;b.rotation.y=q[0]-q[5]}
    else {let z=out||p;b.position.copy(v(z.x,z.y,16));b.rotation.y=z.a}
   })
   renderer.render(scene,cam)
 }
 return render
}
