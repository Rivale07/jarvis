// Hologramm von Jarvis (9a). Die Rechnung und das Zeichnen sind 1:1 aus docs/design/hologramm_vorlage.html
// (Thomas Attraktor, Choreografie "Welle", Funken, Spuren, Ausreisser, Funkeln, Lichtpulse, Gegenstroeme,
// Mikrowirbel, Kometen, Staub). Weggelassen: Demo Antworten, Knoepfe, Echtes Mikro, Info Text, Tasten 1 bis 5.
//
// Neu, nur zum Anschliessen:
//  - Zustand, Mikro Pegel und Woerter kommen von Jarvis (app.js ruft Holo.zustand, Holo.pegel, Holo.wort)
//  - Bildrate einstellbar und immer gleich (9b: in Ruhe nicht mehr weniger, das ruckelte), 0 = wie der Bildschirm.
//    Pause nur, wenn es nicht zu sehen ist (versteckt, minimiert, Leiste, Seite offen) oder beim Gamen
//  - Spur und Kometenschweif rechnen mit der Zeit statt pro Bild, damit sie bei weniger Bildern gleich lang sind
//  - "sucht" und "pausiert" haben keine eigene Form in der Vorlage: fest Scanner und Gedimmt (Olivers Wahl 9b)
//  - zeichnet entweder gross (#holo) oder in die Vorschau der Einstellungen (#holo-klein), nie beides
//
// Schnittstelle: window.Holo = { zustand, vorschau, pegel, wort, tippen, bildrate, laufen, an, ziel, beiKlick, platz }
{
const TAU=Math.PI*2,PI=Math.PI,$=id=>document.getElementById(id);
let cv=$('holo'),ctx=cv.getContext('2d');
let W=0,H=0,DPR=1,CX=0,CY=0,R=100;
const rgba=(c,a)=>`rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a<0?0:a>1?1:a})`;
const mix=(a,b,f)=>[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,a[2]+(b[2]-a[2])*f];
const clamp=(v,a,b)=>v<a?a:v>b?b:v,rnd=()=>Math.random(),sstep=x=>{x=clamp(x,0,1);return x*x*(3-2*x);};
const ease=p=>p<.5?4*p*p*p:1-Math.pow(-2*p+2,3)/2;
const hash=(a,b)=>{const x=Math.sin(a*127.1+b*311.7)*43758.5453;return x-Math.floor(x);};

/* ---------- Attraktoren ---------- */
function integrate(fn,p0,dt,skip,L,every,map){const out=new Float32Array(L*3);let[x,y,z]=p0;
 const step=()=>{const k1=fn(x,y,z),k2=fn(x+k1[0]*dt/2,y+k1[1]*dt/2,z+k1[2]*dt/2),k3=fn(x+k2[0]*dt/2,y+k2[1]*dt/2,z+k2[2]*dt/2),k4=fn(x+k3[0]*dt,y+k3[1]*dt,z+k3[2]*dt);
  x+=dt/6*(k1[0]+2*k2[0]+2*k3[0]+k4[0]);y+=dt/6*(k1[1]+2*k2[1]+2*k3[1]+k4[1]);z+=dt/6*(k1[2]+2*k2[2]+2*k3[2]+k4[2]);};
 for(let k=0;k<skip;k++)step();for(let k=0;k<L;k++){for(let j=0;j<every;j++)step();const m=map(x,y,z);out[k*3]=m[0];out[k*3+1]=m[1];out[k*3+2]=m[2];}
 let mx=0,my=0,mz=0;for(let k=0;k<L;k++){mx+=out[k*3];my+=out[k*3+1];mz+=out[k*3+2];}mx/=L;my/=L;mz/=L;const rs=[];
 for(let k=0;k<L;k++){out[k*3]-=mx;out[k*3+1]-=my;out[k*3+2]-=mz;rs.push(Math.hypot(out[k*3],out[k*3+1],out[k*3+2]));}rs.sort((a,b)=>a-b);const s=1/rs[Math.floor(L*.985)];
 for(let k=0;k<L*3;k++)out[k]*=s;let len=0;for(let k=1;k<L;k++)len+=Math.hypot(out[k*3]-out[k*3-3],out[k*3+1]-out[k*3-2],out[k*3+2]-out[k*3-1]);return{p:out,n:L,seg:len/(L-1)};}
const ATT={
 thomas:()=>{const b=.18;return integrate((x,y,z)=>[Math.sin(y)-b*x,Math.sin(z)-b*y,Math.sin(x)-b*z],[.1,0,-.1],.04,500,16000,2,(x,y,z)=>[x,y,z]);}};
const CACHE={};

/* ---------- Farben: Aizawa, fest ---------- */
// sucht und pause: neu (Vorschlaege), gleiche Farbe
const B0=[105,175,255],PAL={idle:B0,listen:B0,think:B0,speak:B0,error:B0,sucht:B0,pause:B0};

/* ---------- Partikel ---------- */
const N=2000;
const PX=new Float32Array(N),PY=new Float32Array(N),VX=new Float32Array(N),VY=new Float32Array(N),SS=new Float32Array(N),DIR=new Int8Array(N),POP=new Float32Array(N),FL=new Float32Array(N);
const EJ=new Uint8Array(N),EOX=new Float32Array(N),EOY=new Float32Array(N),EAN=new Float32Array(N),EDS=new Float32Array(N),ESG=new Float32Array(N);let EJN=0,GA=0,ejT=0;
const SQ=new Float32Array(N),MG=new Float32Array(N),ELR=new Float32Array(N),HPX=new Float32Array(N),HPY=new Float32Array(N),PDP=new Float32Array(N);
const R1=new Float32Array(N),R2=new Float32Array(N),UX=new Float32Array(N),UY=new Float32Array(N),UZ=new Float32Array(N);
for(let i=0;i<N;i++){R1[i]=rnd();R2[i]=rnd();const z=rnd()*2-1,a=rnd()*TAU,r=Math.sqrt(1-z*z);UX[i]=Math.cos(a)*r;UY[i]=Math.sin(a)*r;UZ[i]=z;POP[i]=-9;}
let fx=0,fy=0,fz=0,fb=1;
const ET=new Float32Array(N),ED=new Float32Array(N),EX=new Float32Array(N),EY=new Float32Array(N),EZ=new Float32Array(N),EB=new Float32Array(N);let ausT=0,klT=0;
function ausreisser(i,t,dur,amp,dx,dy,dz,burst){if(ED[i]>0)return;ET[i]=t;ED[i]=dur;EX[i]=dx*amp;EY[i]=dy*amp;EZ[i]=dz*amp;EB[i]=burst;}
const GLT=new Float32Array(N).fill(-9),RVE=new Float32Array(N),OX=new Float32Array(N),OY=new Float32Array(N),OZ=new Float32Array(N);let glT=0,puT=0,coT=0,swT=0,rvT=0;const PULS=[],COM=[],SWR=[],GLL=[];
const DUST=Array.from({length:70},()=>({x:(Math.random()*2-1)*1.7,y:(Math.random()*2-1)*1.3,z:(Math.random()*2-1)*1.7,vx:(Math.random()-.5)*.03,vy:(Math.random()-.5)*.03,vz:(Math.random()-.5)*.03,p:Math.random()*6.3}));
const S={t:0,lv:0,env:0,kick:0,flowSpeak:false,wordT:-9,flow:.55};
let prevS='idle',curS='idle',tS=-99;const TD=1.9;
const prog=()=>clamp((S.t-tS)/TD,0,1);

/* ---------- sucht und pausiert (neu, nur Effekte der Vorlage) ---------- */
// sucht "Scanner":    Form wie in Ruhe, das Scanband von "Denkt" faehrt durch, ruhiger Fluss, dreimal so viele Lichtpulse
// pausiert "Gedimmt": Form wie in Ruhe, gedimmt, fast stehender Fluss, wenige Effekte
const VOR_FLOW={sucht:.45,pause:.1};
const VOR_M={sucht:1.4,pause:.35};

/* ---------- Choreografie Welle ---------- */
const rotXZ=(a)=>{const c=Math.cos(a),s=Math.sin(a),x=fx*c-fz*s,z=fx*s+fz*c;fx=x;fz=z;};
const STY=[
{key:'welle',name:'Welle',sub:'Übergang: Lichtfront von oben',
 delay:true,
 f(s,i,x,y,z,t){const lv=S.lv;fx=x;fy=y;fz=z;fb=1;const r=Math.hypot(x,z);
  if(s==='listen'){const w=Math.sin(y*9+t*8);fb=1+lv*1.8*Math.max(0,w);const m=1.15+lv*.22*w;fx*=m;fz*=m;fy*=.72;}
  else if(s==='think'){const bp=((t*1.1)%2.6)-1.3;fb=.75+1.6*Math.exp(-((y-bp)**2)/.008);}
  else if(s==='speak'){const m=1+S.env*.14*Math.sin(r*12-t*14);fx*=m;fz*=m;fb=1+S.env*.8;}
  else if(s==='error'){fy=y*.07+.45;fx*=1.2;fz*=1.2;fb=.35;}
  else if(s==='sucht'){const bp=((t*.8)%2.6)-1.3;fb=.85+1.4*Math.exp(-((y-bp)**2)/.008);}
  else if(s==='pause'){fb=.4;}},
 tr(i,x,y,z,X){fb+=X*1.6;fy-=X*.06;}}];
const FLOW={idle:.28,listen:.45,think:1.9,speak:.7,error:.07};
const flowOf=s=>s==='sucht'||s==='pause'?VOR_FLOW[s]:FLOW[s];
const VARS=[{att:'thomas',st:STY.find(x=>x.key==='welle')}];

/* ---------- Sprite ---------- */
const spr=document.createElement('canvas'),sp2=document.createElement('canvas');spr.width=spr.height=sp2.width=sp2.height=32;let sprK='';
function paintSpr(c){const k=(c[0]|0)+','+(c[1]|0)+','+(c[2]|0);if(k===sprK)return;sprK=k;
 for(const[cvv,col]of[[spr,c],[sp2,mix(c,[255,255,255],.55)]]){const g=cvv.getContext('2d');g.clearRect(0,0,32,32);const gr=g.createRadialGradient(16,16,0,16,16,16);
  gr.addColorStop(0,rgba(mix(col,[255,255,255],.55),1));gr.addColorStop(.09,rgba(mix(col,[255,255,255],.3),1));gr.addColorStop(.14,rgba(col,1));gr.addColorStop(.2,rgba(col,.28));gr.addColorStop(.3,rgba(col,.04));gr.addColorStop(1,rgba(col,0));g.fillStyle=gr;g.fillRect(0,0,32,32);}}
function glow(x,y,r,a,c){if(a<=0||r<=0)return;const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,rgba(c,a));g.addColorStop(.4,rgba(c,a*.35));g.addColorStop(1,rgba(c,0));ctx.globalAlpha=1;ctx.fillStyle=g;ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fill();}

