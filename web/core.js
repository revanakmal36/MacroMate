import {tr,lang,locale} from './language.js?v=v3-3';
export const $=s=>document.querySelector(s);
export const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const fmt=(v,n=0)=>Number(v??0).toLocaleString(locale,{maximumFractionDigits:n});
export function nutrientText(food, grams=100) {
 const labels={carbs_g:(tr("Karbohidrat")),protein_g:'Protein',fat_g:(tr("Lemak")),fiber_g:(tr("Serat"))};
 return Object.entries(labels).map(([key,label])=>{
   const value=food[key];
   if(value==null)return label+(" "+tr("belum tersedia"));
   const amount=value*grams/100;
   return label+' '+(amount>0&&amount<0.05?(lang==='en'?'<0.1':'<0,1'):fmt(amount,1))+' g';
 }).join(' · ');
}
export const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Jakarta',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
export const meals={get breakfast(){return tr("Sarapan")},get lunch(){return tr("Makan siang")},get dinner(){return tr("Makan malam")},get snack(){return tr("Camilan")}};
export const sources={myfcd:'MyFCD Malaysia',get tkpi_estimate(){return tr("Perkiraan · pembanding TKPI BP044")},usda:'USDA',tkpi_kemenkes:'TKPI Kemenkes',openfoodfacts:'Open Food Facts',get community_catalog(){return tr('Katalog bersama')},get user_custom(){return tr("Makanan pribadi")},get ai_estimate(){return tr("Estimasi AI")}};
export const options=(map,value)=>Object.entries(map).map(([k,v])=>`<option value="${esc(k)}" ${value===k?'selected':''}>${esc(v)}</option>`).join('');
export const field=(label,name,type='text',extra='')=>`<label class="field">${label}<input name="${name}" type="${type}" ${extra} required></label>`;
export const select=(label,name,map,current)=>`<label class="field">${label}<select name="${name}">${options(map,current)}</select></label>`;
export const formData=form=>Object.fromEntries(new FormData(form));
export const session=()=>{
 try{
  const raw=localStorage.getItem('macromate-session')||sessionStorage.getItem('rasa-session');
  if(!raw)return null;
  if(!localStorage.getItem('macromate-session'))localStorage.setItem('macromate-session',raw);
  return JSON.parse(raw);
 }catch{return null}
};
export function setSession(v){
 try{
  if(v){localStorage.setItem('macromate-session',JSON.stringify(v));sessionStorage.removeItem('rasa-session');}
  else{localStorage.removeItem('macromate-session');sessionStorage.removeItem('rasa-session');}
 }catch{}
}
let renewing;
export async function api(path,method='GET',body,second=false,asBlob=false){
 const token=session();const headers={'X-MacroMate-Lang':lang};
 if(token)headers.Authorization='Bearer '+token.access_token;
 if(body && !(body instanceof FormData))headers['Content-Type']='application/json';
 let r;
 try{r=await fetch('/api/v1'+path,{method,headers,body:body instanceof FormData?body:body?JSON.stringify(body):undefined})}
 catch{throw Error((tr("Server tidak terjangkau. Periksa koneksi lalu coba lagi.")))}
 if(r.status===401 && token && !second && !path.startsWith('/auth/')){
   if(!renewing)renewing=api('/auth/refresh','POST',{refresh_token:token.refresh_token},true).then(setSession).catch(e=>{setSession(null);location.reload();throw e}).finally(()=>{renewing=null});
   await renewing;return api(path,method,body,true,asBlob);
 }
 if(asBlob&&r.ok)return r.blob();
 let data;try{data=await r.json()}catch{throw Error((tr("Respons server gagal dibaca (HTTP")+" ")+r.status+("). "+tr("Coba kembali.")))}
 if(!r.ok){const d=data.detail;throw Error(Array.isArray(d)?d.map(e=>e.loc.slice(1).join('.')+' · '+e.msg).join(', '):tr(d)||(tr("Permintaan gagal.")))}
 return data;
}
export function modal(title,html){$('#modal-title').textContent=title;$('#modal-body').innerHTML=html;if(!$('#modal').open)$('#modal').showModal()}
export function close(){ $('#modal').close() }
export function notice(msg){const el=$('#notice');el.textContent=msg;el.hidden=false;clearTimeout(notice.timer);notice.timer=setTimeout(()=>el.hidden=true,4100)}
export function submit(form,handler){
 form.onsubmit=async e=>{e.preventDefault();const b=form.querySelector('[type=submit]');if(b.disabled)return;b.disabled=true;
 const err=form.querySelector('.error');if(err)err.textContent='';
 try{await handler(formData(form))}catch(ex){if(err)err.textContent=ex.message;else notice(ex.message)}finally{b.disabled=false}};
}
export function dateText(day){return new Date(day+'T12:00:00+07:00').toLocaleDateString(locale,{weekday:'long',day:'numeric',month:'long',year:'numeric',timeZone:'Asia/Jakarta'})}
