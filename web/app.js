import './tanya-gizi.js';
import {tr,lang,locale,setLanguage} from './language.js?v=menu-2';
import {$,esc,fmt,nutrientText,today,meals,sources,field,select,session,setSession,api,modal,close,notice,submit,dateText} from './core.js?v=menu-2';
import {openLog,reviewDraft,setScanProvider} from './log.js?v=gemini-1';
import {plannerScreen} from './planner.js?v=menu-2';
import {refreshReminder,reminderSettings} from './reminder.js?v=menu-2';
let day=today(),profile,serial=0,lastDashboard='';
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

// Dark mode toggle & persistence
const themeBtn=$('#theme-toggle');
function currentTheme(){return document.documentElement.dataset.theme==='dark'?'dark':'light'}
function applyTheme(mode,persist=true){
 const dark=mode==='dark';
 if(dark)document.documentElement.dataset.theme='dark';
 else delete document.documentElement.dataset.theme;
 if(persist)try{localStorage.setItem('macromate-theme',mode)}catch{}
 const meta=document.querySelector('meta[name=theme-color]');
 if(meta)meta.content=dark?'#121b17':'#233c30';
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
 document.title=lang==='en'?'VibeFuel — Daily food journal':'VibeFuel — Jurnal gizi harian';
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
 setChatAvailable(false);
 $('[name=birth_date]')?._flatpickr?.destroy();
 refreshReminder();$('#nav').innerHTML='';$('#account').innerHTML='';
 const passPlaceholder=register
  ? words('Min. 10 karakter (huruf besar, kecil, angka, simbol)','Min. 10 chars (upper, lower, number, symbol)')
  : words('Masukkan kata sandi','Enter password');
 root.innerHTML=`<section class="welcome"><div class="authbox"><p class="eyebrow">${tr("Jurnal pribadi")}</p><h1>${register?(tr("Mulai jurnal <em>gizimu.</em>")):(tr("Kembali ke <em>jurnalmu.</em>"))}</h1><p class="sub">${register?(tr("Buat akun untuk menyimpan target dan menyinkronkan catatan di perangkatmu.")):(tr("Masuk untuk melihat asupan, target harian, dan catatan makanmu."))}</p><form>${field('Email','email','email','autocomplete="email" maxlength="254" placeholder="nama@contoh.id"')}${field((tr("Kata sandi")),'password','password',`minlength="${register?10:8}" maxlength="128" autocomplete="${register?'new-password':'current-password'}" placeholder="${passPlaceholder}"`)}${register?`<p class="fine" style="margin:-8px 0 12px">${words('Gunakan minimal 10 karakter dengan kombinasi huruf besar, huruf kecil, angka, dan simbol (!@#$%).','Use at least 10 characters with uppercase, lowercase, number, and symbol (!@#$%).')}</p><div class="pair">${field((tr("Tanggal lahir")),'birth_date','date',`max="${today()}"`)}${select((tr("Jenis kelamin")),'gender',{male:(tr("Laki-laki")),female:(tr("Perempuan"))})}</div><label class="check"><input name="disclaimer" type="checkbox" required><span>${tr("Saya memahami hasil ini merupakan estimasi untuk dewasa sehat usia 18–60 tahun. Untuk kebutuhan medis, saya akan berkonsultasi dengan dokter atau ahli gizi.")}</span></label>`:''}<p class="error" role="alert"></p><button class="btn full" type="submit">${register?(tr("Buat akun")):(tr("Masuk"))} <span aria-hidden="true">→</span></button></form><p class="sub center" style="margin:16px 0">${register?(tr("Sudah punya akun?")):(tr("Baru di MacroMate?"))} <button class="link" id="switch">${register?(tr("Masuk")):(tr("Buat akun"))}</button></p></div><aside class="poster" aria-label="${tr("Ilustrasi buah untuk jurnal makan")}"><p class="eyebrow">MacroMate / ${tr("Jurnal")} gizi</p><div class="display">${tr("Isi piring,<br><em>hari demi hari.</em>")}</div><div class="poster-art" aria-hidden="true"><i class="fruit slice"></i><i class="fruit leaf"></i><i class="fruit half"></i></div><div class="poster-foot"><span>${tr("Catatan makan harian")}</span><span>${tr("Energi & makronutrien")}</span></div></aside></section>`;
 $('#switch').onclick=()=>authScreen(!register);
 if(register) attachCalendar($('[name=birth_date]'),(tr("Tanggal lahir")));
 submit(root.querySelector('form'),async data=>{if(register){if(!data.birth_date){$('[name=birth_date]')._flatpickr?.open();throw Error((tr("Pilih tanggal lahir terlebih dahulu.")))}data.disclaimer=true;}setSession(await api('/auth/'+(register?'register':'login'),'POST',data));await render()});
}

