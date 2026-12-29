import {microDisclosureHtml,bindMicroDisclosure,hydrationOpsiCHtml,journalActivitySummaryHtml,olahragaActivityHtml,bindOlahragaActivity,getDayBurn,getIncludeBurn,setIncludeBurn,pushWaterLog,popWaterLog} from './activity.js?v=v5-2';
import './tanya-gizi.js?v=v5-2';
import {tr,words,lang,locale,isRtl,setLanguage} from './language.js?v=v5-2';
import {$,esc,fmt,nutrientText,today,defaultMealType,meals,sources,field,select,session,setSession,api,modal,close,notice,submit,dateText,cacheGet,cacheSet,cacheClearAll} from './core.js?v=v4-3';
import {openLog,reviewDraft,setScanProvider,prefetchCatalog,setRecentFoods} from './log.js?v=v4-3';
import {plannerScreen} from './planner.js?v=v4-3';
import {refreshReminder,reminderSettings} from './reminder.js?v=v4-3';
import {mountFastingCard} from './fasting.js?v=v4-3';
let day=today(),profile,serial=0,lastDashboard='',workoutState={goal:'',q:'',data:null},curBundle=null,lastResumeAt=0;
const routes={
  get hari(){return tr("Jurnal")},
  get menu(){return tr("Menu")},
  get olahraga(){return words("Olahraga","Workouts")},
  get profil(){return tr("Profil")},
  get sains(){return tr("Dasar ilmiah")}
};
const root=$('#app');
const IC={
 leaf:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg>',
 moon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
 sun:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
 user:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>',
 flame:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>',
 plus:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></svg>',
 sunrise:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v4M4.93 10.93l1.41 1.41M2 18h20M19.07 10.93l-1.41 1.41M16 18a4 4 0 0 0-8 0"/></svg>',
 utensils:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2M7 2v20M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"/></svg>',
 moonMeal:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
 coffee:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17 8h1a4 4 0 1 1 0 8h-1M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/></svg>',
 droplet:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>',
 home:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
 book:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>',
 dumbbell:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="m6.5 6.5 11 11M21 21l-1-1M3 3l1 1M18 22l4-4M2 6l4-4M3 10l7-7M14 21l7-7"/></svg>',
 shield:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
 eye:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
 spark:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>',
 download:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></svg>',
 printer:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect width="12" height="8" x="6" y="14"/></svg>'
};
const NAV_ICONS={hari:IC.home,menu:IC.book,olahraga:IC.dumbbell,sains:IC.shield};
const MEAL_ICONS=[IC.sunrise,IC.utensils,IC.moonMeal,IC.coffee];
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
 <div class="vf-bento-rows">
  <div class="vf-bento-r1">
   <section class="card"><div class="section-head"><h2>${tr("Catatan makan")}</h2><span class="badge num">${data.meals.length} ${tr("catatan")}</span></div>
   ${data.drafts.map((m,i)=>`<div class="draft rowline"><span>${tr("Draf foto")} · ${meals[m.meal_type]}</span><button class="link" data-draft="${i}">${tr("Periksa")}</button></div>`).join('')}
   ${Object.entries(meals).map(([k,label],i)=>{
    const list=entries(k);
    const slotKcal=list.reduce((s,m)=>s+Number(m.total_calories||0),0);
    const yest=(extra.yesterday_meals||curBundle?.yesterday_meals)?.[k];
    return `<div class="meal"><span class="tile tile-${i}" aria-hidden="true">${MEAL_ICONS[i]}</span><div class="meal-info" data-meal-open="${k}" role="button" tabindex="0"><strong>${label}${list.length?` <span class="meal-kcal num">${fmt(slotKcal)} ${tr("kkal")}</span>`:''}</strong><small>${list.length?esc(list.map(m=>m.items.map(x=>x.item_name).join(', ')).join(' · ')):(tr("Belum ada makanan"))}</small></div><div class="meal-slot-actions">${!list.length&&yest?`<button class="ghost copy-yest-btn" type="button" data-copy-yest="${k}" title="${esc((yest.preview||[]).join(', '))}">↺ ${words('Kemarin','Yesterday')}</button>`:''}${list.length?`<button class="ghost" type="button" data-meal="${k}">${tr("Lihat")}</button>`:''}<button class="icon meal-plus" type="button" data-meal-add="${k}" aria-label="${tr("Tambah")} ${esc(label)}" title="${tr("Tambah")} ${esc(label)}">${IC.plus}</button></div></div>`;
   }).join('')}</section>
   <div class="vf-bento-pair">
    ${insightsCardHtml(extra.insights||curBundle?.insights)}
    ${t?`<section class="card"><p class="eyebrow">${tr("Target harian")}</p><p class="metric">${fmt(goal)} <small>${tr("kkal")}</small></p><p class="fine">BMR ${fmt(t.energy.bmr_kcal)} · TDEE ${fmt(t.energy.tdee_kcal)} ${tr("kkal")}</p><div class="rowline"><a href="#olahraga">${words('Saran olahraga','Workouts')} ↗</a><a href="#sains">${tr("Dasar ilmiah")} ↗</a></div></section>`:''}
   </div>
  </div>
  <div class="vf-bento-r2">
   ${hydrationOpsiCHtml(day,water,lastWaterId,words,IC.plus)}
   ${journalActivitySummaryHtml(day,words)}
   <section class="card fasting-card" id="fasting-card"></section>
  </div>
  <div class="vf-bento-r3">
   <section class="card"><div class="rowline" style="margin-bottom:8px"><div><p class="eyebrow">${tr("Energi")} · ${tr("kkal")}</p><h2 style="margin:2px 0 0">${tr("Tujuh hari")}</h2></div><div class="export-row" style="margin:0"><button class="ghost" type="button" id="export-csv">${IC.download} CSV</button><button class="ghost" type="button" id="print-pdf">${IC.printer} PDF</button></div></div><div class="week">${weekChart(data.week)}</div><p class="fine" style="margin:6px 0 10px">${words("Ketuk salah satu batang hari untuk melihat rincian asupan.","Tap any day bar to view detailed intake.")}</p>
   ${weekly?`<div class="weekly-stats"><div><small>${words('Rata-rata kalori','Avg calories')}</small><strong>${fmt(weekly.averages.calories)} ${tr("kkal")}</strong></div><div><small>${words('Rata-rata protein','Avg protein')}</small><strong>${fmt(weekly.averages.protein_g,1)} g</strong></div><div><small>${words('Rata-rata serat','Avg fiber')}</small><strong>${fmt(weekly.averages.fiber_g,1)} g</strong></div><div><small>${words('Konsistensi','Streak')}</small><strong>${weekly.streak_days} ${words('hari','days')}</strong></div></div>`:''}</section>
   <section class="card"><div class="rowline"><div><p class="eyebrow">${words('Target & perkembangan berat badan','Weight target & progress')}</p><h2 style="margin-bottom:4px">${curW!=null?`${fmt(curW,1)} <small>kg</small>`:'—'}</h2></div><button class="ghost" type="button" id="update-weight">＋ ${words('Catat berat','Log weight')}</button></div>
   <p class="fine">${tgtW!=null?`${words('Target','Target')}: <strong>${fmt(tgtW,1)} kg</strong> · ${diffW===0?words('Target tercapai!','Goal reached!'):`${fmt(Math.abs(diffW),1)} kg ${diffW>0?words('lagi untuk turun','to lose'):words('lagi untuk naik','to gain')}`}`:words('Belum ada target berat badan. Klik Catat berat untuk mengatur target.','No target weight set yet. Click Log weight to set one.')}</p>
   ${weightChartSvg(weight)}</section>
  </div>
 </div>`;
 attachCalendar($('#pickday'),(tr("Tanggal jurnal")),day);
 bindMicroDisclosure(root,words);
 if($('#vf-include-burn'))$('#vf-include-burn').onchange=e=>{setIncludeBurn(e.target.checked);render()};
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
    window.ReactNativeWebView.postMessage(JSON.stringify({action:'share-file',filename:'vibefuel-laporan-7hari.csv',title:words('Laporan Gizi 7 Hari (CSV)','7-Day Nutrition Report (CSV)'),text}));
    notice(words('Membuka menu simpan/bagikan CSV…','Opening CSV share/save sheet…'));
    return;
   }
   const u=URL.createObjectURL(blob);const a=document.createElement('a');a.href=u;a.download='vibefuel-laporan-7hari.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1500);
   notice(words('File CSV berhasil diunduh.','CSV report downloaded.'));
  }catch(e){notice(e.message)}
 };
 if($('#print-pdf'))$('#print-pdf').onclick=()=>{
  const name=profile?.user?.display_name||profile?.user?.email||'VibeFuel';
  const avg=weekly?.averages||{calories:0,protein_g:0,carbs_g:0,fat_g:0,fiber_g:0};
  const rows=(weekly?.days||[]).map(r=>`${r.logged_date}: ${Math.round(r.calories)} kkal | P ${Number(r.protein_g).toFixed(1)}g | C ${Number(r.carbs_g).toFixed(1)}g | F ${Number(r.fat_g).toFixed(1)}g | Serat ${Number(r.fiber_g).toFixed(1)}g`);
  if(window.ReactNativeWebView){
   const reportText=[
    `VibeFuel — ${words('Laporan Gizi 7 Hari','7-Day Nutrition Report')}`,
    `${words('Pengguna','User')}: ${name}`,
    `${words('Periode','Period')}: ${weekly?.start_date||day} s.d. ${weekly?.end_date||day}`,
    `${words('Rata-rata Kalori','Avg Calories')}: ${fmt(avg.calories)} kkal`,
    `${words('Rata-rata Protein','Avg Protein')}: ${fmt(avg.protein_g,1)} g | ${words('Karbo','Carbs')}: ${fmt(avg.carbs_g,1)} g | ${words('Lemak','Fat')}: ${fmt(avg.fat_g,1)} g | ${words('Serat','Fiber')}: ${fmt(avg.fiber_g,1)} g`,
    `${words('Konsistensi','Streak')}: ${weekly?.streak_days||0} ${words('hari','days')}`,
    '',
    ...(rows.length?rows:[words('Belum ada catatan dalam 7 hari terakhir.','No confirmed meals in the last 7 days.')]),
   ].join('\n');
   window.ReactNativeWebView.postMessage(JSON.stringify({action:'share-file',title:words('Laporan Gizi 7 Hari MacroMate','VibeFuel 7-Day Nutrition Report'),text:reportText}));
   notice(words('Membuka menu simpan/bagikan laporan…','Opening report share/save sheet…'));
   return;
  }
  const win=window.open('','_blank','width=820,height=900');
  if(!win){window.print();return}
  win.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>VibeFuel — ${words('Laporan Gizi 7 Hari','7-Day Nutrition Report')}</title><style>body{font:14px/1.5 Arial,sans-serif;color:#1a2e23;padding:28px}h1{font-family:Georgia,serif;margin:0 0 6px}table{width:100%;border-collapse:collapse;margin-top:16px}th,td{border:1px solid #cdd6cc;padding:8px;text-align:left}th{background:#edf3e8}</style></head><body><h1>VibeFuel — ${words('Laporan Gizi 7 Hari','7-Day Nutrition Report')}</h1><p><strong>${esc(name)}</strong> · ${esc(weekly?.start_date||day)} – ${esc(weekly?.end_date||day)} · ${words('Konsistensi','Streak')}: ${weekly?.streak_days||0} ${words('hari','days')}</p><p>${words('Rata-rata','Averages')}: <strong>${fmt(avg.calories)} kkal</strong> · Protein ${fmt(avg.protein_g,1)} g · ${words('Karbo','Carbs')}: ${fmt(avg.carbs_g,1)} g · ${words('Lemak','Fat')}: ${fmt(avg.fat_g,1)} g · ${words('Serat','Fiber')}: ${fmt(avg.fiber_g,1)} g</p><table><thead><tr><th>${words('Tanggal','Date')}</th><th>${words('Kalori','Calories')}</th><th>Protein</th><th>${words('Karbo','Carbs')}</th><th>${words('Lemak','Fat')}</th><th>${words('Serat','Fiber')}</th></tr></thead><tbody>${(weekly?.days||[]).map(r=>`<tr><td>${esc(r.logged_date)}</td><td>${fmt(r.calories)}</td><td>${fmt(r.protein_g,1)} g</td><td>${fmt(r.carbs_g,1)} g</td><td>${fmt(r.fat_g,1)} g</td><td>${fmt(r.fiber_g,1)} g</td></tr>`).join('')||`<tr><td colspan="6">${words('Belum ada data 7 hari terakhir.','No data in last 7 days.')}</td></tr>`}</tbody></table></body></html>`);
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
 root.innerHTML=`<article class="box"><p class="eyebrow">${tr("Transparansi")}</p><h1>${tr("Dasar ilmiah")}</h1><section class="card"><span class="badge">${tr("Berbasis Jurnal Ilmiah")}</span><h2 style="margin-top:14px">${tr("Bagaimana target dihitung?")}</h2><p>${tr("Energi istirahat memakai Mifflin–St Jeor. Estimasi kebutuhan harian memakai pengali aktivitas sesuai profil. Target kemudian menyesuaikan tujuanmu.")}</p>${meta?`<div class="pair"><div><small>BMR</small><p class="metric">${fmt(target.energy.bmr_kcal)}</p></div><div><small>TDEE (${tr("kkal")}/hari)</small><p class="metric">${fmt(target.energy.tdee_kcal)}</p></div></div><p>${esc(tr(meta.macro_standard))}</p>`:''}<p class="fine">${tr("Pengali aktivitas dan penyesuaian tujuan mengikuti aturan produk. Perhitungan ini berupa estimasi untuk dewasa sehat. Gram dari foto perlu diperiksa sebelum disimpan.")}</p></section><h2 style="margin-top:24px">${tr("Kandungan gizi makanan")}</h2><section class="card"><p>${tr("Katalog memakai nilai per 100 g bagian yang dapat dimakan. Nilai tiap porsi dihitung dari beratnya. Cocokkan cara pengolahan dan timbang bagian yang dimakan.")}</p><p><a href="https://repository.kemkes.go.id/book/777" target="_blank" rel="noopener">Tabel Komposisi Pangan Indonesia (2017)</a> ${tr("dan")} <a href="https://fdc.nal.usda.gov/download-datasets/" target="_blank" rel="noopener">USDA FoodData Central, SR Legacy</a> ${tr("menjadi sumber katalog. Jika sumber tidak mencantumkan serat, aplikasi menampilkan “Serat belum tersedia”.")}</p><p>${tr("Analisis 95 kultivar oat menunjukkan perbedaan komposisi antarvarietas. Untuk oat kemasan, kamu juga bisa mencatat nilai pada label melalui Makanan pribadi.")} <a href="https://doi.org/10.1038/s41538-026-00800-z" target="_blank" rel="noopener">${tr("Baca penelitian oat di npj Science of Food")} ↗</a></p></section><p class="fine">${tr("Foto membantu mengenali bahan dan memperkirakan porsi. Timbangan dan label produk dapat membantu mengoreksi hasil, terutama untuk bahan tersembunyi seperti minyak.")} <a href="https://doi.org/10.1017/S0029665116002913" target="_blank" rel="noopener noreferrer">Boushey et al. (2017) ↗</a></p><h2 style="margin-top:24px">${tr("Rekomendasi menu")}</h2><section class="card"><p>${tr("Menu menggunakan target energi profil dan kandungan tiap bahan dari katalog. Pembagian energi per waktu makan adalah asumsi perencanaan VibeFuel. Hall dkk. menjelaskan bagaimana keseimbangan energi berkaitan dengan perubahan berat badan seiring waktu.")}</p><a href="https://doi.org/10.1016/S0140-6736(11)60812-X" target="_blank" rel="noopener noreferrer">Hall et al. (2011) · The Lancet ↗</a></section><h2 style="margin-top:24px">${tr("Referensi")}</h2><section class="card dois">${refs.map(r=>`<div class="refrow"><strong>${esc(r.author)}</strong><p class="sub">${esc(tr(r.topic))} · <a href="${esc(r.url)}" target="_blank" rel="noopener">${tr("Buka DOI")} ↗</a></p></div>`).join('')}</section></article>`;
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
