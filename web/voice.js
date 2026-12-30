import {lang,words} from './language.js?v=v5-4-0';
import {api} from './core.js?v=v5-4-0';
export {words};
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
  const canRecord=Boolean(navigator.mediaDevices?.getUserMedia&&typeof window.MediaRecorder==='function');
  const speechLang=({id:'id-ID',en:'en-US',zh:'zh-CN',es:'es-ES',fr:'fr-FR',ar:'ar-SA',ja:'ja-JP',ko:'ko-KR'})[lang]||'id-ID';
  if(!native&&!Recognition&&!canRecord){status.textContent=failure('unavailable');return}
  const dialog=button.closest('dialog');
  let rec,mediaRec,mediaStream,recChunks=[],timer,cleanupObserver,ended=false,captured='',recordingMode=false;
  const request=Array.from(crypto.getRandomValues(new Uint32Array(2))).join('-');
  const stopTracks=()=>{if(mediaStream){mediaStream.getTracks().forEach(t=>t.stop());mediaStream=null}};
  const done=(value,error)=>{
   if(ended)return;
   ended=true;clearTimeout(timer);cleanupObserver?.disconnect();stopTracks();
   window.removeEventListener('macromate-voice',received);window.removeEventListener('hashchange',stop);
   dialog?.removeEventListener('close',stop);
   if(cancelActive===stop)cancelActive=null;
   button.setAttribute('aria-pressed','false');
   if(!button.isConnected||(dialog&&!dialog.open))return;
   const finalVal=(value||captured||'').trim();
   status.textContent=finalVal?finalVal:(error?failure(error):'');
   if(finalVal)Promise.resolve(accept(finalVal)).catch(e=>{status.textContent=e.message});
  };
  const startAudioUpload=async()=>{
   if(!canRecord){done('','unavailable');return}
   recordingMode=true;
   try{
    mediaStream=await navigator.mediaDevices.getUserMedia({audio:true});
    const mime=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg'].find(m=>MediaRecorder.isTypeSupported?.(m))||'';
    mediaRec=mime?new MediaRecorder(mediaStream,{mimeType:mime}):new MediaRecorder(mediaStream);
    recChunks=[];
    mediaRec.ondataavailable=e=>{if(e.data&&e.data.size>0)recChunks.push(e.data)};
    mediaRec.onstop=async()=>{
     stopTracks();
     if(ended||!recChunks.length){done('','no-speech');return}
     if(status.isConnected)status.textContent=words('Memproses suara…','Transcribing voice…');
     try{
      const mimeType=mediaRec.mimeType||'audio/webm';
      const ext=mimeType.includes('mp4')?'mp4':(mimeType.includes('ogg')?'ogg':'webm');
      const blob=new Blob(recChunks,{type:mimeType});
      const form=new FormData();
      form.set('file',blob,'voice.'+ext);
      form.set('language',['id','en','zh','es','fr','ar','ja','ko'].includes(lang)?lang:'id');
      const res=await api('/voice/transcribe','POST',form);
      done(res?.text?.trim()||'','no-speech');
     }catch(err){
      if(status.isConnected&&err?.message){status.textContent=err.message;ended=true;button.setAttribute('aria-pressed','false');return;}
      done('','no-speech');
     }
    };
    mediaRec.start(250);
    if(status.isConnected)status.textContent=words('Merekam suara… ucapkan bahan lalu ketuk tombol lagi (maks 6 dtk)','Recording… speak ingredient then tap button again (max 6s)');
    clearTimeout(timer);
    timer=setTimeout(()=>{if(mediaRec&&mediaRec.state==='recording')mediaRec.stop()},6000);
   }catch(err){
    stopTracks();
    const code=err?.name==='NotAllowedError'?'not-allowed':'unavailable';
    done('',code);
   }
  };
  const startWebSpeech=()=>{
   if(!Recognition||!window.isSecureContext){startAudioUpload();return}
   try{
    rec=new Recognition();
    rec.lang=speechLang;rec.continuous=false;rec.interimResults=true;rec.maxAlternatives=1;
    rec.onresult=e=>{
     let transcript='';
     for(let i=e.resultIndex;i<e.results.length;i++)transcript+=e.results[i][0].transcript;
     captured=transcript.trim();
     if(captured&&status.isConnected)status.textContent=captured;
     if(e.results[e.results.length-1]?.isFinal&&captured)done(captured,'');
    };
    rec.onerror=e=>{
     if(captured){done(captured,'');return}
     if(['service-not-allowed','network','language-not-supported'].includes(e.error)&&canRecord){startAudioUpload();return}
     done('',e.error);
    };
    rec.onend=()=>{if(captured)done(captured,'');else if(!recordingMode)done('','no-speech')};
    rec.start();
   }catch{startAudioUpload()}
  };
  const stop=()=>{
   if(recordingMode&&mediaRec&&mediaRec.state==='recording'){mediaRec.stop();return}
   if(rec){try{rec.abort()}catch{}}
   if(native)native.postMessage(JSON.stringify({action:'cancel-voice',request}));
   done('','');
  };
  function received({detail}){
   if(detail?.request!==request)return;
   // Native Android granted RECORD_AUDIO permission; if native speech module isn't bundled, use MediaRecorder + Gemini audio transcription!
   if(detail.error==='unavailable'){
    window.removeEventListener('macromate-voice',received);
    if(Recognition&&!native)startWebSpeech();
    else startAudioUpload();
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
  }catch{startAudioUpload()}
 };
}