function nav(page){
 setChatAvailable(true);
 $('#nav').innerHTML=Object.entries(routes).filter(([key])=>key!=='profil').map(([k,v])=>`<a href="#${k}" ${page===k?'class="active" aria-current="page"':''}>${v}</a>`).join('');
 $('#account').innerHTML=`<a class="round profile-icon" href="#profil" aria-label="${tr("Edit profil")}" title="${tr("Edit profil")}" ${page==='profil'?'aria-current="page"':''}><i aria-hidden="true"></i></a>`;
}

function profileScreen(){
 const b=profile.biometrics||{},u=profile.user;
 root.innerHTML=`<div class="box"><p class="eyebrow">${tr("Data pribadi")}</p><h1>${b.id?(tr("Profil dan target")):(tr("Hitung target awal"))}</h1><p class="sub">${esc(u.email)} · ${tr("Lahir")} ${esc(u.birth_date)}</p><form class="card" id="profile-form">${field((tr("Nama tampilan")),'display_name','text',`maxlength="100" autocomplete="name" value="${esc(u.display_name||'')}"`).replace(' required','')}<div class="pair">${field((tr("Tanggal lahir")),'birth_date','date',`value="${esc(u.birth_date)}" max="${today()}"`)}${select((tr("Jenis kelamin")),'gender',{male:(tr("Laki-laki")),female:(tr("Perempuan"))},u.gender)}</div><div class="pair">${field((tr("Berat badan (kg)")),'weight_kg','number',`min="25" max="300" step="0.1" value="${b.weight_kg??''}"`)}${field((tr("Tinggi badan (cm)")),'height_cm','number',`min="100" max="250" step="0.1" value="${b.height_cm??''}"`)}</div>${select((tr("Aktivitas harian")),'activity_level',{sedentary:(tr("Sedenter · banyak duduk")),light:(tr("Ringan")),moderate:(tr("Sedang")),heavy:(tr("Berat")),very_heavy:(tr("Sangat berat"))},b.activity_level)}${select((tr("Tujuan")),'goal_type',{maintain:(tr("Menjaga berat badan")),lose:(tr("Menurunkan berat badan")),gain:(tr("Menaikkan berat badan"))},b.goal_type)}${select((tr("Distribusi makronutrien")),'macro_mode',{general:(tr("Umum · AMDR")),active:(tr("Aktif / olahraga"))},b.macro_mode)}<p class="fine">${tr("Perubahan berlaku mulai hari ini (WIB). Target pada hari sebelumnya tetap tersimpan.")}</p><p class="error" role="alert"></p><button class="btn" type="submit">${tr("Simpan dan hitung target")}</button></form><div id="reminder-settings"></div>
 <section class="card security-card"><h2>${words('Keamanan akun','Account security')}</h2><p class="fine" id="sessions-info">${words('Memeriksa sesi aktif…','Checking active sessions…')}</p><form id="password-form">${field(words('Kata sandi saat ini','Current password'),'current_password','password','minlength="8" maxlength="128" autocomplete="current-password"')}${field(words('Kata sandi baru','New password'),'new_password','password','minlength="10" maxlength="128" autocomplete="new-password" placeholder="Min. 10 karakter (besar, kecil, angka, simbol)"')}<p class="error" role="alert"></p><button class="ghost" type="submit">${words('Ganti kata sandi','Change password')}</button></form><div class="actions" style="margin-top:14px"><button class="ghost" id="logout">${tr("Keluar")}</button><button class="ghost" id="logout-all">${words('Keluar dari semua perangkat','Sign out all devices')}</button></div></section></div>`;
 const reminderBox=$('#reminder-settings');
 reminderSettings(reminderBox).catch(e=>{if(reminderBox.isConnected)reminderBox.textContent=e.message});
 api('/auth/sessions').then(s=>{if($('#sessions-info'))$('#sessions-info').textContent=words(`Sesi perangkat aktif saat ini: ${s.active_sessions}`,`Active device sessions: ${s.active_sessions}`)}).catch(()=>{});
 submit($('#password-form'),async d=>{
  await api('/auth/change-password','POST',d);
  $('#password-form').reset();
  notice(words('Kata sandi berhasil diperbarui. Sesi perangkat lain telah dikeluarkan.','Password updated. Other device sessions were signed out.'));
 });
 $('#logout').onclick=async()=>{try{await api('/auth/logout','POST');setSession(null);close();location.hash='hari';authScreen()}catch(e){notice(e.message)}};
 $('#logout-all').onclick=async()=>{if(!window.confirm(words('Keluar dari semua perangkat yang sedang masuk?','Sign out from all signed-in devices?')))return;try{await api('/auth/logout-all','POST');setSession(null);close();location.hash='hari';authScreen()}catch(e){notice(e.message)}};
 attachCalendar($('[name=birth_date]'),(tr("Tanggal lahir")),u.birth_date);
 submit($('#profile-form'),async d=>{d.weight_kg=+d.weight_kg;d.height_cm=+d.height_cm;await api('/profile','PUT',d);day=today();location.hash='hari';await render();notice((tr("Target harian sudah diperbarui.")))});
}