/* ---------- Laden ---------- */
let vi=0,VA=null,CUR=null;
function load(i){vi=(i+VARS.length)%VARS.length;VA=VARS[vi];if(!CACHE[VA.att])CACHE[VA.att]=ATT[VA.att]();CUR=CACHE[VA.att];
 for(let k=0;k<N;k++){SS[k]=rnd()*(CUR.n-1);DIR[k]=rnd()<.5?1:-1;EJ[k]=0;}EJN=0;
 rotX=.5;rotY=.6;spinV=0;}

/* ---------- Groesse: die Form sitzt in einem Platzhalter der Oberflaeche (#holo-platz) ---------- */
function setCSS(c){const r=document.documentElement.style,s=`${c[0]|0},${c[1]|0},${c[2]|0}`;r.setProperty('--c',`rgb(${s})`);r.setProperty('--ca',`rgba(${s},.35)`);r.setProperty('--cb',`rgba(${s},.08)`);}
let rotY=0,rotX=.35,spinV=0,lastDrag=-9;
function resize(){DPR=Math.min(2,window.devicePixelRatio||1);
 const gross=cv.id==='holo',cr=cv.getBoundingClientRect();
 W=gross?innerWidth:Math.max(1,cr.width);H=gross?innerHeight:Math.max(1,cr.height);
 cv.width=Math.round(W*DPR);cv.height=Math.round(H*DPR);ctx.setTransform(DPR,0,0,DPR,0,0);
 // Gross sitzt die Form im Platzhalter der Oberflaeche (#holo-platz, etwa die halbe Fensterhoehe), in der Vorschau mittig
 const pl=gross?$('holo-platz'):null,r=pl?pl.getBoundingClientRect():null;
 if(r&&r.width>0&&r.height>0){CX=r.left+r.width/2;CY=r.top+r.height/2;R=Math.max(40,Math.min(r.width*.36,r.height*.36));}
 else{CX=W/2;CY=H/2;R=Math.max(30,Math.min(W*.3,H*.3));}}
