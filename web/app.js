import {confirmAction, discardInput} from './confirm-actions.js';
import {setChatAvailable} from './tanya-gizi.js?v=login-1';
import {showProgress} from './milestones.js';
import {tr,lang,locale,setLanguage} from './language.js?v=menu-2';
import {$,esc,fmt,nutrientText,today,meals,sources,field,select,session,setSession,api,modal,close,notice,submit,dateText} from './core.js?v=menu-2';
import {openLog,reviewDraft,setScanProvider} from './log.js?v=gemini-1';
import {plannerScreen} from './planner.js?v=menu-2';
import {refreshReminder,reminderSettings} from './reminder.js?v=menu-2';
let day=today(),profile,serial=0,lastDashboard='';
const routes={get hari(){return tr("Jurnal")},get menu(){return tr("Menu")},get profil(){return tr("Profil")},get sains(){return tr("Dasar ilmiah")}};
const root=$('#app');
function allowClose(){
 const modal=$('#modal');
 return !(modal.dataset.edited || modal.querySelector('#basket .basketrow, #preview:not([hidden])')) || discardInput();
}
$('#close').onclick=async()=>{if(await allowClose())close()};
$('#modal').addEventListener('cancel',async event=>{event.preventDefault();if(await allowClose())close()});
$('#modal').addEventListener('input',event=>{
 if(event.target.matches('textarea, select, input:not(#query)'))$('#modal').dataset.edited='1';
});
$('#modal').addEventListener('close',()=>{delete $('#modal').dataset.edited});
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
 document.querySelector('.brand').setAttribute('aria-label',lang==='en'?'VibeFuel, home':'VibeFuel, beranda');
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
 root.innerHTML=`<section class="welcome"><div class="authbox"><p class="eyebrow">${tr("Jurnal pribadi")}</p><h1>${register?(tr("Mulai jurnal <em>gizimu.</em>")):(tr("Kembali ke <em>jurnalmu.</em>"))}</h1><p class="sub">${register?(tr("Buat akun untuk menyimpan target dan menyinkronkan catatan di perangkatmu.")):(tr("Masuk untuk melihat asupan, target harian, dan catatan makanmu."))}</p><form>${field('Email','email','email','autocomplete="email" maxlength="254" placeholder="nama@contoh.id"')}${field((tr("Kata sandi")),'password','password',`minlength="8" maxlength="128" autocomplete="${register?'new-password':'current-password'}" placeholder="${tr("Minimal 8 karakter")}"`)}${register?`<div class="pair">${field((tr("Tanggal lahir")),'birth_date','date',`max="${today()}"`)}${select((tr("Jenis kelamin")),'gender',{male:(tr("Laki-laki")),female:(tr("Perempuan"))})}</div><label class="check"><input name="disclaimer" type="checkbox" required><span>${tr("Saya memahami hasil ini merupakan estimasi untuk dewasa sehat usia 18–60 tahun. Untuk kebutuhan medis, saya akan berkonsultasi dengan dokter atau ahli gizi.")}</span></label>`:''}<p class="error" role="alert"></p><button class="btn full" type="submit">${register?(tr("Buat akun")):(tr("Masuk"))} <span aria-hidden="true">→</span></button></form><p class="sub center" style="margin:16px 0">${register?(tr("Sudah punya akun?")):(tr("Baru di VibeFuel?"))} <button class="link" id="switch">${register?(tr("Masuk")):(tr("Buat akun"))}</button></p></div><aside class="poster" aria-label="${tr("Ilustrasi buah untuk jurnal makan")}"><p class="eyebrow">VibeFuel / ${tr("Jurnal")} gizi</p><div class="display">${tr("Isi piring,<br><em>hari demi hari.</em>")}</div><div class="poster-art" aria-hidden="true"><i class="fruit slice"></i><i class="fruit leaf"></i><i class="fruit half"></i></div><div class="poster-foot"><span>${tr("Catatan makan harian")}</span><span>${tr("Energi & makronutrien")}</span></div></aside></section>`;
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
 root.innerHTML=`<div class="box"><p class="eyebrow">${tr("Data pribadi")}</p><h1>${b.id?(tr("Profil dan target")):(tr("Hitung target awal"))}</h1><p class="sub">${esc(u.email)} · ${tr("Lahir")} ${esc(u.birth_date)}</p><form class="card">${field((tr("Nama tampilan")),'display_name','text',`maxlength="100" autocomplete="name" value="${esc(u.display_name||'')}"`).replace(' required','')}<div class="pair">${field((tr("Tanggal lahir")),'birth_date','date',`value="${esc(u.birth_date)}" max="${today()}"`)}${select((tr("Jenis kelamin")),'gender',{male:(tr("Laki-laki")),female:(tr("Perempuan"))},u.gender)}</div><div class="pair">${field((tr("Berat badan (kg)")),'weight_kg','number',`min="25" max="300" step="0.1" value="${b.weight_kg??''}"`)}${field((tr("Tinggi badan (cm)")),'height_cm','number',`min="100" max="250" step="0.1" value="${b.height_cm??''}"`)}</div>${select((tr("Aktivitas harian")),'activity_level',{sedentary:(tr("Sedenter · banyak duduk")),light:(tr("Ringan")),moderate:(tr("Sedang")),heavy:(tr("Berat")),very_heavy:(tr("Sangat berat"))},b.activity_level)}${select((tr("Tujuan")),'goal_type',{maintain:(tr("Menjaga berat badan")),lose:(tr("Menurunkan berat badan")),gain:(tr("Menaikkan berat badan"))},b.goal_type)}${select((tr("Distribusi makronutrien")),'macro_mode',{general:(tr("Umum · AMDR")),active:(tr("Aktif / olahraga"))},b.macro_mode)}<p class="fine">${tr("Perubahan berlaku mulai hari ini (WIB). Target pada hari sebelumnya tetap tersimpan.")}</p><p class="error" role="alert"></p><button class="btn" type="submit">${tr("Simpan dan hitung target")}</button></form><div id="reminder-settings"></div><button class="ghost profile-logout" id="logout">${tr("Keluar")}</button></div>`;
 const reminderBox=$('#reminder-settings');
 reminderSettings(reminderBox).catch(e=>{if(reminderBox.isConnected)reminderBox.textContent=e.message});
 $('#logout').onclick=async()=>{if(!await confirmAction('Keluar dari akun VibeFuel di perangkat ini?','Sign out of VibeFuel on this device?','Keluar akun','Sign out'))return;try{await api('/auth/logout','POST');setSession(null);close();location.hash='hari';authScreen()}catch(e){notice(e.message)}};
 attachCalendar($('[name=birth_date]'),(tr("Tanggal lahir")),u.birth_date);
 submit(root.querySelector('form'),async d=>{d.weight_kg=+d.weight_kg;d.height_cm=+d.height_cm;if(!await confirmAction('Simpan profil dan perbarui target harian?','Save your profile and update your daily targets?','Simpan','Save'))return;await api('/profile','PUT',d);day=today();location.hash='hari';await render();notice((tr("Target harian sudah diperbarui.")))});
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
import {weightCard} from './weight.js';
function dash(data){
 $('#pickday')?._flatpickr?.destroy();
 lastDashboard=JSON.stringify(data);
 const t=data.target,cal=data.consumed.calories,goal=t?.energy.target_calories,pc=goal?Math.round(100*cal/goal):0;
 const displayName=profile?.user?.display_name?.trim();
 const entries=k=>data.meals.filter(m=>m.meal_type===k);
 root.innerHTML=`<div class="top"><div><p class="eyebrow">${esc(dateText(day))}</p><h1>${displayName?`${tr("Halo")}, <em>${esc(displayName)}</em>`:tr("Jurnal <em>harian.</em>")}</h1></div><div class="actions"><input class="date-control" id="pickday" aria-label="${tr("Tanggal jurnal")}" type="date" value="${day}" max="${today()}"><button class="btn" id="add">＋ ${tr("Catat makan")}</button></div></div>
 <section id="weight-progress" class="card"></section>
 <div class="summary"><section class="energy card"><div><p class="eyebrow">${tr("Energi tercatat")}</p><h2>${fmt(cal)} <small>${tr("kkal")}</small></h2><div class="fine">${goal?`${tr("dari")} ${fmt(goal)} ${tr("kkal")} · ${fmt(Math.abs(goal-cal))} ${tr("kkal")} ${goal>=cal?(tr("tersisa")):(tr("di atas target"))}`:(tr("Belum ada target pada tanggal ini"))}</div></div><div class="ring" style="--pct:${Math.min(pc,100)}%"><span>${pc}%</span></div></section>
 <section class="card macro"><p class="eyebrow">${tr("Makronutrien")}</p>${macroBars(t?.macronutrients,data.consumed)}</section></div>
 <div id="calorie-progress"></div><div class="journal-grid"><section class="card"><div class="section-head"><h2>${tr("Catatan makan")}</h2><span class="badge">${data.meals.length} ${tr("catatan")}</span></div>
 ${data.drafts.map((m,i)=>`<div class="draft rowline"><span>${tr("Draf foto")} · ${meals[m.meal_type]}</span><button class="link" data-draft="${i}">${tr("Periksa")}</button></div>`).join('')}
 ${Object.entries(meals).map(([k,label],i)=>`<div class="meal"><span class="tile"><i>${['☼','◒','☾','✧'][i]}</i></span><div><strong>${label}</strong><small>${entries(k).length?esc(entries(k).map(m=>m.items.map(x=>x.item_name).join(', ')).join(' · ')):(tr("Belum ada makanan"))}</small></div><button class="ghost" data-meal="${k}">${entries(k).length?(tr("Lihat")):(tr("Catat"))}</button></div>`).join('')}</section>
 <aside class="stack"><section class="card"><p class="eyebrow">${tr("Energi")} · ${tr("kkal")}</p><h2>${tr("Tujuh hari")}</h2><div class="week">${weekChart(data.week)}</div></section>${t?`<section class="card"><p class="eyebrow">${tr("Target harian")}</p><p class="metric">${fmt(goal)} <small>${tr("kkal")}</small></p><p class="fine">BMR ${fmt(t.energy.bmr_kcal)} · TDEE ${fmt(t.energy.tdee_kcal)} ${tr("kkal")}</p><a href="#sains">${tr("Dasar ilmiah")} ↗</a></section>`:''}</aside></div>`;
 if(t && data.progress)showProgress($('#calorie-progress'),data,profile.user.email);
 weightCard($('#weight-progress'));
 attachCalendar($('#pickday'),(tr("Tanggal jurnal")),day);
 $('#pickday').onchange=e=>{if(e.target.value && e.target.value<=today()){day=e.target.value;render()}};
 $('#add').onclick=()=>openLog(day,'lunch',render);
 root.querySelectorAll('[data-draft]').forEach(b=>b.onclick=()=>reviewDraft(data.drafts[+b.dataset.draft],render));
 root.querySelectorAll('[data-meal]').forEach(b=>b.onclick=()=>{const k=b.dataset.meal;const list=entries(k);
 if(!list.length)return openLog(day,k,render);
 modal(meals[k],`<ul class="list">${list.map(m=>`<li><div class="rowline"><b>${fmt(m.total_calories)} ${tr("kkal")}</b><button class="link" data-del="${esc(m.id)}">${tr("Hapus")}</button></div>${m.items.map(i=>`<small>${esc(i.item_name)} · ${fmt(i.weight_g,1)} g · ${fmt(i.calories,1)} ${tr("kkal")} · ${esc(sources[i.data_source_label])}</small><small class="nutrients">${esc(nutrientText(i))}</small>`).join('<br>')}</li>`).join('')}</ul><button class="btn" id="more">＋ ${tr("Tambah makanan")}</button>`);
 $('#more').onclick=()=>openLog(day,k,render);
 $('#modal-body').querySelectorAll('[data-del]').forEach(del=>del.onclick=async()=>{if(!await confirmAction("Hapus catatan makan ini?","Delete this meal?","Hapus","Delete"))return;try{await api('/meals/'+del.dataset.del,'DELETE');close();await render()}catch(e){notice(e.message)}});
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
  if(page==='profil')profileScreen();
  if(page==='hari'){const d=await api('/dashboard/daily?date='+day);if(id===serial)dash(d)}
  if(page==='sains'){const [refs,t]=await Promise.all([api('/references/scientific'),api('/targets/active')]);if(id===serial)science(refs,t)}
 }catch(e){if(id===serial){root.innerHTML=("<div class=\"box card\"><h2>"+tr("Halaman belum termuat")+"</h2><p class=\"error\"></p><button class=\"btn\" id=\"retry\">"+tr("Coba lagi")+"</button></div>");root.querySelector('.error').textContent=e.message;$('#retry').onclick=render}}
}
window.addEventListener('hashchange',()=>{close();render()});window.addEventListener('focus',()=>{if(session()&&!$('#modal').open&&document.visibilityState==='visible'&&(!location.hash||location.hash==='#hari'))render()});
render();

// Refresh the current day when another device logs a meal. Preserve open forms and date input.
let syncing=false;
setInterval(async()=>{
 const dateField=$('#pickday');
 if(syncing||!dateField||document.hidden||!session()||$('#modal').open||dateField===document.activeElement)return;
 const stamp=serial,selected=day;
 syncing=true;
 try{
   const next=await api('/dashboard/daily?date='+selected);
   if(stamp===serial&&day===selected&&!$('#modal').open&&$('#pickday')===dateField&&!dateField?._flatpickr?.isOpen&&document.activeElement!==dateField&&JSON.stringify(next)!==lastDashboard)dash(next);
 }catch{/* The next refresh retries, while the current journal stays readable. */}
 finally{syncing=false}
},15000);
