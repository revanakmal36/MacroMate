import './tanya-gizi.js?v=v3-10';
import {tr,lang,locale,setLanguage} from './language.js?v=v3-10';
import {$,esc,fmt,nutrientText,today,defaultMealType,meals,sources,field,select,session,setSession,api,modal,close,notice,submit,dateText,cacheGet,cacheSet,cacheClearAll} from './core.js?v=v3-10';
import {openLog,reviewDraft,setScanProvider,prefetchCatalog,setRecentFoods} from './log.js?v=v3-10';
import {plannerScreen} from './planner.js?v=v3-10';
import {refreshReminder,reminderSettings} from './reminder.js?v=v3-10';
import {mountFastingCard} from './fasting.js?v=v3-10';
let day=today(),profile,serial=0,lastDashboard='',workoutState={goal:'',q:'',data:null},curBundle=null,lastResumeAt=0;
const words=(id,en)=>lang==='en'?en:id;
const routes={
  get hari(){return tr("Jurnal")},
  get menu(){return tr("Menu")},
  get olahraga(){return words("Olahraga","Workouts")},
  get profil(){return tr("Profil")},
  get sains(){return tr("Dasar ilmiah")}
};
const root=$('#app');
$('#close').onclick=close;
window.vibeFuelCloseDialog=()=>{const open=[...document.querySelectorAll('dialog[open]')];if(!open.length)return false;open[open.length-1].close();return true;};

function bundleKey(d=day,l=lang){return `bundle:${d}:${l}`}
function saveBundleCache(b,d=day,l=lang){
 if(!b)return;
 curBundle=b;
 cacheSet(bundleKey(d,l),b);
 if(b.profile)cacheSet('profile',b.profile);
}
function recomputeConsumed(daily){
 const sums={calories:0,carbs_g:0,protein_g:0,fat_g:0,fiber_g:0};
 for(const m of (daily.meals||[])){
  for(const i of (m.items||[])){
   sums.calories+=Number(i.calories||0);
   sums.carbs_g+=Number(i.carbs_g||0);
   sums.protein_g+=Number(i.protein_g||0);
   sums.fat_g+=Number(i.fat_g||0);
   sums.fiber_g+=Number(i.fiber_g||0);
  }
 }
 for(const k of Object.keys(sums))sums[k]=Math.round(sums[k]*100)/100;
 daily.consumed=sums;
}
function schedulePrefetch(){
 const run=()=>prefetchCatalog();
 if(typeof requestIdleCallback==='function')requestIdleCallback(run,{timeout:1500});
 else setTimeout(run,300);
}
function dashboardSkeleton(){
 root.innerHTML=`<div class="top"><div><div class="skel-line skel-sm"></div><div class="skel-line skel-lg"></div></div><div class="actions"><div class="skel-pill"></div><div class="skel-pill"></div></div></div>
 <section class="card skel-card" style="margin-bottom:14px"><div class="skel-line skel-full"></div></section>
 <section class="card skel-card" style="margin-bottom:18px"><div class="skel-line skel-xl"></div><div class="skel-line skel-full"></div></section>
 <div class="journal-grid"><div class="stack col-main"><section class="card skel-card"><div class="skel-line skel-md"></div><div class="skel-row"></div><div class="skel-row"></div><div class="skel-row"></div></section></div><aside class="stack col-side"><section class="card skel-card"><div class="skel-line skel-sm"></div><div class="skel-box"></div></section></aside></div>`;
}

// Dark mode toggle & persistence
const themeBtn=$('#theme-toggle');
function currentTheme(){return document.documentElement.dataset.theme==='dark'?'dark':'light'}
function applyTheme(mode,persist=true){
 const dark=mode==='dark';
 if(dark)document.documentElement.dataset.theme='dark';
 else delete document.documentElement.dataset.theme;
 if(persist)try{localStorage.setItem('macromate-theme',mode)}catch{}
 const meta=document.querySelector('meta[name=theme-color]');
 if(meta)meta.content=dark?'#111815':'#233c30';
 if(themeBtn){
  themeBtn.textContent=dark?'☀':'☾';
  const lbl=dark?words('Aktifkan mode terang','Switch to light mode'):words('Aktifkan mode gelap','Switch to dark mode');
  themeBtn.setAttribute('aria-label',lbl);
  themeBtn.title=lbl;
 }
 window.ReactNativeWebView?.postMessage(JSON.stringify({action:'theme',theme:mode}));
}
if(themeBtn)themeBtn.onclick=()=>applyTheme(currentTheme()==='dark'?'light':'dark',true);
applyTheme(currentTheme(),false);

const languageButton=$('#language'), languageMenu=$('#language-options');
function showLanguages(open){
 languageButton.setAttribute('aria-expanded',String(open));
 languageMenu.hidden=!open;
}
function updateHeader(){
 document.documentElement.lang=lang;
 document.title=lang==='en'?'MacroMate — Daily food journal':'MacroMate — Jurnal gizi harian';
 const label=lang==='en'?'Change language':'Ganti bahasa';
 languageButton.setAttribute('aria-label',label);languageButton.title=label;
 languageButton.firstElementChild.className='flag '+lang;
 languageMenu.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lang===lang)));
 $('#close').setAttribute('aria-label',lang==='en'?'Close':'Tutup');
 document.querySelector('.brand').setAttribute('aria-label',lang==='en'?'MacroMate, home':'MacroMate, beranda');
 applyTheme(currentTheme(),false);
 window.ReactNativeWebView?.postMessage(JSON.stringify({action:'language',language:lang}));
}
languageButton.onclick=()=>showLanguages(languageMenu.hidden);
document.addEventListener('click',e=>{if(!e.target.closest('.languages'))showLanguages(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!languageMenu.hidden){showLanguages(false);languageButton.focus()}});
languageMenu.onclick=async e=>{
 const next=e.target.closest('[data-lang]')?.dataset.lang;
 if(!next)return;
 showLanguages(false);languageButton.focus();
 if(next===lang)return;
 const form=root.querySelector('form');
 const register=Boolean(form?.elements.namedItem('birth_date'));
 const preserve=form&&(!session()||location.hash==='#profil');
 const values=preserve?[...form.elements].filter(el=>el.name).map(el=>[el.name,el.value,el.checked]):[];
 setLanguage(next);updateHeader();
 lastDashboard='';
 if(!session())authScreen(register);
 else await render();
 for(const [name,value,checked] of values){
  const el=root.querySelector('form')?.elements.namedItem(name);
  if(!el)continue;
  if(el._flatpickr)el._flatpickr.setDate(value,false,'Y-m-d');
  else if(el.type==='checkbox')el.checked=checked;
  else el.value=value;
 }
};
updateHeader();

