const $=s=>document.querySelector(s), $$=s=>document.querySelectorAll(s)
const paths={
 menu:'M3 6h18M3 12h18M3 18h18',x:'M6 6l12 12M6 18L18 6',
 sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
 moon:'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
 video:'M4 5h10q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM16 10l6-4v12l-6-4',
 audio:'M8 17V5l13-3v13M8 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 15a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 image:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2ZM3 18l6-6 4 4 3-3 5 5M17 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
 down:'M6 9l6 6 6-6',sliders:'M3 7h3m4 0h11M3 17h11m4 0h3M10 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 link:'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2',
 save:'M12 3v12m-5-5 5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
 paste:'M9 5H6q-2 0-2 2v13q0 2 2 2h12q2 0 2-2V7q0-2-2-2h-3M9 3h6v4H9Z'
}
const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`
$$('[data-i]').forEach(i=>i.outerHTML=icon(i.dataset.i))
const brands={
 YouTube:'<rect y="4" width="24" height="16" rx="5" fill="#ff173b"/><path d="M10 8l7 4-7 4" fill="white"/>',
 Instagram:'<linearGradient id="ig" x2=".75" y2="1"><stop stop-color="#7351fa"/><stop offset=".5" stop-color="#fa2682"/><stop offset="1" stop-color="#ffbf43"/></linearGradient><rect width="24" height="24" rx="7" fill="url(#ig)"/><g stroke="white" stroke-width="1.9" fill="none"><rect x="4" y="4" width="16" height="16" rx="5"/><circle cx="12" cy="12" r="4"/></g><circle cx="17" cy="7" r="1.2"/>',
 X:'<path d="M2 2h6l6 8 7-8h2l-8 9 8 11h-6l-6.5-9L3 22H1l8.5-10L2 2m3 1.6L18 20.4h2L7 3.6Z" fill-rule="evenodd"/>',
 Reddit:'<circle cx="12" cy="12" r="12" fill="#ff5016"/><path stroke="white" fill="none" d="M12 10l1.5-6 4 1"/><circle cx="18" cy="5" r="1.6"/><circle cx="5" cy="12" r="2"/><circle cx="19" cy="12" r="2"/><ellipse cx="12" cy="14" rx="8" ry="5.6"/><g fill="#ff5016"><circle cx="9" cy="13" r="1.2"/><circle cx="15" cy="13" r="1.2"/></g><path d="M9 16q3 2 6 0" fill="none" stroke="#ff5016"/>',
 TikTok:'<defs><path id="t" d="M13 2h4q.5 5 5 5v4q-3 0-5-2v7a7 7 0 1 1-8-7v4a3 3 0 1 0 4 3Z"/></defs><use href="#t" x="-1" y="-1" fill="#00f5ec"/><use href="#t" x="1" y="1" fill="#ff174c"/><use href="#t"/>'
}
$('#logos').innerHTML=Object.entries(brands).map(([name,svg])=>`<span class="platform"><svg viewBox="0 0 24 24" aria-hidden="true" fill="white">${svg}</svg>${name}</span>`).join('')+'<span class="platform">+ more</span>'
function theme(light){
 document.body.classList.toggle('light',light)
 $('#theme').innerHTML=icon(light?'moon':'sun')
 try{localStorage.theme=light?'light':'dark'}catch{}
 scene()
}
try{theme(localStorage.theme==='light')}catch{theme(false)}
$('#theme').onclick=()=>theme(!day)
$('#menu').onclick=()=>$('#menu').setAttribute('aria-expanded',$('nav').classList.toggle('open'))
$('nav').onclick=()=>{if($('nav').classList.contains('open'))$('#menu').click()}
async function api(path,body){
 const r=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 const data=await r.json().catch(()=>({error:'Service unavailable. Try again.'}))
 if(!r.ok||data.error)throw Error(data.error||'Please try again.')
 return data
}
const formats={video:['Best quality','2160p','1080p','720p','480p','360p'],audio:['MP3 320k','MP3 192k','MP3 128k'],image:['Original']}
let type='video',user=null,job=null,busy=false
const quality=$('select'),url=$('#url'),dialog=$('dialog')
function choose(t,q){
 type=t
 $$('[data-type]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.type===t))
 quality.replaceChildren(...formats[t].map(v=>new Option(v,v)))
 if(formats[t].includes(q))quality.value=q
 quality.disabled=t==='image'
 quality.onchange()
}
quality.onchange=()=>$('#quality span').textContent=quality.value
$$('[data-type]').forEach(b=>b.onclick=()=>{if(type!==b.dataset.type)choose(b.dataset.type)})
choose(type)
url.oninput=()=>{
 if(/\.(png|jpe?g|webp|avif|gif)([?#]|$)/i.test(url.value))choose('image')
 $('#paste').innerHTML=url.value?icon('x'):icon('paste')+'Paste'
 $('#paste').setAttribute('aria-label',url.value?'Clear link':'Paste link')
 if(!busy)$('#status').hidden=true
}
url.oninput()
$('#paste').onclick=async()=>{
 try{url.value=url.value?'':(await navigator.clipboard.readText()).trim();url.oninput()}
 catch{url.placeholder='Paste manually here';statusText('Clipboard unavailable. Paste the link manually.')}
 url.focus()
}
function statusText(message,pct,ready=false){
 $('#status').hidden=false
 $('#message').textContent=message
 $('#file').hidden=!ready
 $('#stop').hidden=!busy||!job
 const bar=$('progress')
 bar.hidden=!busy
 if(pct)bar.value=pct
 else bar.removeAttribute('value')
}
function lock(value){
 busy=value
 $('#account').disabled=value
 $$('#download button:not(#stop),#url,select').forEach(el=>el.disabled=value)
 quality.disabled=value||type==='image'
 $('#go').innerHTML=icon('save')+(busy?'Working…':'Download')
}
$('#stop').onclick=async()=>{
 try{await api('cancel/'+job,{})}catch(e){statusText(e.message)}
}
function remember(value){
 try{
  if(value)sessionStorage.downy=JSON.stringify(value)
  else sessionStorage.removeItem('downy')
 }catch{}
}
async function processDownload(existing){
 if(busy)return
 job=existing;lock(true);statusText(existing?'Restoring download…':'Checking the link…')
 try{
  if(!job)job=(await api('jobs',{url:url.value.trim(),type,quality:quality.value})).id
  remember({job,type,quality:quality.value})
  while(true){
   const data=await api('jobs/'+job)
   if(data.state==='done'){
    lock(false);$('#file').href='/api/file/'+job
    statusText('Your file is ready.',100,true);break
   }
   if(data.state==='error')throw Error(data.message)
   statusText(data.message,data.progress)
   await new Promise(resolve=>setTimeout(resolve,800))
  }
 }catch(e){remember(null);lock(false);statusText(e.message)}
}
$('#download').onsubmit=e=>{e.preventDefault();processDownload(null)}
function account(data){
 user=data.user
 $('#account').textContent=user?user.name.slice(0,10):'Sign in'
 if(!busy)choose(user?.type||'video',user?.quality)
}
api('me').then(data=>{
 account(data)
 try{
  const saved=JSON.parse(sessionStorage.downy)
  if(saved&&/^[a-zA-Z0-9_-]{32}$/.test(saved.job)){
   choose(saved.type,saved.quality)
   processDownload(saved.job)
  }
 }catch{}
}).catch(()=>statusText('Cannot reach Downy. Check that the server is running and refresh.'))
$('#close').onclick=()=>dialog.close()
$('#privacy').onclick=()=>{
 $('#modal').innerHTML='<h2>Privacy</h2><p>Downy stores your theme on this device and uses a session cookie to associate downloads with your browser. Account data includes your username, password hash, display name and saved preferences.</p><p>Links go to the server and the source site for processing. Temporary files expire after processing. Avoid links with private tokens. You can delete your account from your profile.</p>'
 dialog.showModal()
}
$('#account').onclick=()=>show(user?'profile':'login')
function show(mode){
 const profile=mode==='profile',login=mode==='login',remove=mode==='delete'
 const title={profile:'Your profile',login:'Sign in',register:'Create account',delete:'Delete account'}[mode]
 $('#modal').innerHTML=`<h2>${title}</h2><form>
 ${profile?'<label>Display name<input name="display" maxlength="30" required></label><p id="prefs"></p>':`
 ${remove?'<p>Your account and preferences will be permanently removed. Enter your password to confirm.</p>':'<label>Username<input name="username" autocomplete="username" required minlength="3" maxlength="32" pattern="[a-zA-Z0-9_]+" placeholder="Letters, numbers or underscores"></label>'}
 <label>Password<input type="password" name="password" required autocomplete="${login||remove?'current':'new'}-password" minlength="12" maxlength="128" placeholder="At least 12 characters"></label>`}
 <div id="notice" role="status"></div><button class="primary">${profile?'Save profile and preferences':title}</button>
 <button type="button" id="switch">${profile?'Sign out':remove?'Cancel':login?'New to Downy? Create account':'Already registered? Sign in'}</button>
 ${profile?'<button type="button" id="remove">Delete account</button>':''}</form>`
 if(profile){
  $('[name=display]').value=user.name
  $('#prefs').textContent='@'+user.username+' · Save current defaults: '+type+' / '+quality.value
  $('#remove').onclick=()=>show('delete')
 }
 const form=$('dialog form')
 async function send(path,body){
  const notice=$('#notice')
  try{
   form.querySelectorAll('button').forEach(b=>b.disabled=true)
   account(await api(path,body))
   dialog.close()
   if(path!=='profile'&&!busy){remember(null);$('#status').hidden=true}
  }catch(e){notice.textContent=e.message}
  finally{form.querySelectorAll('button').forEach(b=>b.disabled=false)}
 }
 $('#switch').onclick=()=>profile?send('logout',{}):show(remove?'profile':login?'register':'login')
 form.onsubmit=e=>{
  e.preventDefault()
  send(mode,{...Object.fromEntries(new FormData(form)),type,quality:quality.value})
 }
 if(!dialog.open)dialog.showModal()
 $('dialog input').focus()
}
