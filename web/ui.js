const $=id=>document.getElementById(id)
let data,t=0,active=false,prev=0,dirty=false,draw=()=>{},stamp='',pending=false
const offline=window.traces
if(offline){$('env').textContent='RECORDED SIMULATION';$('seed').disabled=true}
const fmt=x=>x.toFixed(2)
function paint(){
 if(!data)return
 let m=data.moves.find(m=>t<m.t+m.dt)||data.moves.at(-1)
 let u=Math.max(0,Math.min(1,(t-m.t)/m.dt)),h=u*u*u*(10-15*u+6*u*u)
 let q=m.q0.map((a,i)=>a+(m.q1[i]-a)*h)
 draw(data,q,t,m)
 $('seek').value=t
 $('clock').textContent=t.toFixed(1)+' / '+data.duration.toFixed(1)+' s'
 $('stage').textContent=t>=data.duration?(data.fault?'Hold':'Complete'):m.stage
 $('notice').textContent=t>=data.duration?data.fault:''
 $('play').textContent=active?'Ⅱ Pause':'▶ Play'
 $('joints').innerHTML=q.map((a,i)=>'<div><small>J'+(i+1)+'</small>'+(a*180/Math.PI).toFixed(1)+'°</div>').join('')
 const rows=data.rows.filter(r=>r.time<=t),events=data.events.filter(e=>e.t<=t)
 let key=rows.length+'/'+events.length
 if(key===stamp)return
 stamp=key
 $('photo').src=data.photos[rows.length]
 $('frame').textContent='FRAME '+String(rows.length).padStart(2,'0')
 $('yield').textContent=rows.filter(r=>r.valid).length+' / 6 VERIFIED'
 $('rows').innerHTML=rows.map(r=>'<tr><td>'+r.tx+'</td><td>'+r.name+'</td><td>'+r.route+'</td><td>'+fmt(r.pick_mm)+' mm</td><td>'+fmt(r.verify_mm)+' mm</td><td class="'+(r.valid?'pass':'warn')+'">'+(r.valid?'Pass':'Hold')+'</td></tr>').join('')||'<tr><td colspan="6" class="empty">Waiting for verified placement</td></tr>'
 $('events').innerHTML=events.reverse().map(e=>'<div><span>'+fmt(e.t)+'s</span><b>'+e.kind+'</b> '+e.text+'</div>').join('')
}
function animate(time){
 if(active&&data){t=Math.min(data.duration,t+Math.min(120,time-prev)*parseFloat($('speed').value)/1000);if(t>=data.duration)active=false;dirty=true}
 if(dirty){dirty=false;paint()}
 prev=time;requestAnimationFrame(animate)
}
async function load(){
 if(pending)return
 pending=true;active=false
 for(const id of ['run','scenario','method','seed','play','seek','export','home'])$(id).disabled=true
 $('notice').textContent='Computing inspection and motion plan…'
 try{
  const seed=$('seed').value,scenario=$('scenario').value,method=$('method').value
  if(offline)data=offline[scenario+'|'+method]
  else{
   const res=await fetch('/simulate?'+new URLSearchParams({seed,scenario,method}))
   if(!res.ok)throw Error('Select a whole seed from 0 to 99999 and check the Python server.')
   data=await res.json()
  }
  t=0;stamp='';$('seek').max=data.duration
  $('vision').innerHTML=[['Detected',data.detected+' / 6'],['PnP inliers',data.stats.inliers+' / 32'],['Fit RMSE',fmt(data.stats.fit_px)+' px'],['Check RMSE',fmt(data.stats.check_mm)+' mm']].map(([a,b])=>'<div><small>'+a+'</small>'+b+'</div>').join('')
  active=true;dirty=true
 }catch(e){$('notice').textContent=e.message}
 finally{pending=false;for(const id of ['run','scenario','method','seed','play','seek','export','home'])$(id).disabled=!!offline&&id==='seed'}
}
$('run').onclick=load
$('home').onclick=()=>{active=false;t=0;dirty=true}
$('play').onclick=()=>{if(!data)return;if(t>=data.duration)t=0;active=!active;dirty=true}
$('seek').oninput=()=>{active=false;t=+$('seek').value;dirty=true}
$('export').onclick=()=>{
 if(!data)return
 const {photos,...trace}=data
 let a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(trace,null,2)],{type:'application/json'}))
 a.download='VP-'+data.seed+'-'+data.scenario+'-'+data.method+'.json';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
window.onresize=()=>dirty=true
async function boot(){
 try{draw=(await import('./scene.js')).build()}catch(e){$('canvas').textContent='Enable WebGL 2 for the robot view. Camera and timeline are available.'}
 requestAnimationFrame(animate);load()
}
boot()
