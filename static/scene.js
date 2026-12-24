// A seeded landscape, drawn at low resolution for crisp pixel edges.
const canvas=document.querySelector('canvas'), ctx=canvas.getContext('2d')
const still=document.createElement('canvas'), c=still.getContext('2d')
let stars=[],waves=[],W,H,day,seed
function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
function rect(x,y,w,h,color){
 c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),Math.ceil(w),Math.ceil(h))
}
function gradient(y,end,colors){
 const g=c.createLinearGradient(0,y,0,end)
 colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v))
 rect(0,y,W,end-y,g)
}
function pine(x,y,size,col){
 rect(x-size*.018,y-size*.8,size*.035,size*.8,col)
 for(let j=1;j<size*.92;j++){
  const width=.6+(.5+random()*.5)*j*.23*(1-(j%(size*.14))/(size*.32))
  rect(x-width,y-size+j,width*2,1,col)
  if(random()<.35)rect(x-width,y-size+j+1,width*2,1,col)
 }
}
function scene(){
 seed=99;stars=[];waves=[]
 day=document.body.classList.contains('light')
 const scale=Math.max(1.55,canvas.clientHeight/460)
 W=canvas.width=still.width=Math.ceil(canvas.clientWidth/scale)
 H=canvas.height=still.height=Math.ceil(canvas.clientHeight/scale)
 const lake=Math.round(H*.734),sun=W*.844,sy=lake-H*.202
 gradient(0,lake,day?['#79c6f5','#b1dbff','#d9eaff','#ffe6cf','#ffc79a']:['#080e23','#13214a','#343977','#865796','#fa8983','#ffcb88'])
 const glow=c.createRadialGradient(sun,sy,0,sun,sy,H*.42)
 glow.addColorStop(0,day?'#fffbd7':'#ffa764');glow.addColorStop(1,'#ff976000')
 rect(0,0,W,lake,glow)
 if(!day)for(let i=0;i<W*.32;i++){
  let x=Math.floor(random()*W),y=Math.floor(random()*lake*.8)
  if(y<H*.095||x>W*.21&&x<W*.79&&y>H*.214)continue
  rect(x,y,1,1,'rgba(230,245,255,'+random()*.8+')')
  if(i%14===0){stars.push([x,y]);rect(x-1,y,3,1,'#defaff80');rect(x,y-1,1,3,'#defaff80')}
 }
 // Streaks of sunset and banks of cumulus.
 for(let i=0;i<48;i++){
  const x=random()*W,y=lake*(.63+random()*.34),w=H*(.025+random()*.23)
  const col=day?'#ffffff77':y>lake*.8?'#ffb39399':'#ce85b44d'
  rect(x-w/2,y,w,random()*2,col)
  if(i%3===0)for(let j=0;j<12;j++){
   const a=random(),h=w*.13*Math.sin(a*Math.PI)*random()
   rect(x+w*(a-.5),y-h,w*.16,h,col)
  }
 }
 const radius=Math.min(W*.057,H*.047)
 for(let j=-Math.floor(radius);j<=radius;j++){
  const r=Math.sqrt(radius**2-j*j)
  if(j<radius*.45||j%5)rect(sun-r,sy+j,r*2,1,'#fff8d3')
 }
 for(let i=0;i<6;i++){
  const x=W*.12+random()*W*.09,y=H*(.51+random()*.076),s=i%2+1
  rect(x,y,s,1,'#272449');rect(x-s,y-1,s,1,'#272449');rect(x+s,y-1,s,1,'#272449')
 }
 gradient(lake,H,day?['#ffa887','#76b9dc','#538aba','#385880']:['#d77a94','#514b8a','#242955','#0a1227','#090f1c'])
 for(let i=0;i<2400;i++){
  const a=random(),y=lake+a*(H-lake),x=random()*W
  rect(x,y,random()*H*.04,1,random()<.5?'#ffbdbe20':'#22285a21')
  if(i<220){
   const u=sun+(random()-.5)*(radius*2+a*H*.22)
   rect(u,y,random()*radius,1,'rgba(255,221,154,'+(1-a)**4+')')
   waves.push([Math.round(u),Math.round(y),a])
  }
 }
 const colors=day?['#bc9bb2','#9586ad','#627aa2','#335580','#213e64']:['#ad6087','#784e87','#473b75','#262956','#111939']
 colors.forEach((color,k)=>{
  let jitter=0
  for(let x=0;x<W;x++){
   const t=x/W,d=Math.abs(t-.53)*2
   jitter=jitter*.96+(random()-.5)*2
   const rise=Math.sin(t*24+k*14)*.029+Math.sin(t*55+k*4)*.012+Math.sin(t*108+k)*.005
   const h=H*(.059-k*.04+d*(.11+k*.014)+rise)+jitter
   const base=lake+k*k*.003*H,top=base-h
   if(h<0)continue
   rect(x,top,1,Math.ceil(base)-Math.round(top),color)
   if(k>1&&random()<.42)pine(x,top+2,random()*k*H*.009+3,color)
   rect(x,base,1,h*.44+random()*3,color+'60')
  }
 })
 for(let i=0;i<370;i++)rect(random()*W,lake+random()*H*.2,random()*16,1,'#ffe2ec21')
 const front=day?'#122d49':'#080f20'
 for(let side of [0,1]){
  for(let x=0;x<W*.45;x++){
   const u=side?W-x-1:x,t=x/W
   const y=H*(.755+t*.95+.014*Math.sin(t*55))+random()*3
   rect(u,y,1,H,front)
   if(random()<.37)pine(u,y+4,(random()*.13+.02)*H*Math.exp(-t*8),front)
  }
  for(const [t,s] of [[.017,.41],[.062,.28],[.103,.19],[.147,.12],[.188,.08]]){
   pine(W*(side?1-t:t),H*(.8+t),H*s*(side?.87:1),front)
  }
 }
 paint(0)
}
function paint(time){
 ctx.drawImage(still,0,0)
 for(const [x,y] of stars){
  ctx.fillStyle='rgba(255,255,255,'+(.5+.5*Math.sin(x+time/800))+')'
  ctx.fillRect(x,y,1,1)
 }
 for(const [x,y,a] of waves){
  ctx.fillStyle='rgba(255,244,191,'+(1-a)**3*(.5+.5*Math.sin(y+time/470))+')'
  ctx.fillRect(x+Math.round(Math.sin(y+time/620)*4),y,5,1)
 }
}
new ResizeObserver(scene).observe(canvas)
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
setInterval(()=>{if(!document.hidden&&!reduced.matches)paint(performance.now())},120)