function authScreen(register=false){
 $('[name=birth_date]')?._flatpickr?.destroy();
 refreshReminder();$('#nav').innerHTML='';$('#account').innerHTML='';
 const passPlaceholder=register
  ? words('Min. 10 karakter (huruf besar, kecil, angka, simbol)','Min. 10 chars (upper, lower, number, symbol)')
  : words('Masukkan kata sandi','Enter password');
 root.innerHTML=`<section class="welcome"><div class="authbox"><p class="eyebrow">${tr("Jurnal pribadi")}</p><h1>${register?(tr("Mulai jurnal <em>gizimu.</em>")):(tr("Kembali ke <em>jurnalmu.</em>"))}</h1><p class="sub">${register?(tr("Buat akun untuk menyimpan target dan menyinkronkan catatan di perangkatmu.")):(tr("Masuk untuk melihat asupan, target harian, dan catatan makanmu."))}</p><form>${field('Email','email','email','autocomplete="email" maxlength="254" placeholder="nama@contoh.id"')}${field((tr("Kata sandi")),'password','password',`minlength="${register?10:8}" maxlength="128" autocomplete="${register?'new-password':'current-password'}" placeholder="${passPlaceholder}"`)}${register?`<p class="fine" style="margin:-8px 0 12px">${words('Gunakan minimal 10 karakter dengan kombinasi huruf besar, huruf kecil, angka, dan simbol (!@#$%).','Use at least 10 characters with uppercase, lowercase, number, and symbol (!@#$%).')}</p><div class="pair">${field((tr("Tanggal lahir")),'birth_date','date',`max="${today()}"`)}${select((tr("Jenis kelamin")),'gender',{male:(tr("Laki-laki")),female:(tr("Perempuan"))})}</div><label class="check"><input name="disclaimer" type="checkbox" required><span>${tr("Saya memahami hasil ini merupakan estimasi untuk dewasa sehat usia 18–60 tahun. Untuk kebutuhan medis, saya akan berkonsultasi dengan dokter atau ahli gizi.")}</span></label>`:''}<p class="error" role="alert"></p><button class="btn full" type="submit">${register?(tr("Buat akun")):(tr("Masuk"))} <span aria-hidden="true">→</span></button></form><p class="sub center" style="margin:16px 0">${register?(tr("Sudah punya akun?")):(tr("Baru di MacroMate?"))} <button class="link" id="switch">${register?(tr("Masuk")):(tr("Buat akun"))}</button></p></div><aside class="poster" aria-label="${tr("Ilustrasi buah untuk jurnal makan")}"><p class="eyebrow">MacroMate / ${tr("Jurnal")} gizi</p><div class="display">${tr("Isi piring,<br><em>hari demi hari.</em>")}</div><div class="poster-art" aria-hidden="true"><i class="fruit slice"></i><i class="fruit leaf"></i><i class="fruit half"></i></div><div class="poster-foot"><span>${tr("Catatan makan harian")}</span><span>${tr("Energi & makronutrien")}</span></div></aside></section>`;
 $('#switch').onclick=()=>authScreen(!register);
 if(register) attachCalendar($('[name=birth_date]'),(tr("Tanggal lahir")));
 submit(root.querySelector('form'),async data=>{if(register){if(!data.birth_date){$('[name=birth_date]')._flatpickr?.open();throw Error((tr("Pilih tanggal lahir terlebih dahulu.")))}data.disclaimer=true;}cacheClearAll();setSession(await api('/auth/'+(register?'register':'login'),'POST',data));await render()});
}

function nav(page){
 $('#nav').innerHTML=Object.entries(routes).filter(([key])=>key!=='profil').map(([k,v])=>`<a href="#${k}" ${page===k?'class="active" aria-current="page"':''}>${v}</a>`).join('');
 $('#account').innerHTML=`<a class="round profile-icon" href="#profil" aria-label="${tr("Edit profil")}" title="${tr("Edit profil")}" ${page==='profil'?'aria-current="page"':''}><i aria-hidden="true"></i></a>`;
}

function profileScreen(){
 const b=profile.biometrics||{},u=profile.user;
 root.innerHTML=`<div class="box"><p class="eyebrow">${tr("Data pribadi")}</p><h1>${b.id?(tr("Profil dan target")):(tr("Hitung target awal"))}</h1><p class="sub">${esc(u.email)} · ${tr("Lahir")} ${esc(u.birth_date)}</p><form class="card" id="profile-form">${field((tr("Nama tampilan")),'display_name','text',`maxlength="100" autocomplete="name" value="${esc(u.display_name||'')}"`).replace(' required','')}<div class="pair">${field((tr("Tanggal lahir")),'birth_date','date',`value="${esc(u.birth_date)}" max="${today()}"`)}${select((tr("Jenis kelamin")),'gender',{male:(tr("Laki-laki")),female:(tr("Perempuan"))},u.gender)}</div><div class="pair">${field((tr("Berat badan (kg)")),'weight_kg','number',`min="25" max="300" step="0.1" value="${b.weight_kg??''}"`)}${field((tr("Tinggi badan (cm)")),'height_cm','number',`min="100" max="250" step="0.1" value="${b.height_cm??''}"`)}</div><label class="field">${words('Target berat badan (kg, opsional)','Target weight (kg, optional)')}<input name="target_weight_kg" type="number" min="25" max="300" step="0.1" value="${b.target_weight_kg??''}" placeholder="${words('Contoh: 65','Example: 65')}"></label>${select((tr("Aktivitas harian")),'activity_level',{sedentary:(tr("Sedenter · banyak duduk")),light:(tr("Ringan")),moderate:(tr("Sedang")),heavy:(tr("Berat")),very_heavy:(tr("Sangat berat"))},b.activity_level)}${select((tr("Tujuan")),'goal_type',{maintain:(tr("Menjaga berat badan")),lose:(tr("Menurunkan berat badan")),gain:(tr("Menaikkan berat badan"))},b.goal_type)}${select((tr("Distribusi makronutrien")),'macro_mode',{general:(tr("Umum · AMDR")),active:(tr("Aktif / olahraga"))},b.macro_mode)}<p class="fine">${tr("Perubahan berlaku mulai hari ini (WIB). Target pada hari sebelumnya tetap tersimpan.")}</p><p class="error" role="alert"></p><button class="btn" type="submit">${tr("Simpan dan hitung target")}</button></form><div id="reminder-settings"></div>
 <section class="card security-card"><h2>${words('Keamanan akun','Account security')}</h2><p class="fine" id="sessions-info">${words('Memeriksa sesi aktif…','Checking active sessions…')}</p><form id="password-form">${field(words('Kata sandi saat ini','Current password'),'current_password','password','minlength="8" maxlength="128" autocomplete="current-password"')}${field(words('Kata sandi baru','New password'),'new_password','password','minlength="10" maxlength="128" autocomplete="new-password" placeholder="Min. 10 karakter (besar, kecil, angka, simbol)"')}<p class="error" role="alert"></p><button class="ghost" type="submit">${words('Ganti kata sandi','Change password')}</button></form><div class="actions" style="margin-top:14px"><button class="ghost" id="logout">${tr("Keluar")}</button><button class="ghost" id="logout-all">${words('Keluar dari semua perangkat','Sign out all devices')}</button></div></section></div>`;
 const reminderBox=$('#reminder-settings');
 reminderSettings(reminderBox).catch(e=>{if(reminderBox.isConnected)reminderBox.textContent=e.message});
 api('/auth/sessions').then(s=>{if($('#sessions-info'))$('#sessions-info').textContent=words(`Sesi perangkat aktif saat ini: ${s.active_sessions}`,`Active device sessions: ${s.active_sessions}`)}).catch(()=>{});
 submit($('#password-form'),async d=>{
  await api('/auth/change-password','POST',d);
  $('#password-form').reset();
  notice(words('Kata sandi berhasil diperbarui. Sesi perangkat lain telah dikeluarkan.','Password updated. Other device sessions were signed out.'));
 });
 $('#logout').onclick=async()=>{try{await api('/auth/logout','POST');setSession(null);curBundle=null;lastDashboard='';close();location.hash='hari';authScreen()}catch(e){notice(e.message)}};
 $('#logout-all').onclick=async()=>{if(!window.confirm(words('Keluar dari semua perangkat yang sedang masuk?','Sign out from all signed-in devices?')))return;try{await api('/auth/logout-all','POST');setSession(null);curBundle=null;lastDashboard='';close();location.hash='hari';authScreen()}catch(e){notice(e.message)}};
 attachCalendar($('[name=birth_date]'),(tr("Tanggal lahir")),u.birth_date);
 submit($('#profile-form'),async d=>{
  d.weight_kg=+d.weight_kg;d.height_cm=+d.height_cm;
  d.target_weight_kg=d.target_weight_kg===''?null:+d.target_weight_kg;
  await api('/profile','PUT',d);cacheClearAll();day=today();location.hash='hari';await render();notice((tr("Target harian sudah diperbarui.")));
 });
}

