import {lang} from './language.js?v=menu-2';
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
 if(['not-allowed','service-not-allowed','permission-denied','audio-capture'].includes(code))
  return words('Akses mikrofon ditolak atau mikrofon tidak ditemukan. Izinkan mikrofon lalu coba lagi.','Microphone access was denied or unavailable. Allow microphone permission and try again.');
 if(['no-speech','no-match','timeout','aborted'].includes(code))
  return words('Suara belum tertangkap. Dekatkan ke mikrofon dan coba lagi.','No speech was captured. Speak closer to the microphone and try again.');
 return words('Pengenalan suara belum didukung di browser/perangkat ini. Ketik pilihan atau gunakan dikte keyboard.','Speech recognition is unavailable here. Type your choice or use keyboard dictation.');
}
export function bindVoice(button,status,accept){
 button.onclick=()=>{
  if(button.getAttribute('aria-pressed')==='true'){cancelActive?.();return}
  cancelActive?.();
  const native=window.ReactNativeWebView;
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  const speechLang=lang==='en'?'en-US':'id-ID';
  if(!native&&(!Recognition||!window.isSecureContext)){status.textContent=failure('unavailable');return}
  const dialog=button.closest('dialog');
  let rec,timer,cleanupObserver,ended=false,captured='';
  const request=Array.from(crypto.getRandomValues(new Uint32Array(2))).join('-');
  const done=(value,error)=>{
   if(ended)return;
   ended=true;clearTimeout(timer);cleanupObserver?.disconnect();
   window.removeEventListener('macromate-voice',received);window.removeEventListener('hashchange',stop);
   dialog?.removeEventListener('close',stop);
   if(cancelActive===stop)cancelActive=null;
   button.setAttribute('aria-pressed','false');
   if(!button.isConnected||(dialog&&!dialog.open))return;
   const finalVal=(value||captured||'').trim();
   status.textContent=finalVal?finalVal:(error?failure(error):'');
   if(finalVal)Promise.resolve(accept(finalVal)).catch(e=>{status.textContent=e.message});
  };
  const startWebSpeech=()=>{
   if(!Recognition||!window.isSecureContext){done('','unavailable');return}
   try{
    rec=new Recognition();
    rec.lang=speechLang;rec.continuous=false;rec.interimResults=true;rec.maxAlternatives=1;
    rec.onresult=e=>{
     let transcript='';
     for(let i=e.resultIndex;i<e.results.length;i++){
      transcript+=e.results[i][0].transcript;
     }
     captured=transcript.trim();
     if(captured&&status.isConnected)status.textContent=captured;
     if(e.results[e.results.length-1]?.isFinal&&captured)done(captured,'');
    };
    rec.onerror=e=>{if(captured)done(captured,'');else done('',e.error)};
    rec.onend=()=>{if(captured)done(captured,'');else done('','no-speech')};
    rec.start();
   }catch{done('','unavailable')}
  };
  const stop=()=>{
   if(rec){try{rec.abort()}catch{}}
   if(native)native.postMessage(JSON.stringify({action:'cancel-voice',request}));
   done('','');
  };
  function received({detail}){
   if(detail?.request!==request)return;
   // If native speech module isn't compiled into the APK yet, automatically fall back to WebView Speech API!
   if(detail.error==='unavailable'&&Recognition&&window.isSecureContext){
    window.removeEventListener('macromate-voice',received);
    startWebSpeech();
    return;
   }
   done(detail.text?.trim(),detail.error);
  }
  cancelActive=stop;
  status.textContent=words('Sedang mendengarkan… ucapkan sekarang','Listening… speak now');
  button.setAttribute('aria-pressed','true');
  cleanupObserver=new MutationObserver(()=>{if(!button.isConnected)stop()});
  cleanupObserver.observe(document.body,{subtree:true,childList:true});
  window.addEventListener('hashchange',stop);dialog?.addEventListener('close',stop);
  timer=setTimeout(()=>{done(captured,'timeout');if(rec)rec.abort();if(native)native.postMessage(JSON.stringify({action:'cancel-voice',request}))},20000);
  try{
   if(native){
    window.addEventListener('macromate-voice',received);
    native.postMessage(JSON.stringify({action:'voice',request,language:speechLang}));
   }else{
    startWebSpeech();
   }
  }catch{done('','unavailable')}
 };
}