addEventListener('resize',resize);
if(window.ResizeObserver){const ro=new ResizeObserver(()=>resize());const pl=$('holo-platz');if(pl)ro.observe(pl);}
function setState(s){if(s===curS)return;if(prog()>=.5)prevS=curS;curS=s;tS=S.t;}

/* ---------- Pegel vom Mikro (kommt von Jarvis statt aus dem Browser) ---------- */
let micLv=0,micT=-9;

/* ---------- Maus ---------- */
const M={x:-9999,y:-9999,px:-9999,py:-9999,in:false,down:false,vx:0,vy:0,sp:0,drag:false,ddx:0,ddy:0};let dr=null;
const pos=ev=>{const r=cv.getBoundingClientRect();return[ev.clientX-r.left,ev.clientY-r.top];};
function mausAn(c){
c.addEventListener('pointermove',ev=>{if(ev.currentTarget!==cv)return;const[x,y]=pos(ev);if(!M.in){M.px=x;M.py=y;}M.x=x;M.y=y;M.in=true;
 if(dr){if(!dr.moved&&Math.abs(x-dr.sx)+Math.abs(y-dr.sy)>6)dr.moved=true;if(dr.moved){M.drag=true;M.ddx+=x-dr.x;M.ddy+=y-dr.y;wecken();}dr.x=x;dr.y=y;}});
c.addEventListener('pointerdown',ev=>{if(ev.button!==0||ev.currentTarget!==cv)return;const[x,y]=pos(ev);M.x=x;M.y=y;M.in=true;M.down=true;dr={x,y,sx:x,sy:y,moved:false,v:0};try{cv.setPointerCapture(ev.pointerId);}catch(_){}});
// Klick aufs Hologramm: nur gross (in der Vorschau ist es nur eine Vorschau)
c.addEventListener('pointerup',ev=>{M.down=false;if(dr&&dr.moved){lastDrag=S.t;}else if(dr&&cv.id==='holo'){const[x,y]=pos(ev);if(Math.hypot(x-CX,y-CY)<R*1.3&&Holo.beiKlick)Holo.beiKlick();}M.drag=false;dr=null;});
c.addEventListener('pointerleave',()=>{if(!dr)M.in=false;});}
mausAn(cv);{const k=$('holo-klein');if(k)mausAn(k);}