function workoutScreen(){
 const goalOptions={
  lose:words('Menurunkan berat badan & bakar lemak','Fat loss & muscle preservation'),
  gain:words('Menaikkan massa otot & kekuatan','Build muscle & strength'),
  maintain:words('Menjaga berat badan & kebugaran','Maintain weight & general fitness'),
  stamina:words('Meningkatkan stamina & kardio','Boost stamina & cardio'),
  flexibility:words('Fleksibilitas, postur & peregangan','Flexibility, posture & recovery'),
  home:words('Olahraga di rumah tanpa alat','No-equipment home workout'),
 };
 const selectedGoal=workoutState.goal||profile?.biometrics?.goal_type||'maintain';
 root.innerHTML=`<article class="planner"><div class="top"><div><p class="eyebrow">${words('Panduan aktivitas & tutorial','Activity & tutorial guide')}</p><h1>${words('Rekomendasi <em>olahraga.</em>','Workout <em>guide.</em>')}</h1></div></div>
 <form class="card planner-form" id="workout-form"><div class="workout-controls">
  ${select(words('Pilih tujuan olahraga','Choose your workout goal'),'goal',goalOptions,selectedGoal)}
  <label class="field">${words('Filter gerakan (opsional)','Filter movement (optional)')}<input name="q" value="${esc(workoutState.q)}" placeholder="${words('Misal: squat, perut, punggung, lari','E.g.: squat, core, back, jog')}"></label>
  <button class="btn" type="submit">${words('Tampilkan rekomendasi','Show recommendations')}</button>
 </div><p class="fine">${words('Pilih tujuan olahraga di atas untuk melihat program latihan, daftar gerakan, tutorial langkah demi langkah, serta tautan panduan Google dan YouTube.','Pick a workout goal above to get tailored sessions, exercise lists, step-by-step tutorials, plus Google and YouTube links.')}</p></form>
 <div id="workout-result"></div></article>`;

 async function loadWorkouts(goal,q){
  const box=$('#workout-result');
  box.innerHTML=`<p class="sub">${words('Menyusun rekomendasi olahraga…','Loading workout recommendations…')}</p>`;
  try{
   const data=await api(`/workouts/recommendations?goal=${encodeURIComponent(goal)}&q=${encodeURIComponent(q)}&language=${lang}`);
   workoutState={goal,q,data};
   if(!box.isConnected)return;
   box.innerHTML=`<section class="card" style="margin-bottom:14px"><span class="badge">BMI ${fmt(data.bmi,1)}</span><h2 style="margin-top:12px">${esc(data.title)}</h2><p>${esc(data.summary)}</p>
   <div class="weekly-stats"><div><small>${words('Target kardio mingguan','Weekly cardio target')}</small><strong>${data.weekly_cardio_min[0]}–${data.weekly_cardio_min[1]} ${words('menit','min')}</strong></div><div><small>${words('Latihan kekuatan','Strength training')}</small><strong>${esc(data.strength_days)}</strong></div><div><small>${words('Target langkah harian','Daily step goal')}</small><strong>${esc(data.daily_steps)}</strong></div></div></section>
   ${data.sessions.length?data.sessions.map((s,si)=>`<details class="card recipe workout-session" ${si===0?'open':''}><summary><span class="recipe-number">${si+1}</span><div><strong>${esc(s.name)}</strong><small>${esc(s.category)} · ${esc(s.frequency)} · ${s.duration_min} ${words('menit','min')} · ≈ ${fmt(s.estimated_kcal)} ${tr("kkal")}</small></div></summary>
   <div class="recipe-body"><p class="fine">${esc(s.tip)}</p>
   <div class="ext-links"><a href="${esc(s.google_url)}" target="_blank" rel="noopener noreferrer">Google: ${words('Panduan sesi','Session guide')} ↗</a><a href="${esc(s.youtube_url)}" target="_blank" rel="noopener noreferrer">YouTube: ${words('Video sesi','Session video')} ↗</a></div>
   <div class="exercise-list">${s.exercises.map((ex,ei)=>`<div class="exercise-item"><h4>${ei+1}. ${esc(ex.name)}</h4><div class="workout-meta"><strong>${esc(ex.sets_reps)}</strong></div><ol>${ex.tutorial.map(step=>`<li>${esc(step)}</li>`).join('')}</ol><div class="ext-links"><a href="${esc(ex.google_url)}" target="_blank" rel="noopener noreferrer">Google ↗</a><a href="${esc(ex.youtube_url)}" target="_blank" rel="noopener noreferrer">YouTube ↗</a></div></div>`).join('')}</div></div></details>`).join(''):`<section class="card"><p class="sub">${words('Tidak ada gerakan yang cocok dengan kata kunci tersebut. Kosongkan filter untuk melihat semua gerakan.','No exercises matched that filter. Clear the filter to view all exercises.')}</p></section>`}
   <section class="card"><h3>${words('Catatan keamanan','Safety notes')}</h3><ul class="list">${data.safety_notes.map(n=>`<li>${esc(n)}</li>`).join('')}</ul><p class="fine" style="margin-top:10px"><a href="${esc(data.reference.url)}" target="_blank" rel="noopener noreferrer">${esc(data.reference.name)} ↗</a></p></section>`;
  }catch(e){if(box.isConnected)box.innerHTML=`<section class="card"><p class="error">${esc(e.message)}</p></section>`}
 }

 $('#workout-form').onsubmit=e=>{
  e.preventDefault();
  const fd=Object.fromEntries(new FormData(e.target));
  loadWorkouts(fd.goal,fd.q||'');
 };
 if(workoutState.data&&workoutState.goal===selectedGoal){
  loadWorkouts(workoutState.goal,workoutState.q);
 }
}