function workoutScreen(data){
 root.innerHTML=`<article class="box"><p class="eyebrow">${words('Panduan aktivitas','Activity guide')}</p><h1>${words('Saran <em>olahraga.</em>','Workout <em>guide.</em>')}</h1>
 <section class="card"><span class="badge">BMI ${fmt(data.bmi,1)}</span><h2 style="margin-top:12px">${esc(data.title)}</h2><p>${esc(data.summary)}</p>
 <div class="weekly-stats"><div><small>${words('Target kardio mingguan','Weekly cardio target')}</small><strong>${data.weekly_cardio_min[0]}–${data.weekly_cardio_min[1]} ${words('menit','min')}</strong></div><div><small>${words('Latihan kekuatan','Strength training')}</small><strong>${esc(data.strength_days)}</strong></div><div><small>${words('Target langkah harian','Daily step goal')}</small><strong>${esc(data.daily_steps)}</strong></div></div></section>
 <div class="workout-grid">${data.sessions.map(s=>`<section class="card workout-card"><span class="eyebrow">${esc(s.category)}</span><h3>${esc(s.name)}</h3><div class="workout-meta"><span>${esc(s.frequency)}</span><span>·</span><span>${s.duration_min} ${words('menit','min')}</span><span>·</span><span>≈ ${fmt(s.estimated_kcal)} ${tr("kkal")}</span></div><p class="fine">${esc(s.tip)}</p></section>`).join('')}</div>
 <section class="card"><h3>${words('Catatan keamanan','Safety notes')}</h3><ul class="list">${data.safety_notes.map(n=>`<li>${esc(n)}</li>`).join('')}</ul><p class="fine" style="margin-top:10px"><a href="${esc(data.reference.url)}" target="_blank" rel="noopener noreferrer">${esc(data.reference.name)} ↗</a></p></section></article>`;
}

