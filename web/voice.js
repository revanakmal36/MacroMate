import {lang,locale} from './language.js?v=menu-2';
export const words=(id,en)=>lang==='en'?en:id;
const numberWords=['satu|one|first|pertama','dua|two|second|kedua','tiga|three|third|ketiga','empat|four|fourth|keempat','lima|five|fifth|kelima','enam|six|sixth|keenam','tujuh|seven|seventh|ketujuh','delapan|eight|eighth|kedelapan'];
export function choiceNumber(value){
 const text=value.toLowerCase().trim().replace(/[.!?]+$/,'');
 const match=text.match(/^(?:(?:pilih|choose|select|pick)\s+)?(?:(?:menu|resep|recipe|bahan|ingredient|opsi|option)\s+)?(?:(?:nomor|number|ke)\s*[- ]?)?(\w+)$/);
 if(!match)return null;
 if(/^\d{1,2}$/.test(match[1]))return Number(match[1])-1;
 const index=numberWords.findIndex(entry=>entry.split('|').includes(match[1]));
 return index<0?null:index;
}
let cancelActive;
function failure(code){
 if(['not-allowed','service-not-allowed','permission-denied'].includes(code))
  return words('Akses mikrofon ditolak. Izinkan mikrofon atau ketik pilihanmu.','Microphone access was denied. Allow the microphone or type your choice.');
 if(['no-speech','no-match','timeout','aborted'].includes(code))
  return words('Suara belum tertangkap. Coba lagi atau ketik pilihanmu.','No speech was captured. Try again or type your choice.');
 return words('Pengenalan suara belum tersedia. Ketik pilihan atau gunakan dikte pada keyboard.','Speech recognition is unavailable. Type your choice or use keyboard dictation.');
}
export function bindVoice(button,status,accept){
 button.onclick=()=>{
  if(button.getAttribute('aria-pressed')==='true'){cancelActive?.();return}
  cancelActive?.();
  const native=window.ReactNativeWebView;
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!native&&(!Recognition||!window.isSecureContext)){status.textContent=failure('unavailable');return}
  const dialog=button.closest('dialog');
  let rec,timer,cleanupObserver,ended=false;
  const request=Array.from(crypto.getRandomValues(new Uint32Array(2))).join('-');
  const done=(value,error)=>{
   if(ended)return;
   ended=true;clearTimeout(timer);cleanupObserver?.disconnect();
   window.removeEventListener('macromate-voice',received);window.removeEventListener('hashchange',stop);
   dialog?.removeEventListener('close',stop);
   if(cancelActive===stop)cancelActive=null;
   button.setAttribute('aria-pressed','false');
   if(!button.isConnected||(dialog&&!dialog.open))return;
   status.textContent=error?failure(error):value||'';
   if(value)Promise.resolve(accept(value)).catch(e=>{status.textContent=e.message});
  };
  const stop=()=>{
   if(rec){try{rec.abort()}catch{}}
   if(native)native.postMessage(JSON.stringify({action:'cancel-voice',request}));
   done('','');
  };
  function received({detail}){
   if(detail?.request===request)done(detail.text?.trim(),detail.error);
  }
  cancelActive=stop;
  status.textContent=words('Sedang mendengarkan…','Listening…');
  button.setAttribute('aria-pressed','true');
  cleanupObserver=new MutationObserver(()=>{if(!button.isConnected)stop()});
  cleanupObserver.observe(document.body,{subtree:true,childList:true});
  window.addEventListener('hashchange',stop);dialog?.addEventListener('close',stop);
  timer=setTimeout(()=>{done('','timeout');if(rec)rec.abort();if(native)native.postMessage(JSON.stringify({action:'cancel-voice',request}))},25000);
  try{
   if(native){
    window.addEventListener('macromate-voice',received);
    native.postMessage(JSON.stringify({action:'voice',request,language:locale}));
   }else{
    rec=new Recognition();rec.lang=locale;rec.continuous=false;rec.interimResults=false;
    rec.onresult=e=>done(e.results[e.resultIndex][0].transcript.trim(),'');
    rec.onerror=e=>done('',e.error);rec.onend=()=>done('','no-speech');rec.start();
   }
  }catch{done('','unavailable')}
 };
}