/* ---------- Bildrate, Pause ---------- */
// REF: so viele Bilder pro Sekunde hatte die Vorlage im Browser (Bildschirm). Die Spur verblasst mit der Zeit
// so, wie sie es dort pro Bild tat, und der Kometenschweif ist gleich lang, auch bei weniger Bildern.
// 9b: eine Bildrate fuer alles (fps), 0 = jedes Bild des Bildschirms. Weniger Bilder in Ruhe ruckelte sichtbar.
let REF=60,refMess=[],fps=60,laeuft=true,an=true,rafId=0,lastDraw=0;
function wecken(){}
function plan(){if(!rafId&&laeuft&&an)rafId=requestAnimationFrame(tick);}
function tick(now){rafId=0;if(!laeuft||!an)return;
 if(refMess.length<40){refMess.push(now);if(refMess.length===40){const d=[];for(let k=1;k<40;k++)d.push(refMess[k]-refMess[k-1]);d.sort((a,b)=>a-b);REF=clamp(Math.round(1000/d[19]),30,360);}}
 // Feste Zielzeiten im Abstand 1000/fps, gezeichnet wird das erste Bild des Bildschirms ab einem halben Takt
 // davor. So stimmt der Schnitt genau (60 bei 180 Hz), statt durch Runden auf 45 bis 50 zu fallen (9b).
 if(fps>0&&fps<REF-2){
  if(now<naechstes-500/REF){plan();return;}
  const iv=1000/fps;naechstes=naechstes+iv<now?now+iv:naechstes+iv;
 }
 lastDraw=now;frame(now);gezeichnet++;plan();}
let naechstes=0;
let gezeichnet=0;   // fuer die Pruefung: so viele Bilder wurden gezeichnet (Holo.gezaehlt)

