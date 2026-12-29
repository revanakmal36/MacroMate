import {lang,locale,words} from './language.js?v=v4-2';
import {esc,notice} from './core.js?v=v4-2';

const STATE_KEY='mm-fasting-state';
const HIST_KEY='mm-fasting-history';

const MODES={
 '16:8':{hours:16,label_id:'IF 16:8',label_en:'IF 16:8',desc_id:'16 jam puasa · 8 jam makan',desc_en:'16h fast · 8h eating window'},
 '14:10':{hours:14,label_id:'IF 14:10',label_en:'IF 14:10',desc_id:'14 jam puasa · ramah pemula',desc_en:'14h fast · beginner-friendly'},
 'daily':{hours:13.5,label_id:'Puasa Harian',label_en:'Daily Fast',desc_id:'13,5 jam · Sahur → Maghrib',desc_en:'13.5h · Dawn to Sunset'},
};

function loadState(){
 try{return JSON.parse(localStorage.getItem(STATE_KEY)||'null')||{active:false,mode:'16:8',startMs:null}}
 catch{return {active:false,mode:'16:8',startMs:null}}
}
function saveState(s){try{localStorage.setItem(STATE_KEY,JSON.stringify(s))}catch{}}
function loadHistory(){
 try{return JSON.parse(localStorage.getItem(HIST_KEY)||'[]').slice(0,5)}
 catch{return []}
}
function pushHistory(entry){
 const list=[entry,...loadHistory()].slice(0,5);
 try{localStorage.setItem(HIST_KEY,JSON.stringify(list))}catch{}
}
function fmtClock(ms){
 const totalSec=Math.max(0,Math.floor(ms/1000));
 const h=Math.floor(totalSec/3600);
 const m=Math.floor((totalSec%3600)/60);
 const s=totalSec%60;
 return `${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
}
function fmtTimeShort(ms){
 return new Date(ms).toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Jakarta'});
}

let timerId=null;

export function mountFastingCard(container){
 if(!container)return;
 if(timerId){clearInterval(timerId);timerId=null}

 function draw(){
  if(!container.isConnected){if(timerId){clearInterval(timerId);timerId=null}return}
  const st=loadState();
  const mode=MODES[st.mode]||MODES['16:8'];
  const targetMs=mode.hours*3600*1000;
  const now=Date.now();
  const elapsed=st.active&&st.startMs?Math.max(0,now-st.startMs):0;
  const remaining=Math.max(0,targetMs-elapsed);
  const pct=st.active?Math.min(100,Math.round(100*elapsed/targetMs)):0;
  const reached=st.active&&elapsed>=targetMs;
  const endMs=st.startMs?st.startMs+targetMs:now+targetMs;
  const hist=loadHistory();

  container.innerHTML=`
   <div class="rowline">
    <div>
     <p class="eyebrow"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:4px"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>${words('Timer Puasa','Fasting Timer')}</p>
     <h2 style="margin:2px 0 0">${st.active?(reached?words('Target tercapai!','Goal reached!'):fmtClock(remaining)):(lang==='en'?mode.label_en:mode.label_id)}</h2>
    </div>
    <span class="badge">${st.active?`${pct}%`:words('Siap','Ready')}</span>
   </div>
   <div class="fasting-modes" role="group" aria-label="${words('Pilih pola puasa','Choose fasting plan')}">
    ${Object.entries(MODES).map(([k,m])=>`<button type="button" class="portion-chip ${st.mode===k?'active':''}" data-fmode="${k}">${esc(lang==='en'?m.label_en:m.label_id)}</button>`).join('')}
   </div>
   <p class="fine" style="margin:4px 0 8px">${st.active
    ? `${words('Mulai','Started')} <strong>${fmtTimeShort(st.startMs)}</strong> · ${words('Berjalan','Elapsed')} <strong>${fmtClock(elapsed)}</strong> · ${words('Target selesai','Ends')} <strong>${fmtTimeShort(endMs)}</strong>`
    : esc(lang==='en'?mode.desc_en:mode.desc_id)}</p>
   <div class="fasting-bar"><i style="width:${pct}%"></i></div>
   <div class="fasting-actions">
    ${st.active
     ? `<button type="button" class="btn" id="fast-stop">${words('Akhiri puasa','End fast')}</button><button type="button" class="ghost" id="fast-back1">${words('Mulai −1 jam','Started −1h')}</button>`
     : `<button type="button" class="btn" id="fast-start"><svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" style="vertical-align:-2px;margin-right:4px"><polygon points="6 4 20 12 6 20 6 4"/></svg>${words('Mulai puasa','Start fast')}</button>`}
   </div>
   ${hist.length?`<div class="fasting-hist"><small class="fine">${words('Riwayat terakhir:','Recent fasts:')} ${hist.slice(0,3).map(h=>`${esc(h.mode)} (${h.hours}j)`).join(' · ')}</small></div>`:''}
  `;

  container.querySelectorAll('[data-fmode]').forEach(b=>b.onclick=()=>{
   const next=loadState();
   next.mode=b.dataset.fmode;
   saveState(next);
   draw();
  });
  const startBtn=container.querySelector('#fast-start');
  if(startBtn)startBtn.onclick=()=>{
   const next=loadState();
   next.active=true;
   next.startMs=Date.now();
   saveState(next);
   notice(words('Timer puasa dimulai! Tetap jaga hidrasi air putih.','Fasting timer started! Stay hydrated with water.'));
   draw();
  };
  const backBtn=container.querySelector('#fast-back1');
  if(backBtn)backBtn.onclick=()=>{
   const next=loadState();
   if(next.active&&next.startMs){
    next.startMs-=3600*1000;
    saveState(next);
    draw();
   }
  };
  const stopBtn=container.querySelector('#fast-stop');
  if(stopBtn)stopBtn.onclick=()=>{
   const next=loadState();
   const hrs=next.startMs?Math.round(((Date.now()-next.startMs)/3600000)*10)/10:0;
   if(hrs>=0.5){
    pushHistory({mode:next.mode,hours:hrs,endedAt:new Date().toISOString()});
   }
   next.active=false;
   next.startMs=null;
   saveState(next);
   notice(words(`Puasa selesai (${hrs} jam). Selamat menikmati waktu makan!`,`Fast completed (${hrs}h). Enjoy your meal!`));
   draw();
  };
 }

 draw();
 timerId=setInterval(()=>{
  const st=loadState();
  if(st.active&&!document.hidden)draw();
 },1000);
}
