import {confirmAction} from './confirm-actions.js';
import {lang,tr} from './language.js?v=menu-2';
import {api,esc,fmt,session} from './core.js?v=menu-2';
import {words} from './voice.js?v=menu-2';

let generation=0;
const prefKey=id=>'macromate-device-reminder-'+id;
function syncNative(at){
 window.ReactNativeWebView?.postMessage(JSON.stringify({action:'sync-reminder',at,language:lang}));
}
export function askDevice(){
 return new Promise(resolve=>{
  const request=Array.from(crypto.getRandomValues(new Uint32Array(2))).join('-');
  const finish=granted=>{clearTimeout(timer);window.removeEventListener('macromate-reminder-permission',reply);resolve(granted)};
  const reply=({detail})=>{if(detail?.request===request)finish(Boolean(detail.granted))};
  const timer=setTimeout(()=>finish(false),30000);
  window.addEventListener('macromate-reminder-permission',reply);
  window.ReactNativeWebView.postMessage(JSON.stringify({action:'reminder-permission',request,language:lang}));
 });
}
const banner=()=>document.getElementById('intake-reminder');
function clear(){banner().hidden=true;banner().replaceChildren();delete banner().dataset.content}
export async function refreshReminder(){
 const run=++generation,token=session(),el=banner();
 if(!token){clear();syncNative(null);return}
 try{
  const settings=await api('/reminders');
  if(run!==generation||!session())return;
  if(window.ReactNativeWebView)syncNative(localStorage.getItem(prefKey(settings.owner))==='yes'?settings.schedule_at:null);
  const labels={calories:tr('Energi'),protein_g:'Protein',carbs_g:tr('Karbohidrat'),fat_g:tr('Lemak')};
  const entries=Object.entries(settings.gaps);
  if(!entries.length){clear();return}
  const gaps=entries.map(([key,n])=>labels[key]+' '+fmt(n,1)+' '+(key==='calories'?tr('kkal'):'g')).join(' · ');
  const html=`<div><strong>${words('Pengingat jurnal hari ini','Today’s journal reminder')}</strong><p>${words('Selisih antara target dan asupan yang tercatat hari ini','Gap between today’s target and logged intake')} · ${esc(gaps)}.</p><a href="#menu">${words('Lihat ide menu','See meal ideas')}</a></div><button class="link" type="button">${words('Tutup hari ini','Dismiss for today')}</button>`;
  if(el.dataset.content===html)return;
  el.dataset.content=html;el.innerHTML=html;el.hidden=false;
  el.querySelector('button').onclick=async ev=>{
   ev.target.disabled=true;
   try{if(!await confirmAction('Tutup pengingat untuk hari ini?','Dismiss the reminder for today?','Tutup','Dismiss')){ev.target.disabled=false;return}await api('/reminders/dismiss','POST');await refreshReminder()}catch(err){ev.target.disabled=false;el.querySelector('p').textContent=err.message}
  };
 }catch{if(run===generation)clear()}
}
export async function reminderSettings(container){
 const {enabled,at_time,owner}=await api('/reminders');
 if(!container.isConnected)return;
 container.innerHTML=`<form class="card reminder-form"><h2>${words('Pengingat asupan','Intake reminder')}</h2>
 <label class="check"><input type="checkbox" name="enabled" ${enabled?'checked':''}>${words('Tampilkan pengingat di aplikasi','Show an in-app reminder')}</label>
 <label class="field">${words('Mulai pukul (WIB)','Starting time (Jakarta)')}<input type="time" name="at_time" required value="${esc(at_time)}"></label>
 ${window.ReactNativeWebView?`<label class="check"><input type="checkbox" name="device" ${localStorage.getItem(prefKey(owner))==='yes'?'checked':''}>${words('Jadwalkan juga notifikasi di ponsel ini','Also schedule a notification on this phone')}</label><p class="fine">${words('Buka aplikasi sebelum jam pengingat setiap hari. Ponsel menggunakan catatan terakhir yang disinkronkan saat menentukan jadwal hari itu.','Open the app before the reminder time each day. The phone uses the last synced log to schedule that day’s reminder.')}</p>`:''}
 <p class="fine">${words('Pengingat muncul saat VibeFuel terbuka dan asupan yang tercatat masih di bawah target.','Reminders appear while VibeFuel is open if logged intake is below target.')}</p><button class="ghost" type="submit">${words('Simpan pengingat','Save reminder')}</button><p role="status"></p></form>`;
 const form=container.querySelector('form');
 form.onsubmit=async e=>{
  e.preventDefault();const b=form.querySelector('button');b.disabled=true;
  const wanted=Boolean(form.enabled.checked&&form.elements.namedItem('device')?.checked);
  try{
   if(!await confirmAction('Simpan pengaturan pengingat ini?','Save these reminder settings?','Simpan','Save'))return;
   const device=form.elements.namedItem('device');
   let granted=device?.checked;
   if(granted&&form.enabled.checked&&localStorage.getItem(prefKey(owner))!=='yes')granted=await askDevice();
   if(!form.isConnected)return;
   await api('/reminders','PUT',{enabled:form.enabled.checked,at_time:form.at_time.value});
   if(device){
    localStorage.setItem(prefKey(owner),granted&&form.enabled.checked?'yes':'no');
    device.checked=granted&&form.enabled.checked;
   }
   await refreshReminder();
   form.querySelector('[role=status]').textContent=granted===false&&wanted?
    words('Pengingat aplikasi tersimpan. Periksa izin notifikasi di pengaturan ponsel.','In-app reminder saved. Check notification permission in your phone settings.'):
    words('Pengingat tersimpan.','Reminder saved.');
  }
  catch(err){form.querySelector('[role=status]').textContent=err.message}finally{b.disabled=false}
 };
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshReminder()});
setInterval(()=>{if(!document.hidden&&session())refreshReminder()},60000);