/* ---------- Schleife ---------- */
let last=performance.now(),cssT=0;
function frame(now){const dt=Math.min(.05,(now-last)/1000);last=now;S.t+=dt;const t=S.t,st=VA.st;
 const p=prog(),pe=ease(p),X=Math.sin(PI*p);
 const col=mix(mix(PAL[prevS],PAL[curS],pe),[255,255,255],X*.05);S.acc=col;cssT-=dt;if(cssT<0){cssT=.1;setCSS(col);}
 S.env*=Math.exp(-dt*4.5);if(curS==='speak'&&!S.flowSpeak&&(t-S.wordT)>.36+hash(Math.floor(t*3),2)*.2){S.env=1;S.wordT=t;}const sim=x=>Math.max(0,Math.sin(x*7)*.5+Math.sin(x*13.7)*.3+Math.sin(x*3.1)*.4);
 // Hoert zu: echter Pegel vom Mikro (wie "Echtes Mikro" der Vorlage: min(1, Pegel*7)). Kommt keiner, ruhig
 let tg=0;if(curS==='listen')tg=(t-micT<.5)?Math.min(1,micLv*7):0;else if(curS==='speak'&&!S.flowSpeak)tg=sim(t*1.3)*.6;
 S.lv+=(tg-S.lv)*Math.min(1,dt*(tg>S.lv?14:6));S.kick*=Math.exp(-dt*4);
 const rate=(flowOf(prevS)+(flowOf(curS)-flowOf(prevS))*pe)*(1+S.kick*.6)*(1+X*.6);
 const vx=(M.x-M.px)/Math.max(dt,.001),vy=(M.y-M.py)/Math.max(dt,.001);M.px=M.x;M.py=M.y;if(M.in){M.vx+=(vx-M.vx)*.35;M.vy+=(vy-M.vy)*.35;}else{M.vx*=.8;M.vy*=.8;}M.sp=Math.hypot(M.vx,M.vy);
 if(M.drag){rotY+=M.ddx*.008;rotX=clamp(rotX+M.ddy*.008,-1.4,1.4);if(dr)dr.v=M.ddx*.008/Math.max(dt,.001)*.5;lastDrag=t;}
 spinV=0;
 const cY=Math.cos(rotY),sY=Math.sin(rotY),cX=Math.cos(rotX),sX=Math.sin(rotX),sc=R*1.2,F3=4.5;
 paintSpr(col);
 // Spur: pro Bild der Vorlage (REF) verblasste sie um .22+X*.2, hier gleich viel pro Zeit
 const fa=.22+X*.2,faT=1-Math.pow(1-fa,dt*REF);
 ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;ctx.fillStyle=`rgba(1,4,10,${faT})`;ctx.fillRect(0,0,W,H);
 ctx.globalCompositeOperation='lighter';
 glow(CX,CY,R*(1.6+S.lv*.5+X*.3),.08+S.lv*.1+X*.04+S.kick*.06,col);
 // Position einer Bahnstelle durch die ganze Choreografie
 const solve=(i,x,y,z,pp)=>{st.f(prevS,i,x,y,z,t);const ax=fx,ay=fy,az=fz,ab=fb;st.f(curS,i,x,y,z,t);fx=ax+(fx-ax)*pp;fy=ay+(fy-ay)*pp;fz=az+(fz-az)*pp;fb=ab+(fb-ab)*pp;
  const Xi=Math.sin(PI*clamp(pp,0,1));if(Xi>.001&&p<1)st.tr(i,x,y,z,Xi);};
 const ppOf=y=>st.delay?ease(clamp((p*1.55-(y+1.1)/2.2*.55),0,1)):pe;
 // feine Spur der Bahn, mitverformt
 ctx.strokeStyle=rgba(col,.04+X*.02);ctx.lineWidth=1;ctx.beginPath();const pp2=new Path2D();let pin=false;
 for(let k=0;k<CUR.n;k+=5){const i=(k>>9)%N;solve(i,CUR.p[k*3],CUR.p[k*3+1],CUR.p[k*3+2],ppOf(CUR.p[k*3+1]));
  const X1=fx*cY+fz*sY,Z1=-fx*sY+fz*cY,Y1=fy*cX-Z1*sX,Z2=fy*sX+Z1*cX,s=F3/(F3+Z2),x=CX+X1*s*sc,y=CY+Y1*s*sc;k?ctx.lineTo(x,y):ctx.moveTo(x,y);
  let ins=false;for(const q of PULS){if(Math.abs(k-q.pos)<q.len){ins=true;break;}}if(ins){pin?pp2.lineTo(x,y):pp2.moveTo(x,y);}pin=ins;}
 ctx.stroke();ctx.strokeStyle=rgba(mix(col,[255,255,255],.3),.4);ctx.lineWidth=1.4;ctx.stroke(pp2);
 // zufällige Ausreisser: einzelne Funken und ganze Strähnen
 {const sr=(curS==='think'?9:curS==='listen'?3+S.lv*10:curS==='speak'?4+S.env*14:curS==='error'?2:curS==='pause'?.8:1.6)*(1+X*2),kr=(curS==='think'?1.6:curS==='speak'?.8+S.env*2:curS==='error'?.5:curS==='pause'?.15:.35)*(1+X*2);
  ausT+=dt*sr;while(ausT>1){ausT--;const i=(rnd()*N)|0,u=[UX[(i*7)%N],UY[(i*7)%N],UZ[(i*7)%N]];const er=curS==='error';ausreisser(i,t,.5+rnd()*1.1,.15+rnd()*.4,er?u[0]*.3:u[0],er?.9:u[1],er?u[2]*.3:u[2],rnd()<.4?2.5:0);}
  klT+=dt*kr;while(klT>1){klT--;const s0=rnd()*CUR.n,w=40+rnd()*120,j=(rnd()*N)|0,dx=UX[j],dy=UY[j],dz=UZ[j],amp=.18+rnd()*.35,dur=.8+rnd()*1.2;
   for(let i=0;i<N;i++)if(Math.abs(SS[i]-s0)<w)ausreisser(i,t+Math.abs(SS[i]-s0)/w*.25,dur,amp*(1-Math.abs(SS[i]-s0)/w*.5),dx,dy,dz,1.5);}}
 // weitere Zufälle: Funkeln, Lichtpulse, Kometen, Mikrowirbel, Gegenströme
 {const m=(curS==='sucht'||curS==='pause'?VOR_M[curS]:({idle:1,listen:1.6,think:3,speak:2,error:.4})[curS])*(1+X*1.5);
  const puF=curS==='sucht'?3/1.4:1,coF=1,coMax=3;
  glT+=dt*7*m;while(glT>1){glT--;GLT[(rnd()*N)|0]=t;}
  puT+=dt*.35*m*puF;while(puT>1){puT--;if(PULS.length<6*puF)PULS.push({s0:rnd()*CUR.n,d:rnd()<.5?-1:1,v:500+rnd()*900,len:60+rnd()*90,t0:t,life:1.4+rnd()*1.4,pos:-9999});}
  if(curS!=='error'){coT+=dt*.08*m*coF;while(coT>1){coT--;if(COM.length<coMax)COM.push({a:rnd()*TAU,r:1.35+rnd()*.45,ti:(rnd()-.5)*1.8,sp:(rnd()<.5?-1:1)*(1.1+rnd()*1.1),t0:t,life:2.4+rnd()*1.6,h:[]});}}
  swT+=dt*.25*m;while(swT>1){swT--;const j=(rnd()*N)|0;if(SWR.length<4)SWR.push({cx:OX[j],cy:OY[j],cz:OZ[j],t0:t,dur:1.4+rnd()*1.2,r:.2+rnd()*.15,pl:rnd()<.5,d:rnd()<.5?-1:1});}
  rvT+=dt*.15*m;while(rvT>1){rvT--;const s0=rnd()*CUR.n,w=60+rnd()*140,end=t+1.1+rnd()*.9;for(let i=0;i<N;i++)if(Math.abs(SS[i]-s0)<w)RVE[i]=end;}
  for(let k=PULS.length-1;k>=0;k--){const q=PULS[k],a=t-q.t0;if(a>q.life){PULS.splice(k,1);continue;}q.pos=q.s0+q.d*q.v*a;q.f=Math.sin(PI*a/q.life);}
  for(let k=SWR.length-1;k>=0;k--)if(t-SWR[k].t0>SWR[k].dur)SWR.splice(k,1);GLL.length=0;}
 const damp=Math.exp(-dt*4),hov=M.in&&!M.drag,fr=Math.floor(t*12),errW=(prevS==='error'?1-pe:0)+(curS==='error'?pe:0);
 for(let i=0;i<N;i++){let ek=0;if(ED[i]>0){const pp_=(t-ET[i])/ED[i];if(pp_>=1)ED[i]=0;else if(pp_>0)ek=Math.pow(Math.sin(PI*pp_),1.4);}
  let s=SS[i]+DIR[i]*rate*(.7+.6*R1[i])*(.75+.5*Math.sin(t*.35+R2[i]*40))*(1+EB[i]*ek)*(RVE[i]>t?-1:1)*dt/CUR.seg,n=CUR.n;
  if(s>n-1){s=n-1-(s-(n-1));DIR[i]=-1;}else if(s<0){s=-s;DIR[i]=1;}SS[i]=s;
  const k0=Math.floor(s),k1=Math.min(n-1,k0+1),fk=s-k0,P=CUR.p;
  const x=P[k0*3]+(P[k1*3]-P[k0*3])*fk+UX[i]*.018,y=P[k0*3+1]+(P[k1*3+1]-P[k0*3+1])*fk+UY[i]*.018,z=P[k0*3+2]+(P[k1*3+2]-P[k0*3+2])*fk+UZ[i]*.018;
  solve(i,x,y,z,ppOf(y));
  if(ek>0){fx+=EX[i]*ek;fy+=EY[i]*ek;fz+=EZ[i]*ek;fb+=ek*1.3;}
  fb*=.78+.44*(.5+.5*Math.sin(fx*2.1+t*.4)*Math.sin(fy*1.7-t*.33)*Math.sin(fz*2.3+t*.27));
  for(const q of PULS){const dd=Math.abs(SS[i]-q.pos);if(dd<q.len)fb+=1.7*(1-dd/q.len)*q.f;}
  for(const w of SWR){const dx=fx-w.cx,dy=fy-w.cy,dz=fz-w.cz,d=Math.hypot(dx,dy,dz);if(d<w.r){const pr=(t-w.t0)/w.dur,k=Math.pow(1-d/w.r,2)*Math.sin(PI*pr)*1.5*w.d,c=Math.cos(k),sn=Math.sin(k);
   if(w.pl){fx=w.cx+dx*c-dy*sn;fy=w.cy+dx*sn+dy*c;}else{fx=w.cx+dx*c-dz*sn;fz=w.cz+dx*sn+dz*c;}fb+=Math.abs(k)*.4;}}
  {const g=t-GLT[i];if(g<.35){const gk=Math.exp(-(((g-.08)/.07)**2));fb+=gk*2.6;if(gk>.45)GLL.push(i,gk);}}
  OX[i]=fx;OY[i]=fy;OZ[i]=fz;
  if(S.kick>.02){const m=1+S.kick*.08*Math.sin(fx*7+t*9)*Math.sin(fy*6-t*7);fx*=m;fy*=m;fz*=m;}
  const X1=fx*cY+fz*sY,Z1=-fx*sY+fz*cY,Y1=fy*cX-Z1*sX,Z2=fy*sX+Z1*cX,ps=F3/(F3+Z2),hx=CX+X1*ps*sc,hy=CY+Y1*ps*sc,dep=clamp((1-Z2)*.5,0,1);
  let vx=VX[i],vy=VY[i];const tx=hx,ty=hy,K=14;
  vx+=(tx-PX[i])*K*dt;vy+=(ty-PY[i])*K*dt;vx*=damp;vy*=damp;PX[i]+=vx*dt;PY[i]+=vy*dt;VX[i]=vx;VY[i]=vy;FL[i]*=Math.exp(-dt*5);
  if(errW>.3&&hash(i,fr)<errW*.12)continue;
  SQ[i]+=((EJ[i]?1:0)-SQ[i])*Math.min(1,dt*(EJ[i]?5:7));PDP[i]=dep;
  const b=fb+FL[i]*1.6,sz=1.05*(1+dep*1.4)*ps*(1+FL[i]*.3),al=(.16+.8*dep)*b*(1-SQ[i]);if(al<.01)continue;ctx.globalAlpha=al>1?1:al;ctx.drawImage(b>1.7?sp2:spr,PX[i]-sz*2,PY[i]-sz*2,sz*4,sz*4);}
 ctx.globalAlpha=1;
 // Funkeln: kurze Lichtkreuze
 {const wc=mix(col,[255,255,255],.5);ctx.strokeStyle=rgba(wc,1);ctx.lineWidth=1;for(let k=0;k<GLL.length;k+=2){const i=GLL[k],g=GLL[k+1],L=2+g*6;ctx.globalAlpha=g*.8;ctx.beginPath();ctx.moveTo(PX[i]-L,PY[i]);ctx.lineTo(PX[i]+L,PY[i]);ctx.moveTo(PX[i],PY[i]-L);ctx.lineTo(PX[i],PY[i]+L);ctx.stroke();}ctx.globalAlpha=1;}
 // Kometen ausserhalb der Form (Schweif: so lang wie 30 Bilder der Vorlage)
 const hMax=2*Math.max(4,Math.round(30*Math.min(1,1/(dt*REF||1))));
 for(let k=COM.length-1;k>=0;k--){const c=COM[k],a=t-c.t0;if(a>c.life){COM.splice(k,1);continue;}const an=c.a+c.sp*a,f=Math.sin(PI*a/c.life);
  let x=Math.cos(an)*c.r,y=Math.sin(an)*c.r*Math.sin(c.ti),z=Math.sin(an)*c.r*Math.cos(c.ti);const X1=x*cY+z*sY,Z1=-x*sY+z*cY,Y1=y*cX-Z1*sX,Z2=y*sX+Z1*cX,ps=F3/(F3+Z2),hx=CX+X1*ps*sc,hy=CY+Y1*ps*sc;
  c.h.push(hx,hy);while(c.h.length>hMax)c.h.splice(0,2);
  for(let j=2;j<c.h.length;j+=2){ctx.globalAlpha=f*(j/c.h.length)*.55;ctx.strokeStyle=rgba(col,1);ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(c.h[j-2],c.h[j-1]);ctx.lineTo(c.h[j],c.h[j+1]);ctx.stroke();}
  const hs=2.2;ctx.globalAlpha=f;ctx.drawImage(sp2,hx-hs*2,hy-hs*2,hs*4,hs*4);}
 // feiner Staub um das Hologramm
 for(const d of DUST){d.x+=d.vx*dt;d.y+=d.vy*dt;d.z+=d.vz*dt;if(Math.abs(d.x)>1.8)d.vx*=-1;if(Math.abs(d.y)>1.4)d.vy*=-1;if(Math.abs(d.z)>1.8)d.vz*=-1;
  const X1=d.x*cY+d.z*sY,Z1=-d.x*sY+d.z*cY,Y1=d.y*cX-Z1*sX,Z2=d.y*sX+Z1*cX,ps=F3/(F3+Z2);ctx.globalAlpha=(.08+.14*(.5+.5*Math.sin(t*1.3+d.p)))*(1-errW*.5);const sz=.8*ps;ctx.drawImage(spr,CX+X1*ps*sc-sz*2,CY+Y1*ps*sc-sz*2,sz*4,sz*4);}
 ctx.globalAlpha=1;
 ctx.globalCompositeOperation='source-over';
 M.ddx=0;M.ddy=0;}