function weightChartSvg(weightData){
 const pts=weightData?.entries||[];
 if(!pts.length)return '';
 const vals=pts.map(p=>p.weight_kg);
 const target=weightData.target_weight_kg;
 if(target!=null)vals.push(target);
 const minV=Math.floor(Math.min(...vals)-2), maxV=Math.ceil(Math.max(...vals)+2);
 const span=Math.max(1,maxV-minV);
 const W=320,H=130,padX=28,padY=18;
 const xOf=i=>pts.length===1?W/2:padX+(i*(W-padX*2))/(pts.length-1);
 const yOf=v=>H-padY-((v-minV)*(H-padY*2))/span;
 const poly=pts.map((p,i)=>`${xOf(i).toFixed(1)},${yOf(p.weight_kg).toFixed(1)}`).join(' ');
 const targetY=target!=null?yOf(target):null;
 return `<svg class="weight-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${words('Grafik perkembangan berat badan','Weight trend chart')}">
  ${targetY!=null?`<line x1="${padX}" y1="${targetY.toFixed(1)}" x2="${W-padX}" y2="${targetY.toFixed(1)}" stroke="currentColor" stroke-opacity="0.45" stroke-dasharray="4 4" stroke-width="1.5"/><text x="${W-padX}" y="${(targetY-4).toFixed(1)}" text-anchor="end" fill="currentColor" font-size="10" opacity="0.8">${words('Target','Goal')} ${fmt(target,1)} kg</text>`:''}
  ${pts.length>1?`<polyline fill="none" stroke="var(--lime)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="${poly}"/>`:''}
  ${pts.map((p,i)=>`<circle cx="${xOf(i).toFixed(1)}" cy="${yOf(p.weight_kg).toFixed(1)}" r="4.5" fill="var(--lime)" stroke="var(--card)" stroke-width="1.5"/><text x="${xOf(i).toFixed(1)}" y="${(yOf(p.weight_kg)-8).toFixed(1)}" text-anchor="middle" fill="currentColor" font-size="10">${fmt(p.weight_kg,1)}</text>`).join('')}
 </svg>`;
}

function weekChart(rows){
 const map=Object.fromEntries((rows||[]).map(r=>[r.logged_date,r.calories]));const bars=[];
 for(let i=6;i>=0;i--){const dt=new Date(day+'T12:00:00Z');dt.setUTCDate(dt.getUTCDate()-i);const d=dt.toISOString().slice(0,10);bars.push([d,map[d]||0,dt.toLocaleDateString(locale,{weekday:'short',timeZone:'UTC'})])}
 const max=Math.max(1,...bars.map(b=>b[1]));
 return bars.map(([d,n,label])=>`<button type="button" class="week-bar" data-week-day="${d}" title="${d} · ${fmt(n)} ${tr("kkal")} (${words('Klik untuk rincian','Click for details')})" aria-label="${esc(dateText(d))}, ${fmt(n)} ${tr("kkal")}"><b>${fmt(n)}</b><i style="height:${Math.max(2,72*n/max)}px"></i><span>${label}</span></button>`).join('');
}

async function openDayDetail(targetDay){
 modal(dateText(targetDay),`<p class="sub">${words('Memuat rincian asupan…','Loading intake details…')}</p>`);
 try{
  const [d,w]=await Promise.all([
   api('/dashboard/daily?date='+encodeURIComponent(targetDay)),
   api('/water?date='+encodeURIComponent(targetDay)).catch(()=>null),
  ]);
  const c=d.consumed||{calories:0,carbs_g:0,protein_g:0,fat_g:0};
  const fiberTotal=d.meals.reduce((acc,m)=>acc+m.items.reduce((s,i)=>s+(i.fiber_g||0),0),0);
  const goal=d.target?.energy?.target_calories;
  const grouped=Object.entries(meals).map(([k,label])=>{
   const list=d.meals.filter(m=>m.meal_type===k);
   if(!list.length)return '';
   return `<div class="history-meal"><h4>${label}</h4><ul class="list">${list.map(m=>`<li><div class="rowline"><b>${fmt(m.total_calories)} ${tr("kkal")}</b></div>${m.items.map(i=>`<small>${esc(i.item_name)} · ${fmt(i.weight_g,1)} g · ${fmt(i.calories,1)} ${tr("kkal")} · ${esc(sources[i.data_source_label]||i.data_source_label)}</small><small class="nutrients">${esc(nutrientText(i))}</small>`).join('<br>')}</li>`).join('')}</ul></div>`;
  }).filter(Boolean).join('');
  modal(dateText(targetDay),`
   <div class="weekly-stats" style="margin-top:0">
    <div><small>${words('Total kalori','Total calories')}</small><strong>${fmt(c.calories)} ${goal?`/ ${fmt(goal)} `:''}${tr("kkal")}</strong></div>
    <div><small>Protein</small><strong>${fmt(c.protein_g,1)} g</strong></div>
    <div><small>${tr("Karbohidrat")}</small><strong>${fmt(c.carbs_g,1)} g</strong></div>
    <div><small>${tr("Lemak")}</small><strong>${fmt(c.fat_g,1)} g</strong></div>
    <div><small>${tr("Serat")}</small><strong>${fmt(fiberTotal,1)} g</strong></div>
    ${w?`<div><small>💧 ${words('Air minum','Water')}</small><strong>${fmt(w.consumed_ml)} ml</strong></div>`:''}
   </div>
   ${grouped||`<p class="sub">${words('Belum ada catatan makanan pada tanggal ini.','No meals logged on this date.')}</p>`}
   <div class="actions" style="margin-top:14px"><button class="btn" type="button" id="jump-day">${words('Buka tanggal ini di jurnal','Open this date in journal')}</button></div>
  `);
  $('#jump-day').onclick=()=>{day=targetDay;close();render()};
 }catch(e){
  modal(dateText(targetDay),`<p class="error">${esc(e.message)}</p>`);
 }
}

function macroBars(t,used){
 return Object.entries({carbs_g:[(tr("Karbohidrat")),'#a8e063'],protein_g:['Protein','#ffb067'],fat_g:[(tr("Lemak")),'#f0a3c4']}).map(([k,[label,color]])=>`<div><p><strong>${label}</strong><span>${fmt(used[k],1)} / ${t?fmt(t[k],1):'—'} g</span></p><div class="track"><i style="width:${t?Math.min(100,100*used[k]/t[k]):0}%;background:${color}"></i></div></div>`).join('');
}

function attachCalendar(input,label,defaultDate){
 return window.flatpickr?.(input,{locale:lang==='en'?'default':'id',disableMobile:true,defaultDate,maxDate:today(),
   dateFormat:'Y-m-d',altInput:true,altFormat:'j F Y',ariaDateFormat:'j F Y',animate:true,
   onReady:(_,__,instance)=>{
    instance.altInput.setAttribute('aria-label',label);
    if(!defaultDate)instance.altInput.placeholder=(tr("Pilih tanggal"));
    addCalendarYearPicker(instance);
   },
   onYearChange:(_,__,instance)=>{
    instance.calendarContainer.querySelector('.journal-year-picker').value=instance.currentYear;
   }});
}

function addCalendarYearPicker(calendar){
 const picker=document.createElement('select');
 picker.className='journal-year-picker';
 picker.setAttribute('aria-label',(tr("Tahun")));
 const latest=calendar.config.maxDate.getFullYear();
 const earliest=Math.min(latest-100,calendar.currentYear);
 for(let year=latest;year>=earliest;year--)picker.add(new Option(year,year));
 picker.value=calendar.currentYear;
 calendar.currentYearElement.parentElement.hidden=true;
 calendar.currentYearElement.parentElement.after(picker);
 picker.addEventListener('change',event=>{
  event.stopPropagation();
  calendar.changeYear(Number(picker.value));
 });
 picker.addEventListener('keydown',event=>{
  if(event.key!=='Escape')event.stopPropagation();
 });
}

async function onMealMutated(savedMeal){
 if(savedMeal&&curBundle?.daily&&String(savedMeal.logged_date)===day&&savedMeal.status==='confirmed'){
  const existingIdx=curBundle.daily.meals.findIndex(m=>m.id===savedMeal.id);
  if(existingIdx>=0)curBundle.daily.meals[existingIdx]=savedMeal;
  else curBundle.daily.meals.push(savedMeal);
  recomputeConsumed(curBundle.daily);
  saveBundleCache(curBundle);
  dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);
  silentRefreshDay();
  return;
 }
 await render();
}

async function silentRefreshDay(){
 const selected=day,stamp=serial;
 try{
  const b=await api('/dashboard/bundle?date='+encodeURIComponent(selected));
  if(stamp!==serial||day!==selected)return;
  profile=b.profile;
  setScanProvider(profile.scan_provider);
  setRecentFoods(b.recent_foods);
  saveBundleCache(b,selected,lang);
  const nextSnap=JSON.stringify({data:b.daily,water:b.water,weekly:b.weekly,weight:b.weight});
  if(nextSnap!==lastDashboard&&!$('#modal').open&&document.activeElement!==$('#pickday')){
   dash(b.daily,b.water,b.weekly,b.weight,b);
  }
 }catch{}
}

function shiftIsoDay(iso,delta){
 const d=new Date(iso+'T12:00:00Z');
 d.setUTCDate(d.getUTCDate()+delta);
 return d.toISOString().slice(0,10);
}
function streakBarHtml(g){
 if(!g)return '';
 const s=g.streak_days||0;
 const badge=s>=30?'👑':s>=14?'🏆':s>=7?'🔥':s>=3?'⭐':'🌱';
 const strip=(g.days_strip||[]).map(d=>{
  const dt=new Date(d.date+'T12:00:00Z');
  const wd=dt.toLocaleDateString(locale,{weekday:'short',timeZone:'UTC'}).replace(/\.$/,'');
  const num=dt.getUTCDate();
  const sel=d.date===day;
  return `<button type="button" class="cal-day-pill ${d.logged?'done':''} ${d.is_today?'today':''} ${sel?'selected':''}" data-jump-day="${esc(d.date)}" aria-pressed="${sel}" title="${esc(dateText(d.date))}"><span class="cal-wd">${esc(wd)}</span><strong class="cal-num">${num}</strong><i class="cal-ind" aria-hidden="true"></i></button>`;
 }).join('');
 const goals=(g.micro_goals||[]).map(m=>`<span class="goal-pill ${m.done?'done':''}">${m.done?'✓':'○'} ${esc(lang==='en'?m.label_en:m.label_id)}</span>`).join('');
 const isToday=day>=today();
 return `<section class="card cal-strip-card">
  <div class="cal-strip-head">
   <div class="streak-head"><span class="streak-badge">${badge} <strong>${s} ${words('hari berturut-turut','day streak')}</strong></span><small class="fine">${words('Lencana berikut:','Next badge:')} ${g.next_milestone} ${words('hari','days')}</small></div>
   <div class="cal-strip-nav" role="group" aria-label="${words('Kalender 7 hari interaktif','Interactive 7-day calendar')}">
    <button type="button" class="cal-nav-btn" id="day-prev" aria-label="${words('Hari sebelumnya','Previous day')}">‹</button>
    <div class="cal-days-row">${strip}</div>
    <button type="button" class="cal-nav-btn" id="day-next" aria-label="${words('Hari berikutnya','Next day')}" ${isToday?'disabled':''}>›</button>
   </div>
  </div>
  <div class="goals-row"><small class="fine">${words('Misi harian','Daily goals')} (${g.completed_goals||0}/3):</small><div class="goal-pills">${goals}</div></div>
 </section>`;
}
function insightsCardHtml(ins){
 if(!ins)return '';
 const sc=ins.nutrition_score??0;
 const delta=ins.avg_calorie_delta;
 const deltaText=delta==null?'—':`${delta>0?'+':''}${fmt(delta)} ${tr("kkal")}/${words('hari','day')}`;
 return `<section class="card insights-card">
  <div class="rowline">
   <div><p class="eyebrow">✦ ${words('Skor Gizi & Insight Mingguan','Weekly Nutrition Score')}</p><h2 style="margin:2px 0 0">${sc}<small>/100</small></h2></div>
   <span class="badge">${deltaText}</span>
  </div>
  <p class="fine" style="margin:8px 0 0;line-height:1.45">${esc(ins.coach_tip||'')}</p>
 </section>`;
}

function dash(data, water, weekly, weight, extra={}){
 $('#pickday')?._flatpickr?.destroy();
 lastDashboard=JSON.stringify({data,water,weekly,weight});
 const t=data.target,cal=data.consumed.calories,goal=t?.energy.target_calories,pc=goal?Math.round(100*cal/goal):0;
 const displayName=profile?.user?.display_name?.trim();
 const entries=k=>data.meals.filter(m=>m.meal_type===k);
 const lastWaterId=water?.entries?.[0]?.id||'';
 const curW=weight?.current_weight_kg, tgtW=weight?.target_weight_kg, diffW=weight?.delta_to_target_kg;
 const rem=goal!=null?Math.abs(goal-cal):0;
 const over=goal!=null&&cal>goal;
 root.innerHTML=`<div class="top"><div><p class="eyebrow">${esc(dateText(day))}</p><h1>${displayName?`${tr("Halo")}, <em>${esc(displayName)}</em>`:tr("Jurnal <em>harian.</em>")}</h1></div><div class="actions"><input class="date-control" id="pickday" aria-label="${tr("Tanggal jurnal")}" type="date" value="${day}" max="${today()}"><button class="btn" id="add">＋ ${tr("Catat makan")}</button></div></div>
 ${streakBarHtml(extra.gamification||curBundle?.gamification)}
 <section class="card yazio-hero">
  <div class="yazio-ring-row">
   <div class="yazio-side-stat">
    <span class="eyebrow">${words('Dikonsumsi','Eaten')}</span>
    <strong>${fmt(cal)}</strong>
    <small>${tr("kkal")}</small>
   </div>
   <div class="yazio-ring-wrap">
    <div class="yazio-ring ${over?'is-over':''}" style="--pct:${Math.min(pc,100)}%">
     <div class="yazio-ring-core">
      <strong>${goal!=null?fmt(rem):fmt(cal)}</strong>
      <span>${goal!=null?(over?tr("di atas target"):tr("kkal tersisa")):tr("kkal")}</span>
      <em class="yazio-pct">${pc}%</em>
     </div>
    </div>
   </div>
   <div class="yazio-side-stat">
    <span class="eyebrow">${words('Target harian','Daily goal')}</span>
    <strong>${goal!=null?fmt(goal):'—'}</strong>
    <small>${tr("kkal")}</small>
   </div>
  </div>
  <div class="yazio-macro-strip">${macroBars(t?.macronutrients,data.consumed)}</div>
 </section>
 <div class="journal-grid">
  <div class="stack col-main">
   <section class="card"><div class="section-head"><h2>${tr("Catatan makan")}</h2><span class="badge">${data.meals.length} ${tr("catatan")}</span></div>
   ${data.drafts.map((m,i)=>`<div class="draft rowline"><span>${tr("Draf foto")} · ${meals[m.meal_type]}</span><button class="link" data-draft="${i}">${tr("Periksa")}</button></div>`).join('')}
   ${Object.entries(meals).map(([k,label],i)=>{
    const list=entries(k);
    const slotKcal=list.reduce((s,m)=>s+Number(m.total_calories||0),0);
    const yest=(extra.yesterday_meals||curBundle?.yesterday_meals)?.[k];
    return `<div class="meal"><span class="tile tile-${i}"><i>${['☼','◒','☾','✧'][i]}</i></span><div class="meal-info" data-meal-open="${k}" role="button" tabindex="0"><strong>${label}${list.length?` <span class="meal-kcal">${fmt(slotKcal)} ${tr("kkal")}</span>`:''}</strong><small>${list.length?esc(list.map(m=>m.items.map(x=>x.item_name).join(', ')).join(' · ')):(tr("Belum ada makanan"))}</small></div><div class="meal-slot-actions">${!list.length&&yest?`<button class="ghost copy-yest-btn" type="button" data-copy-yest="${k}" title="${esc((yest.preview||[]).join(', '))}">↺ ${words('Kemarin','Yesterday')}</button>`:''}${list.length?`<button class="ghost" type="button" data-meal="${k}">${tr("Lihat")}</button>`:''}<button class="icon meal-plus" type="button" data-meal-add="${k}" aria-label="${tr("Tambah")} ${esc(label)}" title="${tr("Tambah")} ${esc(label)}">＋</button></div></div>`;
   }).join('')}</section>
   ${water?`<section class="card water-panel"><div class="rowline"><div><p class="eyebrow">💧 ${words('Hidrasi harian','Daily hydration')}</p><h3 style="margin:2px 0 0">${fmt(water.consumed_ml)} <small class="quiet">/ ${fmt(water.target_ml)} ml (${water.percent}%)</small></h3></div><div class="water-actions" style="margin:0"><button class="ghost" type="button" data-water="250">+250 ml</button><button class="ghost" type="button" data-water="500">+500 ml</button>${lastWaterId?`<button class="link" type="button" id="water-undo">${words('Batal','Undo')}</button>`:''}</div></div><div class="water-bar" style="margin-top:12px"><i style="width:${water.percent}%"></i></div></section>`:''}
   <section class="card"><div class="rowline" style="margin-bottom:6px"><div><p class="eyebrow">${tr("Energi")} · ${tr("kkal")}</p><h2 style="margin:2px 0 0">${tr("Tujuh hari")}</h2></div><div class="export-row" style="margin:0"><button class="ghost" type="button" id="export-csv">⬇ CSV</button><button class="ghost" type="button" id="print-pdf">🖨 PDF</button></div></div><div class="week">${weekChart(data.week)}</div><p class="fine" style="margin:6px 0 10px">${words("Ketuk salah satu batang hari untuk melihat rincian asupan.","Tap any day bar to view detailed intake.")}</p>
   ${weekly?`<div class="weekly-stats"><div><small>${words('Rata-rata kalori','Avg calories')}</small><strong>${fmt(weekly.averages.calories)} ${tr("kkal")}</strong></div><div><small>${words('Rata-rata protein','Avg protein')}</small><strong>${fmt(weekly.averages.protein_g,1)} g</strong></div><div><small>${words('Rata-rata serat','Avg fiber')}</small><strong>${fmt(weekly.averages.fiber_g,1)} g</strong></div><div><small>${words('Konsistensi','Streak')}</small><strong>${weekly.streak_days} ${words('hari','days')}</strong></div></div>`:''}</section>
  </div>
  <aside class="stack col-side">
   ${insightsCardHtml(extra.insights||curBundle?.insights)}
   <section class="card fasting-card" id="fasting-card"></section>
   <section class="card"><div class="rowline"><div><p class="eyebrow">${words('Target & perkembangan berat badan','Weight target & progress')}</p><h2 style="margin-bottom:4px">${curW!=null?`${fmt(curW,1)} <small>kg</small>`:'—'}</h2></div><button class="ghost" type="button" id="update-weight">＋ ${words('Catat berat','Log weight')}</button></div>
   <p class="fine">${tgtW!=null?`${words('Target','Target')}: <strong>${fmt(tgtW,1)} kg</strong> · ${diffW===0?words('Target tercapai!','Goal reached!'):`${fmt(Math.abs(diffW),1)} kg ${diffW>0?words('lagi untuk turun','to lose'):words('lagi untuk naik','to gain')}`}`:words('Belum ada target berat badan. Klik Catat berat untuk mengatur target.','No target weight set yet. Click Log weight to set one.')}</p>
   ${weightChartSvg(weight)}</section>
   ${t?`<section class="card"><p class="eyebrow">${tr("Target harian")}</p><p class="metric">${fmt(goal)} <small>${tr("kkal")}</small></p><p class="fine">BMR ${fmt(t.energy.bmr_kcal)} · TDEE ${fmt(t.energy.tdee_kcal)} ${tr("kkal")}</p><div class="rowline"><a href="#olahraga">${words('Saran olahraga','Workouts')} ↗</a><a href="#sains">${tr("Dasar ilmiah")} ↗</a></div></section>`:''}
  </aside>
 </div>`;
 attachCalendar($('#pickday'),(tr("Tanggal jurnal")),day);
 $('#pickday').onchange=e=>{if(e.target.value && e.target.value<=today()){day=e.target.value;render()}};
 root.querySelectorAll('[data-jump-day]').forEach(b=>b.onclick=()=>{const target=b.dataset.jumpDay;if(target&&target<=today()&&target!==day){day=target;render()}});
 if($('#day-prev'))$('#day-prev').onclick=()=>{day=shiftIsoDay(day,-1);render()};
 if($('#day-next'))$('#day-next').onclick=()=>{const nxt=shiftIsoDay(day,1);if(nxt<=today()){day=nxt;render()}};
 $('#add').onclick=()=>openLog(day,defaultMealType(),onMealMutated);
 root.querySelectorAll('[data-week-day]').forEach(b=>b.onclick=()=>openDayDetail(b.dataset.weekDay));
 $('#update-weight').onclick=()=>{
  modal(words('Catat & target berat badan','Log & target weight'),`<form id="weight-form">${field(words('Berat badan saat ini (kg)','Current weight (kg)'),'weight_kg','number',`min="25" max="300" step="0.1" value="${curW??''}"`)}<label class="field">${words('Target berat badan (kg, opsional)','Target weight (kg, optional)')}<input name="target_weight_kg" type="number" min="25" max="300" step="0.1" value="${tgtW??''}" placeholder="${words('Contoh: 65','Example: 65')}"></label><p class="error" role="alert"></p><button class="btn full" type="submit">${words('Simpan berat badan','Save weight')}</button></form>`);
  submit($('#weight-form'),async d=>{
   await api('/weight','POST',{weight_kg:+d.weight_kg,target_weight_kg:d.target_weight_kg===''?null:+d.target_weight_kg});
   close();await render();notice(words('Berat badan & target diperbarui.','Weight & target updated.'));
  });
 };
 // Optimistic Water Logging
 root.querySelectorAll('[data-water]').forEach(b=>b.onclick=async()=>{
  const amt=+b.dataset.water;
  const prevWater=curBundle?.water?JSON.parse(JSON.stringify(curBundle.water)):null;
  if(curBundle?.water){
   const w=curBundle.water;
   w.consumed_ml=Number(w.consumed_ml||0)+amt;
   w.percent=w.target_ml?Math.min(100,Math.round(100*w.consumed_ml/w.target_ml)):0;
   w.entries=[{id:'opt-'+Date.now(),amount_ml:amt,created_at:new Date().toISOString()},...(w.entries||[])];
   saveBundleCache(curBundle);
   dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);
  }
  try{
   const freshWater=await api('/water','POST',{amount_ml:amt,logged_date:day});
   if(curBundle){curBundle.water=freshWater;saveBundleCache(curBundle);dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);}
  }catch(e){
   if(curBundle&&prevWater){curBundle.water=prevWater;saveBundleCache(curBundle);dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);}
   notice(e.message);
  }
 });
 if($('#water-undo'))$('#water-undo').onclick=async()=>{
  if(!lastWaterId||lastWaterId.startsWith('opt-')){silentRefreshDay();return;}
  const prevWater=curBundle?.water?JSON.parse(JSON.stringify(curBundle.water)):null;
  if(curBundle?.water){
   const w=curBundle.water;
   const removed=w.entries.find(x=>x.id===lastWaterId);
   w.entries=w.entries.filter(x=>x.id!==lastWaterId);
   w.consumed_ml=Math.max(0,Number(w.consumed_ml||0)-Number(removed?.amount_ml||0));
   w.percent=w.target_ml?Math.min(100,Math.round(100*w.consumed_ml/w.target_ml)):0;
   saveBundleCache(curBundle);
   dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);
  }
  try{
   await api('/water/'+encodeURIComponent(lastWaterId),'DELETE');
   silentRefreshDay();
  }catch(e){
   if(curBundle&&prevWater){curBundle.water=prevWater;saveBundleCache(curBundle);dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);}
   notice(e.message);
  }
 };
 if($('#export-csv'))$('#export-csv').onclick=async()=>{
  try{
   const blob=await api('/reports/export?days=7','GET',undefined,false,true);
   if(window.ReactNativeWebView){
    const text=await blob.text();
    window.ReactNativeWebView.postMessage(JSON.stringify({action:'share-file',filename:'macromate-laporan-7hari.csv',title:words('Laporan Gizi 7 Hari (CSV)','7-Day Nutrition Report (CSV)'),text}));
    notice(words('Membuka menu simpan/bagikan CSV…','Opening CSV share/save sheet…'));
    return;
   }
   const u=URL.createObjectURL(blob);const a=document.createElement('a');a.href=u;a.download='macromate-laporan-7hari.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1500);
   notice(words('File CSV berhasil diunduh.','CSV report downloaded.'));
  }catch(e){notice(e.message)}
 };
 if($('#print-pdf'))$('#print-pdf').onclick=()=>{
  const name=profile?.user?.display_name||profile?.user?.email||'MacroMate';
  const avg=weekly?.averages||{calories:0,protein_g:0,carbs_g:0,fat_g:0,fiber_g:0};
  const rows=(weekly?.days||[]).map(r=>`${r.logged_date}: ${Math.round(r.calories)} kkal | P ${Number(r.protein_g).toFixed(1)}g | C ${Number(r.carbs_g).toFixed(1)}g | F ${Number(r.fat_g).toFixed(1)}g | Serat ${Number(r.fiber_g).toFixed(1)}g`);
  if(window.ReactNativeWebView){
   const reportText=[
    `MacroMate — ${words('Laporan Gizi 7 Hari','7-Day Nutrition Report')}`,
    `${words('Pengguna','User')}: ${name}`,
    `${words('Periode','Period')}: ${weekly?.start_date||day} s.d. ${weekly?.end_date||day}`,
    `${words('Rata-rata Kalori','Avg Calories')}: ${fmt(avg.calories)} kkal`,
    `${words('Rata-rata Protein','Avg Protein')}: ${fmt(avg.protein_g,1)} g | ${words('Karbo','Carbs')}: ${fmt(avg.carbs_g,1)} g | ${words('Lemak','Fat')}: ${fmt(avg.fat_g,1)} g | ${words('Serat','Fiber')}: ${fmt(avg.fiber_g,1)} g`,
    `${words('Konsistensi','Streak')}: ${weekly?.streak_days||0} ${words('hari','days')}`,
    '',
    ...(rows.length?rows:[words('Belum ada catatan dalam 7 hari terakhir.','No confirmed meals in the last 7 days.')]),
   ].join('\n');
   window.ReactNativeWebView.postMessage(JSON.stringify({action:'share-file',title:words('Laporan Gizi 7 Hari MacroMate','MacroMate 7-Day Nutrition Report'),text:reportText}));
   notice(words('Membuka menu simpan/bagikan laporan…','Opening report share/save sheet…'));
   return;
  }
  const win=window.open('','_blank','width=820,height=900');
  if(!win){window.print();return}
  win.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>MacroMate — ${words('Laporan Gizi 7 Hari','7-Day Nutrition Report')}</title><style>body{font:14px/1.5 Arial,sans-serif;color:#1a2e23;padding:28px}h1{font-family:Georgia,serif;margin:0 0 6px}table{width:100%;border-collapse:collapse;margin-top:16px}th,td{border:1px solid #cdd6cc;padding:8px;text-align:left}th{background:#edf3e8}</style></head><body><h1>MacroMate — ${words('Laporan Gizi 7 Hari','7-Day Nutrition Report')}</h1><p><strong>${esc(name)}</strong> · ${esc(weekly?.start_date||day)} – ${esc(weekly?.end_date||day)} · ${words('Konsistensi','Streak')}: ${weekly?.streak_days||0} ${words('hari','days')}</p><p>${words('Rata-rata','Averages')}: <strong>${fmt(avg.calories)} kkal</strong> · Protein ${fmt(avg.protein_g,1)} g · ${words('Karbo','Carbs')}: ${fmt(avg.carbs_g,1)} g · ${words('Lemak','Fat')}: ${fmt(avg.fat_g,1)} g · ${words('Serat','Fiber')}: ${fmt(avg.fiber_g,1)} g</p><table><thead><tr><th>${words('Tanggal','Date')}</th><th>${words('Kalori','Calories')}</th><th>Protein</th><th>${words('Karbo','Carbs')}</th><th>${words('Lemak','Fat')}</th><th>${words('Serat','Fiber')}</th></tr></thead><tbody>${(weekly?.days||[]).map(r=>`<tr><td>${esc(r.logged_date)}</td><td>${fmt(r.calories)}</td><td>${fmt(r.protein_g,1)} g</td><td>${fmt(r.carbs_g,1)} g</td><td>${fmt(r.fat_g,1)} g</td><td>${fmt(r.fiber_g,1)} g</td></tr>`).join('')||`<tr><td colspan="6">${words('Belum ada data 7 hari terakhir.','No data in last 7 days.')}</td></tr>`}</tbody></table></body></html>`);
  win.document.close();win.focus();setTimeout(()=>win.print(),250);
 };
 root.querySelectorAll('[data-draft]').forEach(b=>b.onclick=()=>reviewDraft(data.drafts[+b.dataset.draft],onMealMutated));
 // 1-tap direct add per meal slot
 root.querySelectorAll('[data-meal-add]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();openLog(day,b.dataset.mealAdd,onMealMutated)});
 mountFastingCard($('#fasting-card'));
 root.querySelectorAll('[data-copy-yest]').forEach(b=>b.onclick=async ev=>{
  ev.stopPropagation();
  b.disabled=true;
  try{
   const res=await api('/meals/copy-yesterday','POST',{target_date:day,meal_type:b.dataset.copyYest});
   if(curBundle?.daily&&Array.isArray(res?.meals)){
    for(const m of res.meals)curBundle.daily.meals.push(m);
    recomputeConsumed(curBundle.daily);
    saveBundleCache(curBundle);
    dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);
    silentRefreshDay();
   }else{await render()}
   notice(words('Menu kemarin berhasil disalin!',"Yesterday's meal copied!"));
  }catch(e){b.disabled=false;notice(e.message)}
 });
 const openMealSlot=k=>{
  const list=entries(k);
  if(!list.length)return openLog(day,k,onMealMutated);
  modal(meals[k],`<ul class="list">${list.map(m=>`<li><div class="rowline"><b>${fmt(m.total_calories)} ${tr("kkal")}</b><div class="meal-actions"><button class="link" data-dup="${esc(m.id)}">${words('Catat ulang','Log again')}</button><button class="link" data-fav="${esc(m.id)}">★ ${words('Favorit','Favorite')}</button><button class="link" data-del="${esc(m.id)}">${tr("Hapus")}</button></div></div>${m.items.map(i=>`<small>${esc(i.item_name)} · ${fmt(i.weight_g,1)} g · ${fmt(i.calories,1)} ${tr("kkal")} · ${esc(sources[i.data_source_label]||i.data_source_label)}</small><small class="nutrients">${esc(nutrientText(i))}</small>`).join('<br>')}</li>`).join('')}</ul><button class="btn" id="more">＋ ${tr("Tambah makanan")}</button>`);
  $('#more').onclick=()=>openLog(day,k,onMealMutated);
  $('#modal-body').querySelectorAll('[data-dup]').forEach(btn=>btn.onclick=async()=>{
   try{const saved=await api(`/meals/${btn.dataset.dup}/duplicate`,'POST',{logged_date:today(),meal_type:k});close();day=today();await onMealMutated(saved);notice(words('Catatan disalin ke hari ini.','Meal copied to today.'))}catch(e){notice(e.message)}
  });
  $('#modal-body').querySelectorAll('[data-fav]').forEach(btn=>btn.onclick=async()=>{
   const m=list.find(x=>x.id===btn.dataset.fav);
   const validItems=(m?.items||[]).filter(i=>i.food_id);
   if(!validItems.length){notice(words('Item tidak terhubung ke katalog.','Items are not linked to catalog.'));return}
   const name=window.prompt(words('Nama menu favorit:','Favorite meal name:'),validItems.map(i=>i.item_name).slice(0,2).join(' + ').slice(0,60));
   if(!name)return;
   try{
    await api('/templates','POST',{name:name.trim(),meal_type:k,items:validItems.map(i=>({food_id:i.food_id,weight_g:i.weight_g,cooking_method:i.cooking_method||''}))});
    notice(words('Tersimpan di menu favorit!','Saved to favorites!'));
   }catch(e){notice(e.message)}
  });
  // Optimistic Meal Delete
  $('#modal-body').querySelectorAll('[data-del]').forEach(del=>del.onclick=async()=>{
   if(!window.confirm((tr("Hapus catatan makan ini?"))))return;
   const targetId=del.dataset.del;
   const prevDaily=curBundle?.daily?JSON.parse(JSON.stringify(curBundle.daily)):null;
   close();
   if(curBundle?.daily){
    curBundle.daily.meals=curBundle.daily.meals.filter(m=>m.id!==targetId);
    recomputeConsumed(curBundle.daily);
    saveBundleCache(curBundle);
    dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);
   }
   try{
    await api('/meals/'+targetId,'DELETE');
    silentRefreshDay();
   }catch(e){
    if(curBundle&&prevDaily){curBundle.daily=prevDaily;saveBundleCache(curBundle);dash(curBundle.daily,curBundle.water,curBundle.weekly,curBundle.weight,curBundle);}
    notice(e.message);
   }
  });
 };
 root.querySelectorAll('[data-meal]').forEach(b=>b.onclick=()=>openMealSlot(b.dataset.meal));
 root.querySelectorAll('[data-meal-open]').forEach(el=>{
  el.onclick=()=>openMealSlot(el.dataset.mealOpen);
  el.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();openMealSlot(el.dataset.mealOpen)}};
 });
 schedulePrefetch();
}

