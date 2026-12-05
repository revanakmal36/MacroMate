import {confirmAction} from './confirm-actions.js';
import {today} from './core.js?v=menu-2';
import {words} from './voice.js?v=menu-2';
import {askDevice} from './reminder.js?v=menu-2';

export function showProgress(box,data,account){
 const {hit,streak,hits}=data.progress;
 const marks=[3,7,14,30];
 const next=marks.find(n=>n>streak);
 const title=hit ? (marks.includes(streak)
  ? words('Hebat, '+streak+' hari berturut-turut!',streak+' days in a row. Well done!')
  : words('Target kalori hari ini tercapai!','Daily calorie target reached!'))
  : words('Progres jurnal kalori','Calorie journal progress');
 const days=words(hits+' dari 30 hari dalam rentang target.',hits+' of the last 30 days in range.');
 const detail=next?words(streak+' hari beruntun · Milestone berikutnya '+next+' hari.',streak+' consecutive days · Next milestone at '+next+' days.')
  : words('Milestone 30 hari tercapai.','30-day milestone reached.');
 box.innerHTML='<section class="card"><strong></strong><p></p><small></small><div><button type="button" class="link"></button><span role="status"></span></div></section>';
 box.querySelector('strong').textContent=title;
 box.querySelector('p').textContent=days+' '+detail;
 box.querySelector('small').textContent=words('Dihitung dari catatan makan pada 95–105% target harian.','Based on meals logged within 95–105% of the daily target.');
 const button=box.querySelector('button'),status=box.querySelector('[role=status]');
 const native=window.ReactNativeWebView;
 if(!native && !('Notification' in window)){button.hidden=true;return}
 const key='macromate-achievements:'+account;
 try{
  function enabled(){return localStorage.getItem(key)==='yes'}
  function label(){button.textContent=enabled()?words('Matikan notifikasi pencapaian','Turn off achievement notifications'):words('Aktifkan notifikasi pencapaian','Enable achievement notifications')}
  function notify(){
   if(!enabled()||!hit||data.date!==today()||document.hidden||localStorage.getItem(key+':last')===data.date)return;
   if(native)native.postMessage(JSON.stringify({action:'calorie-milestone',text:title}));
   else if(Notification.permission==='granted')new Notification('VibeFuel',{body:title,tag:'calorie-'+data.date});
   else return;
   localStorage.setItem(key+':last',data.date);
  }
  label();
  button.onclick=async()=>{
   button.disabled=true;
   try{
    if(enabled()){if(!await confirmAction('Matikan notifikasi pencapaian?','Turn off achievement notifications?','Matikan','Turn off'))return;localStorage.removeItem(key);}
    else if(native?await askDevice():await Notification.requestPermission()==='granted')localStorage.setItem(key,'yes');
    else status.textContent=words('Izin notifikasi belum diberikan.','Notification permission was not granted.');
    label();notify();
   }catch{status.textContent=words('Notifikasi perangkat belum tersedia.','Device notifications are unavailable.')}
   finally{button.disabled=false}
  };
  notify();
 }catch{/* The in-app card remains available when device storage or alerts are blocked. */}
}