/* ---------- Anschluss an Jarvis ---------- */
// Zustaende von Jarvis (backend/ablauf.py) auf die Zustaende der Vorlage
const ABB={wartet:'idle',hoert:'listen',folgefrage:'listen',erkennt:'think',denkt:'think',spricht:'speak',
  unterbrochen:'listen',kein_mikro:'error',getrennt:'error',sucht:'sucht',pausiert:'pause'};
let unterT=0;
window.Holo={
 beiKlick:null,
 zustand(z){clearTimeout(unterT);const s=ABB[z]||'idle';setState(s);S.flowSpeak=s==='speak';wecken();
  // unterbrochen: kurz "Hoert zu", dann Ruhe, falls Jarvis nichts anderes schickt
  if(z==='unterbrochen')unterT=setTimeout(()=>{if(curS==='listen')setState('idle');},1600);},
 vorschau(s){clearTimeout(unterT);setState(s);S.flowSpeak=false;wecken();},
 pegel(v){micLv=v;micT=S.t;},
 wort(){S.env=1;S.wordT=S.t;},
 tippen(staerke){S.kick=Math.min(1.2,S.kick+(staerke||.3));wecken();},
 bildrate(f){f=+f;fps=f>0?clamp(f,10,360):0;},
 bildschirmRate:()=>REF,
 bilderProSekunde(){return fps>0?Math.min(fps,REF):REF;},
 laufen(ja){ja=!!ja;if(ja===laeuft)return;laeuft=ja;if(ja){last=performance.now();plan();}},
 an(ja){an=!!ja;$('holo').style.display=an||cv.id!=='holo'?'':'none';if(an){resize();last=performance.now();plan();}},
 // Wohin gezeichnet wird: gross (#holo) oder in die Vorschau (#holo-klein). Die Form bleibt dieselbe.
 ziel(c){if(!c||c===cv)return;cv=c;ctx=c.getContext('2d');resize();
  for(let i=0;i<N;i++){PX[i]=CX+(PX[i]-CX)*.2;PY[i]=CY+(PY[i]-CY)*.2;}COM.length=0;ctx.fillStyle='#01040a';ctx.fillRect(0,0,W,H);},
 platz(){resize();},
 zustandJetzt:()=>curS,
 laeuftJetzt:()=>laeuft&&an,
 gezaehlt:()=>gezeichnet,
};

let v0=0;
resize();load(v0);
for(let i=0;i<N;i++){PX[i]=CX+(rnd()-.5)*W;PY[i]=CY+(rnd()-.5)*H;}
plan();
}