function science(refs,target){
 const meta=target?.scientific_metadata;
 root.innerHTML=`<article class="box"><p class="eyebrow">${tr("Transparansi")}</p><h1>${tr("Dasar <em>ilmiah.</em>")}</h1><section class="card"><span class="badge">${tr("Berbasis Jurnal Ilmiah")}</span><h2 style="margin-top:14px">${tr("Bagaimana target dihitung?")}</h2><p>${tr("Energi istirahat memakai Mifflin–St Jeor. Estimasi kebutuhan harian memakai pengali aktivitas sesuai profil. Target kemudian menyesuaikan tujuanmu.")}</p>${meta?`<div class="pair"><div><small>BMR</small><p class="metric">${fmt(target.energy.bmr_kcal)}</p></div><div><small>TDEE (${tr("kkal")}/hari)</small><p class="metric">${fmt(target.energy.tdee_kcal)}</p></div></div><p>${esc(tr(meta.macro_standard))}</p>`:''}<p class="fine">${tr("Pengali aktivitas dan penyesuaian tujuan mengikuti aturan produk. Perhitungan ini berupa estimasi untuk dewasa sehat. Gram dari foto perlu diperiksa sebelum disimpan.")}</p></section><h2 style="margin-top:24px">${tr("Kandungan gizi makanan")}</h2><section class="card"><p>${tr("Katalog memakai nilai per 100 g bagian yang dapat dimakan. Nilai tiap porsi dihitung dari beratnya. Cocokkan cara pengolahan dan timbang bagian yang dimakan.")}</p><p><a href="https://repository.kemkes.go.id/book/777" target="_blank" rel="noopener">Tabel Komposisi Pangan Indonesia (2017)</a> ${tr("dan")} <a href="https://fdc.nal.usda.gov/download-datasets/" target="_blank" rel="noopener">USDA FoodData Central, SR Legacy</a> ${tr("menjadi sumber katalog. Jika sumber tidak mencantumkan serat, aplikasi menampilkan “Serat belum tersedia”.")}</p><p>${tr("Analisis 95 kultivar oat menunjukkan perbedaan komposisi antarvarietas. Untuk oat kemasan, kamu juga bisa mencatat nilai pada label melalui Makanan pribadi.")} <a href="https://doi.org/10.1038/s41538-026-00800-z" target="_blank" rel="noopener">${tr("Baca penelitian oat di npj Science of Food")} ↗</a></p></section><p class="fine">${tr("Foto membantu mengenali bahan dan memperkirakan porsi. Timbangan dan label produk dapat membantu mengoreksi hasil, terutama untuk bahan tersembunyi seperti minyak.")} <a href="https://doi.org/10.1017/S0029665116002913" target="_blank" rel="noopener noreferrer">Boushey et al. (2017) ↗</a></p><h2 style="margin-top:24px">${tr("Rekomendasi menu")}</h2><section class="card"><p>${tr("Menu menggunakan target energi profil dan kandungan tiap bahan dari katalog. Pembagian energi per waktu makan adalah asumsi perencanaan MacroMate. Hall dkk. menjelaskan bagaimana keseimbangan energi berkaitan dengan perubahan berat badan seiring waktu.")}</p><a href="https://doi.org/10.1016/S0140-6736(11)60812-X" target="_blank" rel="noopener noreferrer">Hall et al. (2011) · The Lancet ↗</a></section><h2 style="margin-top:24px">${tr("Referensi")}</h2><section class="card dois">${refs.map(r=>`<div class="refrow"><strong>${esc(r.author)}</strong><p class="sub">${esc(tr(r.topic))} · <a href="${esc(r.url)}" target="_blank" rel="noopener">${tr("Buka DOI")} ↗</a></p></div>`).join('')}</section></article>`;
}

