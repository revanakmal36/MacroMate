import {tr} from './language.js?v=v4-1';
import {api,esc,fmt} from './core.js?v=v4-1';
import {words} from './voice.js?v=v4-1';

export function photoPanel(){
 return `<section class="scan-card calai-card" aria-label="${words('Pratinjau gizi foto','Photo nutrition preview')}">
  <div class="scan-frame calai-hero-photo" hidden>
   <img class="scan-image" alt="${words('Foto makanan yang dipindai','Scanned meal photo')}">
   <div class="calai-pins" id="scan-pins"></div>
   <span class="calai-pill calai-pill-verified">✓ ${words('Terverifikasi Database Gizi','Verified Nutrition DB')}</span>
   <span class="calai-pill calai-pill-kcal" id="scan-kcal-pill">— ${tr('kkal')}</span>
  </div>
  <div class="scan-panel calai-body">
   <div class="calai-head">
    <div>
     <p class="eyebrow">${words('Hasil pindai makanan','Scanned meal breakdown')}</p>
     <p class="scan-name" id="scan-names"></p>
    </div>
    <div class="calai-weight-box">
     <label class="calai-weight-label" for="scan-weight">${words('Total (g)','Total (g)')}</label>
     <input id="scan-weight" inputmode="decimal" type="number" min="0.01" step="any">
    </div>
   </div>
   <dl id="scan-facts" class="scan-facts calai-macros"></dl>
   <p id="scan-coverage" class="fine"></p>
   <small class="calai-hint">${words('Ketuk pin pada foto untuk menyorot bahan, atau ubah berat total untuk menyesuaikan semua bahan.','Tap any pin on the photo to highlight an ingredient, or edit total weight to scale all items.')}</small>
  </div>
 </section>`;
}
function asDataURL(blob){
 return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(blob)});
}
export async function loadSnapshot(editor,section){
 if(!editor.image&&!editor.draft.has_photo)return;
 try{
  editor.photoData??=(editor.image?Promise.resolve(editor.image):api('/meals/'+editor.draft.id+'/photo','GET',null,false,true)).then(asDataURL);
  const url=await editor.photoData;
  if(!section.isConnected)return;
  section.querySelector('img').src=url;section.querySelector('.scan-frame').hidden=false;
 }catch{editor.photoData=null}
}
export function summary(rows){
 const chosen=rows.filter(r=>r.checked&&r.grams>0);
 const known=chosen.filter(r=>r.food_id&&r.per_100g?.calories!=null);
 const keys=['calories','carbs_g','protein_g','fat_g','fiber_g'];
 const totals=Object.fromEntries(keys.map(k=>[k,known.length&&known.every(r=>r.per_100g[k]!=null)?known.reduce((sum,r)=>sum+r.per_100g[k]*r.grams/100,0):null]));
 return {chosen,known,totals,grams:chosen.reduce((sum,r)=>sum+r.grams,0)};
}
function renderPins(editor){
 const box=document.querySelector('#scan-pins');
 if(!box)return;
 const fallbacks=[[30,38],[68,42],[48,66],[26,64],[72,66],[50,32]];
 const active=editor.rows.map((r,idx)=>({r,idx})).filter(({r})=>r.checked&&r.grams>0).slice(0,8);
 box.innerHTML=active.map(({r,idx},k)=>{
  const fb=fallbacks[k%fallbacks.length];
  const x=Math.max(14,Math.min(86,Number.isFinite(Number(r.x))?Number(r.x):fb[0]));
  const y=Math.max(20,Math.min(84,Number.isFinite(Number(r.y))?Number(r.y):fb[1]));
  const kcal=r.per_100g?.calories!=null?Math.round(r.per_100g.calories*r.grams/100):null;
  const align=x>64?'pin-left':x<34?'pin-right':'';
  return `<button type="button" class="calai-pin ${align}" data-pin-row="${idx}" style="left:${x}%;top:${y}%" title="${esc(r.item_name)}"><span class="calai-pin-dot"></span><span class="calai-pin-tag"><b>${esc(r.item_name)}</b>${kcal!=null?` <small>${fmt(kcal)} ${tr('kkal')}</small>`:''}</span></button>`;
 }).join('');
 box.querySelectorAll('[data-pin-row]').forEach(btn=>btn.onclick=()=>{
  const rowEl=document.querySelector(`[data-basket-row="${btn.dataset.pinRow}"]`);
  if(!rowEl)return;
  rowEl.scrollIntoView({behavior:'smooth',block:'center'});
  rowEl.classList.remove('pin-flash');
  void rowEl.offsetWidth;
  rowEl.classList.add('pin-flash');
 });
}
export function updateSummary(editor){
 const facts=document.querySelector('#scan-facts');
 if(!facts)return;
 const {chosen,known,totals,grams}=summary(editor.rows);
 document.querySelector('#scan-names').textContent=chosen.map(r=>r.item_name).join(' · ')||words('Belum ada bahan terpilih','No ingredients selected');
 const pill=document.querySelector('#scan-kcal-pill');
 if(pill)pill.textContent=(totals.calories==null?'—':fmt(totals.calories,0))+' '+tr('kkal');
 renderPins(editor);
 const partial=known.length>0&&known.length<chosen.length;
 const cards=[
  ['calories',partial?words('Kalori*','Calories*'):words('Kalori','Calories'),'kkal','calai-stat-kcal'],
  ['carbs_g',tr('Karbohidrat'),'g','calai-stat-carbs'],
  ['protein_g','Protein','g','calai-stat-protein'],
  ['fat_g',tr('Lemak'),'g','calai-stat-fat'],
  ['fiber_g',tr('Serat'),'g','calai-stat-fiber'],
 ];
 facts.innerHTML=cards.map(([key,label,unit,cls])=>`<div class="calai-stat ${cls}"><dt>${esc(label)}</dt><dd>${totals[key]==null?'—':fmt(totals[key],key==='calories'?0:1)+' <small>'+(key==='calories'?tr('kkal'):unit)+'</small>'}</dd></div>`).join('');
 const message=document.querySelector('#scan-coverage');
 message.textContent=known.length<chosen.length?(known.length?
  words('Total sementara dari ','Partial total from ')+known.length+'/'+chosen.length+words(' bahan. Cocokkan sisanya di bawah.',' ingredients. Match the rest below.'):
  words('Cocokkan bahan di bawah untuk melihat nilai gizi.','Match ingredients below to see nutrient values.')):
  known.length&&totals.fiber_g==null?words('Data serat sebagian belum lengkap.','Fiber data is partially incomplete.'):
  words('Komposisi gizi telah disesuaikan dengan database resmi. Periksa berat sebelum menyimpan.','Nutrition matched against official databases. Review weights before saving.');
 const weight=document.querySelector('#scan-weight');if(document.activeElement!==weight)weight.value=grams?String(Number(grams.toFixed(2))):'';weight.disabled=!grams;
}
export function bindTotalWeight(editor,refresh){
 const input=document.querySelector('#scan-weight');
 let baseline;
 const capture=()=>{
  const {chosen,grams}=summary(editor.rows);
  return {parts:chosen.map(row=>({row,grams:row.grams})),total:grams};
 };
 input.onfocus=()=>{baseline=capture()};
 function apply(){
  baseline??=capture();
  const next=Number(input.value),scale=next/baseline.total;
  const amounts=baseline.parts.map(p=>Number((p.grams*scale).toFixed(2)));
  if(!input.value||!Number.isFinite(scale)||amounts.some(n=>n<=0||n>3000))return false;
  if(baseline.parts.some((p,i)=>p.row.grams!==amounts[i])){
   baseline.parts.forEach((p,i)=>{p.row.grams=amounts[i]});refresh();
  }
  return true;
 }
 input.oninput=apply;
 input.onblur=()=>{
  const valid=apply();
  if(!valid){baseline.parts.forEach(p=>{p.row.grams=p.grams});refresh()}
  input.value=String(Number(summary(editor.rows).grams.toFixed(2)));baseline=null;
  if(!valid)document.querySelector('#scan-coverage').textContent=words('Pilih berat yang membuat tiap bahan lebih dari 0 dan maksimal 3.000 g.','Choose a weight that keeps each item above 0 and at or below 3,000 g.');
 };
}
