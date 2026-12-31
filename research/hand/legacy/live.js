let sessions=[],lastState='',busy=false
function drawLab(){
 let s=sessions.find(x=>x.id===$('session').value)||sessions[0]
 if(!s)return
 let names={baseline:'01 Inspect baseline',search:'02 Revise policy',validation:'03 Retest on fresh samples'}
 let stages=(s.events||[]).map(e=>'<article style="padding:14px 0;border-top:1px solid #d6e5de"><h3>'+esc(names[e.stage]||e.stage||e.title)+'</h3><p>'+esc(e.change||e.action)+'</p><strong>'+esc(e.finding||e.conclusion)+'</strong><details><summary>JSON · '+(e.seeds||[]).length+' seeds</summary><pre>'+esc(JSON.stringify(e,null,2))+'</pre></details></article>').join('')
 let activity=(s.activity||[]).map(i=>i.message?esc(i.message):esc(i.command)+'\n'+esc(i.output)).join('\n\n')
 let ids=runs.filter(r=>r.session===s.id&&r.status==='completed').sort((a,b)=>a.id-b.id)
 let seeds=ids.length===2?(ids[0].seeds||[]).slice(0,ids[0].keep).filter(seed=>(ids[1].seeds||[]).slice(0,ids[1].keep).includes(seed)):[]
 let pair=seeds.length?'<div class="between"><h3>Same drop · Baseline on the left, candidate on the right</h3><select id="paired">'+seeds.map(n=>'<option>'+n+'</option>').join('')+'</select><button id="both">Play in sync</button></div><div class="grid gap"><video id="leftVid" muted playsinline controls></video><video id="rightVid" muted playsinline controls></video></div><p><small>Playback stops at ground contact. See run history below for frame-by-frame plots.</small></p>':''
 put('labdata','<p>'+pill(({ready:'Completed',running:'Running',completed:'Completed',failed:'Failed',timeout:'Timed out',stopped:'Stopped'})[s.status]||s.status)+' '+esc(s.id)+'</p>'+stages+pair+'<details><summary>Task instructions and public activity log</summary><pre style="max-height:400px;overflow:auto">'+esc(s.goal+'\n\n'+activity)+'</pre></details>')
 if(pair){
 let vids=[$('leftVid'),$('rightVid')]
 function setVideos(){vids.forEach((v,i)=>{v.preload='none';v.src='/api/video/'+ids[i].id+'/'+$('paired').value})}
 setVideos()
 $('paired').onchange=setVideos
 $('both').onclick=async()=>{
  $('both').disabled=true
  try{
   await Promise.all(vids.map(v=>new Promise((resolve,reject)=>{v.oncanplay=resolve;v.onerror=reject;v.load()})))
   await Promise.all(vids.map(v=>v.play()))
  }catch{alert('Video failed to load. Check ffmpeg')}finally{$('both').disabled=false}
 }
 }
}
async function sync(){
 if(busy)return
 busy=true
 try{
 let data=await get('sessions'),key=JSON.stringify(data)
 if(key!==lastState){
 let old=$('session').value
 let latest=data[0]?.id!==sessions[0]?.id
 sessions=data;lastState=key
 put('session',data.map(s=>'<option>'+esc(s.id)+'</option>').join(''))
 if(!latest&&old)$('session').value=old
 drawLab()
 }
 }finally{busy=false}
}
reload().then(sync);setInterval(sync,3500)