async function render(){
 $('[name=birth_date]')?._flatpickr?.destroy();
 $('#pickday')?._flatpickr?.destroy();
 const id=++serial;
 if(!session()){authScreen();return}
 let page=location.hash.slice(1)||'hari';if(!routes[page])page='hari';

 // Fast path for main dashboard: Stale-While-Revalidate + single /dashboard/bundle call
 if(page==='hari'){
  const cached=cacheGet(bundleKey(day,lang),7*86400000);
  if(cached?.profile&&cached?.daily){
   profile=cached.profile;
   setScanProvider(profile.scan_provider);
   setRecentFoods(cached.recent_foods);
   if(!profile.biometrics){nav('profil');profileScreen();return;}
   nav('hari');refreshReminder();
   curBundle=cached;
   dash(cached.daily,cached.water,cached.weekly,cached.weight,cached);
  }else{
   nav('hari');
   dashboardSkeleton();
  }
  try{
   const b=await api('/dashboard/bundle?date='+encodeURIComponent(day));
   if(id!==serial)return;
   profile=b.profile;
   setScanProvider(profile.scan_provider);
   setRecentFoods(b.recent_foods);
   saveBundleCache(b,day,lang);
   if(!profile.biometrics){nav('profil');profileScreen();return;}
   refreshReminder();
   const nextSnap=JSON.stringify({data:b.daily,water:b.water,weekly:b.weekly,weight:b.weight});
   if(nextSnap!==lastDashboard||!cached){
    dash(b.daily,b.water,b.weekly,b.weight,b);
   }
  }catch(e){
   if(id===serial&&!cached){
    root.innerHTML=("<div class=\"box card\"><h2>"+tr("Halaman belum termuat")+"</h2><p class=\"error\"></p><button class=\"btn\" id=\"retry\">"+tr("Coba lagi")+"</button></div>");
    root.querySelector('.error').textContent=e.message;
    $('#retry').onclick=render;
   }
  }
  return;
 }

 try{
  const cachedProf=profile||cacheGet('profile',86400000);
  if(cachedProf){profile=cachedProf;setScanProvider(profile.scan_provider);}
  else{profile=await api('/profile');if(id!==serial)return;setScanProvider(profile.scan_provider);cacheSet('profile',profile);}
  if(!profile.biometrics&&page==='hari')page='profil';
  nav(page);refreshReminder();
  if(page==='menu')plannerScreen(root,profile,()=>{day=today();location.hash='hari'});
  if(page==='olahraga')workoutScreen();
  if(page==='profil'){
   profileScreen();
   // Silently refresh profile in background
   api('/profile').then(p=>{if(id===serial){profile=p;cacheSet('profile',p)}}).catch(()=>{});
  }
  if(page==='sains'){const [refs,t]=await Promise.all([api('/references/scientific'),api('/targets/active')]);if(id===serial)science(refs,t)}
 }catch(e){if(id===serial){root.innerHTML=("<div class=\"box card\"><h2>"+tr("Halaman belum termuat")+"</h2><p class=\"error\"></p><button class=\"btn\" id=\"retry\">"+tr("Coba lagi")+"</button></div>");root.querySelector('.error').textContent=e.message;$('#retry').onclick=render}}
}

function handleResume(){
 const now=Date.now();
 if(now-lastResumeAt<1500)return;
 lastResumeAt=now;
 if(session()&&!$('#modal').open&&(!location.hash||location.hash==='#hari'))silentRefreshDay();
}
window.addEventListener('hashchange',()=>{close();render()});
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')handleResume()});
window.addEventListener('macromate-resume',handleResume);
render();

let syncing=false;
setInterval(async()=>{
 const dateField=$('#pickday');
 if(syncing||!dateField||document.hidden||!session()||$('#modal').open||dateField===document.activeElement)return;
 syncing=true;
 try{await silentRefreshDay()}
 finally{syncing=false}
},60000);