function weekChart(rows){
 const map=Object.fromEntries(rows.map(r=>[r.logged_date,r.calories]));const bars=[];
 for(let i=6;i>=0;i--){const dt=new Date(day+'T12:00:00Z');dt.setUTCDate(dt.getUTCDate()-i);const d=dt.toISOString().slice(0,10);bars.push([d,map[d]||0,dt.toLocaleDateString(locale,{weekday:'short',timeZone:'UTC'})])}
 const max=Math.max(1,...bars.map(b=>b[1]));
 return bars.map(([d,n,label])=>`<div title="${d} · ${fmt(n)} ${tr("kkal")}"><b>${fmt(n)}</b><i style="height:${Math.max(2,72*n/max)}px"></i>${label}</div>`).join('');
}

function macroBars(t,used){
 return Object.entries({carbs_g:[(tr("Karbohidrat")),'#b4d579'],protein_g:['Protein','#edaa78'],fat_g:[(tr("Lemak")),'#d4a6ba']}).map(([k,[label,color]])=>`<div><p><strong>${label}</strong><span>${fmt(used[k],1)} / ${t?fmt(t[k],1):'—'} g</span></p><div class="track"><i style="width:${t?Math.min(100,100*used[k]/t[k]):0}%;background:${color}"></i></div></div>`).join('');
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

function dash(data, water, weekly){
 $('#pickday')?._flatpickr?.destroy();
 lastDashboard=JSON.stringify({data,water,weekly});
 const t=data.target,cal=data.consumed.calories,goal=t?.energy.target_calories,pc=goal?Math.round(100*cal/goal):0;
 const displayName=profile?.user?.display_name?.trim();
 const entries=k=>data.meals.filter(m=>m.meal_type===k);
 const lastWaterId=water?.entries?.[0]?.id||'';
 root.innerHTML=`<div class="top"><div><p class="eyebrow">${esc(dateText(day))}</p><h1>${displayName?`${tr("Halo")}, <em>${esc(displayName)}</em>`:tr("Jurnal <em>harian.</em>")}</h1></div><div class="actions"><input class="date-control" id="pickday" aria-label="${tr("Tanggal jurnal")}" type="date" value="${day}" max="${today()}"><button class="btn" id="add">＋ ${tr("Catat makan")}</button></div></div>
 <section id="weight-progress" class="card"></section>
 <div class="summary"><section class="energy card"><div><p class="eyebrow">${tr("Energi tercatat")}</p><h2>${fmt(cal)} <small>${tr("kkal")}</small></h2><div class="fine">${goal?`${tr("dari")} ${fmt(goal)} ${tr("kkal")} · ${fmt(Math.abs(goal-cal))} ${tr("kkal")} ${goal>=cal?(tr("tersisa")):(tr("di atas target"))}`:(tr("Belum ada target pada tanggal ini"))}</div></div><div class="ring" style="--pct:${Math.min(pc,100)}%"><span>${pc}%</span></div></section>
 <section class="card macro"><p class="eyebrow">${tr("Makronutrien")}</p>${macroBars(t?.macronutrients,data.consumed)}</section></div>
 <div id="calorie-progress"></div><div class="journal-grid"><section class="card"><div class="section-head"><h2>${tr("Catatan makan")}</h2><span class="badge">${data.meals.length} ${tr("catatan")}</span></div>
 ${data.drafts.map((m,i)=>`<div class="draft rowline"><span>${tr("Draf foto")} · ${meals[m.meal_type]}</span><button class="link" data-draft="${i}">${tr("Periksa")}</button></div>`).join('')}
 ${Object.entries(meals).map(([k,label],i)=>`<div class="meal"><span class="tile"><i>${['☼','◒','☾','✧'][i]}</i></span><div><strong>${label}</strong><small>${entries(k).length?esc(entries(k).map(m=>m.items.map(x=>x.item_name).join(', ')).join(' · ')):(tr("Belum ada makanan"))}</small></div><button class="ghost" data-meal="${k}">${entries(k).length?(tr("Lihat")):(tr("Catat"))}</button></div>`).join('')}
 ${water?`<div class="water-card"><div class="rowline"><strong>💧 ${words('Air minum','Water intake')}</strong><span>${fmt(water.consumed_ml)} / ${fmt(water.target_ml)} ml (${water.percent}%)</span></div><div class="water-bar"><i style="width:${water.percent}%"></i></div><div class="water-actions"><button class="ghost" type="button" data-water="250">+250 ml</button><button class="ghost" type="button" data-water="500">+500 ml</button>${lastWaterId?`<button class="link" type="button" id="water-undo">${words('Batalkan terakhir','Undo last')}</button>`:''}</div></div>`:''}</section>
 <aside class="stack"><section class="card"><p class="eyebrow">${tr("Energi")} · ${tr("kkal")}</p><h2>${tr("Tujuh hari")}</h2><div class="week">${weekChart(data.week)}</div>
 ${weekly?`<div class="weekly-stats"><div><small>${words('Rata-rata kalori','Avg calories')}</small><strong>${fmt(weekly.averages.calories)} ${tr("kkal")}</strong></div><div><small>${words('Rata-rata protein','Avg protein')}</small><strong>${fmt(weekly.averages.protein_g,1)} g</strong></div><div><small>${words('Rata-rata serat','Avg fiber')}</small><strong>${fmt(weekly.averages.fiber_g,1)} g</strong></div><div><small>${words('Konsistensi','Streak')}</small><strong>${weekly.streak_days} ${words('hari','days')}</strong></div></div>`:''}
 <div class="export-row"><button class="ghost" type="button" id="export-csv">⬇ ${words('Ekspor CSV (7 hari)','Export CSV (7d)')}</button><button class="ghost" type="button" id="print-pdf">🖨 ${words('Cetak / PDF','Print / PDF')}</button></div></section>
 ${t?`<section class="card"><p class="eyebrow">${tr("Target harian")}</p><p class="metric">${fmt(goal)} <small>${tr("kkal")}</small></p><p class="fine">BMR ${fmt(t.energy.bmr_kcal)} · TDEE ${fmt(t.energy.tdee_kcal)} ${tr("kkal")}</p><div class="rowline"><a href="#olahraga">${words('Saran olahraga','Workouts')} ↗</a><a href="#sains">${tr("Dasar ilmiah")} ↗</a></div></section>`:''}</aside></div>`;
 attachCalendar($('#pickday'),(tr("Tanggal jurnal")),day);
 $('#pickday').onchange=e=>{if(e.target.value && e.target.value<=today()){day=e.target.value;render()}};
 $('#add').onclick=()=>openLog(day,'lunch',render);
 root.querySelectorAll('[data-water]').forEach(b=>b.onclick=async()=>{
  try{await api('/water','POST',{amount_ml:+b.dataset.water,logged_date:day});await render()}catch(e){notice(e.message)}
 });
 if($('#water-undo'))$('#water-undo').onclick=async()=>{
  try{await api('/water/'+encodeURIComponent(lastWaterId),'DELETE');await render()}catch(e){notice(e.message)}
 };
 if($('#export-csv'))$('#export-csv').onclick=async()=>{
  try{
   const blob=await api('/reports/export?days=7','GET',undefined,false,true);
   const u=URL.createObjectURL(blob);const a=document.createElement('a');a.href=u;a.download='macromate-laporan-7hari.csv';document.body.append(a);a.click();a.remove();URL.revokeObjectURL(u);
  }catch(e){notice(e.message)}
 };
 if($('#print-pdf'))$('#print-pdf').onclick=()=>window.print();
 root.querySelectorAll('[data-draft]').forEach(b=>b.onclick=()=>reviewDraft(data.drafts[+b.dataset.draft],render));
 root.querySelectorAll('[data-meal]').forEach(b=>b.onclick=()=>{const k=b.dataset.meal;const list=entries(k);
 if(!list.length)return openLog(day,k,render);
 modal(meals[k],`<ul class="list">${list.map(m=>`<li><div class="rowline"><b>${fmt(m.total_calories)} ${tr("kkal")}</b><div class="meal-actions"><button class="link" data-dup="${esc(m.id)}">${words('Catat ulang','Log again')}</button><button class="link" data-fav="${esc(m.id)}">★ ${words('Favorit','Favorite')}</button><button class="link" data-del="${esc(m.id)}">${tr("Hapus")}</button></div></div>${m.items.map(i=>`<small>${esc(i.item_name)} · ${fmt(i.weight_g,1)} g · ${fmt(i.calories,1)} ${tr("kkal")} · ${esc(sources[i.data_source_label]||i.data_source_label)}</small><small class="nutrients">${esc(nutrientText(i))}</small>`).join('<br>')}</li>`).join('')}</ul><button class="btn" id="more">＋ ${tr("Tambah makanan")}</button>`);
 $('#more').onclick=()=>openLog(day,k,render);
 $('#modal-body').querySelectorAll('[data-dup]').forEach(btn=>btn.onclick=async()=>{
  try{await api(`/meals/${btn.dataset.dup}/duplicate`,'POST',{logged_date:today(),meal_type:k});close();day=today();await render();notice(words('Catatan disalin ke hari ini.','Meal copied to today.'))}catch(e){notice(e.message)}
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
 $('#modal-body').querySelectorAll('[data-del]').forEach(del=>del.onclick=async()=>{if(!window.confirm((tr("Hapus catatan makan ini?"))))return;try{await api('/meals/'+del.dataset.del,'DELETE');close();await render()}catch(e){notice(e.message)}});
 });
}

function science(refs,target){
 const meta=target?.scientific_metadata;
 root.innerHTML=`<article class="box"><p class="eyebrow">${tr("Transparansi")}</p><h1>${tr("Dasar <em>ilmiah.</em>")}</h1><section class="card"><span class="badge">${tr("Berbasis Jurnal Ilmiah")}</span><h2 style="margin-top:14px">${tr("Bagaimana target dihitung?")}</h2><p>${tr("Energi istirahat memakai Mifflin–St Jeor. Estimasi kebutuhan harian memakai pengali aktivitas sesuai profil. Target kemudian menyesuaikan tujuanmu.")}</p>${meta?`<div class="pair"><div><small>BMR</small><p class="metric">${fmt(target.energy.bmr_kcal)}</p></div><div><small>TDEE (${tr("kkal")}/hari)</small><p class="metric">${fmt(target.energy.tdee_kcal)}</p></div></div><p>${esc(tr(meta.macro_standard))}</p>`:''}<p class="fine">${tr("Pengali aktivitas dan penyesuaian tujuan mengikuti aturan produk. Perhitungan ini berupa estimasi untuk dewasa sehat. Gram dari foto perlu diperiksa sebelum disimpan.")}</p></section><h2 style="margin-top:24px">${tr("Kandungan gizi makanan")}</h2><section class="card"><p>${tr("Katalog memakai nilai per 100 g bagian yang dapat dimakan. Nilai tiap porsi dihitung dari beratnya. Cocokkan cara pengolahan dan timbang bagian yang dimakan.")}</p><p><a href="https://repository.kemkes.go.id/book/777" target="_blank" rel="noopener">Tabel Komposisi Pangan Indonesia (2017)</a> ${tr("dan")} <a href="https://fdc.nal.usda.gov/download-datasets/" target="_blank" rel="noopener">USDA FoodData Central, SR Legacy</a> ${tr("menjadi sumber katalog. Jika sumber tidak mencantumkan serat, aplikasi menampilkan “Serat belum tersedia”.")}</p><p>${tr("Analisis 95 kultivar oat menunjukkan perbedaan komposisi antarvarietas. Untuk oat kemasan, kamu juga bisa mencatat nilai pada label melalui Makanan pribadi.")} <a href="https://doi.org/10.1038/s41538-026-00800-z" target="_blank" rel="noopener">${tr("Baca penelitian oat di npj Science of Food")} ↗</a></p></section><p class="fine">${tr("Foto membantu mengenali bahan dan memperkirakan porsi. Timbangan dan label produk dapat membantu mengoreksi hasil, terutama untuk bahan tersembunyi seperti minyak.")} <a href="https://doi.org/10.1017/S0029665116002913" target="_blank" rel="noopener noreferrer">Boushey et al. (2017) ↗</a></p><h2 style="margin-top:24px">${tr("Rekomendasi menu")}</h2><section class="card"><p>${tr("Menu menggunakan target energi profil dan kandungan tiap bahan dari katalog. Pembagian energi per waktu makan adalah asumsi perencanaan VibeFuel. Hall dkk. menjelaskan bagaimana keseimbangan energi berkaitan dengan perubahan berat badan seiring waktu.")}</p><a href="https://doi.org/10.1016/S0140-6736(11)60812-X" target="_blank" rel="noopener noreferrer">Hall et al. (2011) · The Lancet ↗</a></section><h2 style="margin-top:24px">${tr("Referensi")}</h2><section class="card dois">${refs.map(r=>`<div class="refrow"><strong>${esc(r.author)}</strong><p class="sub">${esc(tr(r.topic))} · <a href="${esc(r.url)}" target="_blank" rel="noopener">${tr("Buka DOI")} ↗</a></p></div>`).join('')}</section></article>`;
}

async function render(){
 $('[name=birth_date]')?._flatpickr?.destroy();
 $('#pickday')?._flatpickr?.destroy();
 const id=++serial;
 if(!session()){authScreen();return}
 try{
  profile=await api('/profile');if(id!==serial)return;setScanProvider(profile.scan_provider);
  let page=location.hash.slice(1)||'hari';if(!routes[page])page='hari';
  if(!profile.biometrics&&page==='hari')page='profil';
  nav(page);refreshReminder();
  if(page==='menu')plannerScreen(root,profile,()=>{day=today();location.hash='hari'});
  if(page==='olahraga'){const w=await api('/workouts/recommendations?language='+lang);if(id===serial)workoutScreen(w)}
  if(page==='profil')profileScreen();
  if(page==='hari'){
   const [d,w,wk]=await Promise.all([
    api('/dashboard/daily?date='+day),
    api('/water?date='+day).catch(()=>null),
    api('/dashboard/weekly?date='+day).catch(()=>null),
   ]);
   if(id===serial)dash(d,w,wk);
  }
  if(page==='sains'){const [refs,t]=await Promise.all([api('/references/scientific'),api('/targets/active')]);if(id===serial)science(refs,t)}
 }catch(e){if(id===serial){root.innerHTML=("<div class=\"box card\"><h2>"+tr("Halaman belum termuat")+"</h2><p class=\"error\"></p><button class=\"btn\" id=\"retry\">"+tr("Coba lagi")+"</button></div>");root.querySelector('.error').textContent=e.message;$('#retry').onclick=render}}
}

window.addEventListener('hashchange',()=>{close();render()});
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&session()&&!$('#modal').open&&(!location.hash||location.hash==='#hari'))render()});
window.addEventListener('macromate-resume',()=>{if(session()&&!$('#modal').open&&(!location.hash||location.hash==='#hari'))render()});
render();

// Light background sync (60s instead of 15s) to reduce battery & Railway traffic.
let syncing=false;
setInterval(async()=>{
 const dateField=$('#pickday');
 if(syncing||!dateField||document.hidden||!session()||$('#modal').open||dateField===document.activeElement)return;
 const stamp=serial,selected=day;
 syncing=true;
 try{
   const [next,w,wk]=await Promise.all([
    api('/dashboard/daily?date='+selected),
    api('/water?date='+selected).catch(()=>null),
    api('/dashboard/weekly?date='+selected).catch(()=>null),
   ]);
   if(stamp===serial&&day===selected&&!$('#modal').open&&$('#pickday')===dateField&&!dateField?._flatpickr?.isOpen&&document.activeElement!==dateField&&JSON.stringify({data:next,water:w,weekly:wk})!==lastDashboard)dash(next,w,wk);
 }catch{}
 finally{syncing=false}
},60000);
