import {tr,lang,locale} from './language.js?v=v4-3';
import {$,esc,fmt,nutrientText,select,field,meals,sources,api,modal,close,notice,submit,cacheGet,cacheSet,cacheDel} from './core.js?v=v4-3';
import {words,bindVoice,choiceNumber} from './voice.js?v=v4-3';
import {photoPanel,updateSummary,loadSnapshot,bindTotalWeight} from './photo-summary.js?v=v4-3';
const units={get butir(){return tr("Butir telur")},get g(){return tr("Gram")},get centong(){return tr("Centong")},get potong(){return tr("Potong")},get sdm(){return tr("Sendok makan")},get mangkuk(){return tr("Mangkuk")}};
const approximate={butir:50,g:1,centong:100,potong:50,sdm:10,mangkuk:150};
let editor;
let scanProvider='ollama';
const catalogMem={};
const catalogInflight={};
let recentMem=null;
export function setScanProvider(value){scanProvider=value}
export function setRecentFoods(list){
 if(!Array.isArray(list))return;
 recentMem=list;
 cacheSet('recent:'+lang,list);
}
function getRecentFoods(){
 if(recentMem)return recentMem;
 const cached=cacheGet('recent:'+lang,7*86400000);
 if(Array.isArray(cached)){recentMem=cached;return cached;}
 return [];
}
function recordRecentLocal(rows){
 const cur=getRecentFoods().slice();
 for(const r of rows){
  if(!r.food_id||!r.per_100g)continue;
  const idx=cur.findIndex(x=>x.id===r.food_id);
  const entry={...r.per_100g,id:r.food_id,name:r.item_name,last_weight_g:Math.round(r.grams*10)/10,log_count:(idx>=0?(cur[idx].log_count||1)+1:1)};
  if(idx>=0)cur.splice(idx,1);
  cur.unshift(entry);
 }
 recentMem=cur.slice(0,12);
 cacheSet('recent:'+lang,recentMem);
}
export function invalidateCatalogCache(){
 delete catalogMem.id;delete catalogMem.en;
 cacheDel('catalog:id');cacheDel('catalog:en');
}
async function fetchCatalog(targetLang=lang){
 if(catalogInflight[targetLang])return catalogInflight[targetLang];
 catalogInflight[targetLang]=api('/foods/catalog?language='+targetLang).then(res=>{
  const items=res?.items||[];
  catalogMem[targetLang]=items;
  cacheSet('catalog:'+targetLang,items);
  return items;
 }).finally(()=>{delete catalogInflight[targetLang]});
 return catalogInflight[targetLang];
}
export function prefetchCatalog(){
 const curLang=lang;
 if(catalogMem[curLang]?.length)return;
 const cached=cacheGet('catalog:'+curLang,12*3600000);
 if(Array.isArray(cached)&&cached.length){catalogMem[curLang]=cached;return;}
 fetchCatalog(curLang).catch(()=>{});
}
async function ensureCatalog(){
 const curLang=lang;
 if(catalogMem[curLang]?.length)return catalogMem[curLang];
 const cached=cacheGet('catalog:'+curLang,12*3600000);
 if(Array.isArray(cached)&&cached.length){
  catalogMem[curLang]=cached;
  return cached;
 }
 return await fetchCatalog(curLang);
}
function scoreLocalFood(item,rawTerm){
 const term=rawTerm.trim().toLowerCase();
 if(!term)return 50;
 const n1=(item.name||'').toLowerCase();
 const n2=(item.alt_name||'').toLowerCase();
 const hay=n2?`${n1} ${n2}`:n1;
 if(n1===term||n2===term)return 0;
 if(n1.startsWith(term)||n2.startsWith(term))return 1;
 const words1=n1.split(/[\s,()/\-]+/);
 const words2=n2?n2.split(/[\s,()/\-]+/):[];
 if(words1.some(w=>w.startsWith(term))||words2.some(w=>w.startsWith(term)))return 2;
 if(n1.includes(term)||n2.includes(term))return 3;
 const tokens=term.split(/\s+/).filter(Boolean);
 if(tokens.length>1&&tokens.every(t=>hay.includes(t)))return 4;
 return null;
}
function newEditor(day,type,done){return {request_id:Array.from(crypto.getRandomValues(new Uint32Array(4)),v=>v.toString(16).padStart(8,'0')).join(''),day,type,done,rows:[],tab:'manual',draft:null,query:'',image:null,photoSeq:0,seq:0,locked:false}}
export function openLog(day,type,done){editor=newEditor(day,type,done);show()}
export function openRecipe(day,type,done,ingredients){
 editor=newEditor(day,type,done);
 editor.rows=ingredients.map(({food,grams})=>({item_name:food.name,food_id:food.id,data_source_label:food.source,grams,unit:'g',checked:true,per_100g:food}));
 show();$('#cart').scrollIntoView({block:'nearest'});
}
export function reviewDraft(d,done,image=null){
 editor=newEditor(d.logged_date,d.meal_type,done);editor.draft=d;editor.image=image;
 editor.rows=d.detected_items.map((i,index)=>({...i,candidate:index,grams:i.weight_g,unit:i.food_id==='171287'?'butir':'g',checked:!i.optional}));
 show();$('#modal').scrollTop=0;
}
function portionPresetChips(r,i){
 if(r.food_id==='171287'){
  return [1,2,3].map(n=>`<button type="button" class="portion-chip ${r.unit==='butir'&&Math.abs(r.grams-n*50)<1?'active':''}" data-preset-row="${i}" data-preset-unit="butir" data-preset-val="${n}">${n} ${words('butir','egg'+(n>1?'s':''))}</button>`).join('')+
   `<button type="button" class="portion-chip ${r.unit==='g'&&Math.abs(r.grams-100)<1?'active':''}" data-preset-row="${i}" data-preset-unit="g" data-preset-val="100">100 g</button>`;
 }
 return [50,100,150,200,250].map(g=>`<button type="button" class="portion-chip ${r.unit==='g'&&Math.abs(r.grams-g)<1?'active':''}" data-preset-row="${i}" data-preset-unit="g" data-preset-val="${g}">${g} g</button>`).join('');
}
function basket(){
 return editor.rows.map((r,i)=>`<div class="basketrow" data-basket-row="${i}"><div class="rowline"><strong>${esc(r.item_name)}</strong>${editor.draft?`<button type="button" class="link" data-replace="${i}">${tr("Ganti bahan")}</button>`:''}<button type="button" class="link" data-remove="${i}">${tr("Hapus")}</button></div>${editor.draft&&!r.food_id?("<small>"+tr("Belum cocok. Pilih Ganti bahan untuk menentukan nilai gizi.")+"</small>"):`<small>${esc(sources[r.data_source_label]||r.data_source_label)}${r.data_source_label==='usda'&&/^\d+$/.test(r.food_id)?` · <a href="https://fdc.nal.usda.gov/food-details/${r.food_id}/nutrients" target="_blank" rel="noopener">FDC ${r.food_id}</a>`:''}${r.cooking_method?' · '+esc(r.cooking_method):''} · <span data-energy="${i}">${fmt(r.grams*r.per_100g.calories/100,1)}</span> ${tr("kkal")}</small><small class="nutrients" data-nutrients="${i}">${esc(nutrientText(r.per_100g,r.grams))}</small>`}
 ${r.optional?`<label class="check"><input type="checkbox" data-include="${i}" ${r.checked?'checked':''}>${tr("Sertakan bahan tambahan ini")}</label>`:''}
 <div class="pair"><label class="field">${tr("Porsi")}<input aria-label="${tr("Porsi")} ${esc(r.item_name)}" data-gr="${i}" type="number" step="any" min="0.01" value="${Number((r.grams/approximate[r.unit]).toFixed(3))}"></label><label class="field">${tr("Satuan")}<select data-unit="${i}">${Object.entries(units).filter(([k])=>k!=='butir'||r.food_id==='171287').map(([k,v])=>`<option value="${k}" ${k===r.unit?'selected':''}>${v}</option>`).join('')}</select></label></div>
 <div class="portion-chips" aria-label="${words('Porsi cepat','Quick portions')}">${portionPresetChips(r,i)}</div>
 <small class="fine" data-grams="${i}">${weightHint(r)}</small></div>`).join('');
}
function weightHint(r){return r.unit==='g'?'':`≈ ${fmt(r.grams,1)} g · ${tr("perkiraan")} ${approximate[r.unit]} g per ${units[r.unit].toLowerCase()}. ${tr("Pilih gram untuk hasil timbangan.")}`}
function wireBasket(){
 $('#saveerr').textContent='';$('#basket').innerHTML=basket();const box=$('#basket');
 box.querySelectorAll('[data-replace]').forEach(b=>b.onclick=()=>{
  editor.replacing=editor.rows[Number(b.dataset.replace)];
  const key=editor.replacing.item_name.toLowerCase();
  editor.query=({yogurt:'yoghurt','greek yogurt':'greek',oatmeal:'oat',berries:'berry','roti tawar':'kerupuk',bread:'kerupuk'})[key]||key;
  editor.refQuery=editor.replacing.reference_query||key;
  show();$('#query').focus();
 });
 box.querySelectorAll('[data-remove]').forEach(b=>b.onclick=()=>{editor.rows.splice(+b.dataset.remove,1);wireBasket()});
 box.querySelectorAll('[data-gr]').forEach(el=>el.oninput=()=>{const i=+el.dataset.gr,r=editor.rows[i];r.grams=Number(el.value)*approximate[r.unit];if(!editor.draft||r.food_id){box.querySelector(`[data-energy="${i}"]`).textContent=fmt(r.grams*r.per_100g.calories/100,1);box.querySelector(`[data-nutrients="${i}"]`).textContent=nutrientText(r.per_100g,r.grams);}box.querySelector(`[data-grams="${i}"]`).textContent=weightHint(r);updateSummary(editor)});
 box.querySelectorAll('[data-unit]').forEach(el=>el.onchange=()=>{const row=editor.rows[+el.dataset.unit];row.unit=el.value;wireBasket()});
 box.querySelectorAll('[data-include]').forEach(el=>el.onchange=()=>{editor.rows[+el.dataset.include].checked=el.checked;$('#saveerr').textContent='';updateSummary(editor)});
 box.querySelectorAll('[data-preset-row]').forEach(btn=>btn.onclick=()=>{
  const i=+btn.dataset.presetRow,r=editor.rows[i];
  const u=btn.dataset.presetUnit,v=Number(btn.dataset.presetVal);
  r.unit=u;r.grams=v*approximate[u];
  wireBasket();
 });
 updateSummary(editor);
}
function addFood(food,customGrams=null){
 const previous=editor.replacing;
 const grams=customGrams??editor.spokenGrams??previous?.grams??food.last_weight_g??100;
 const unit=food.id==='171287'&&(grams%50===0)?'butir':'g';
 const row={item_name:food.name,food_id:food.id,data_source_label:food.source,grams,unit,checked:true,per_100g:food};
 editor.spokenGrams=null;
 if(previous){editor.rows[editor.rows.indexOf(previous)]=row;editor.replacing=null;editor.query='';show();return}
 editor.rows.push(row);
 wireBasket();
}
function renderRecentBar(){
 const box=$('#recent-bar');
 if(!box||editor.replacing||editor.query.trim()){if(box)box.innerHTML='';return}
 const recents=getRecentFoods();
 if(!recents.length){box.innerHTML='';return}
 box.innerHTML=`<p class="fine" style="margin:0 0 6px">${words('Terbaru & sering dimakan (1 ketuk):','Recent & frequent (1-tap):')}</p><div class="recent-chips">${recents.slice(0,8).map((f,i)=>`<button type="button" class="recent-chip" data-recent="${i}"><span>${esc(f.name)}</span><small>${fmt(f.last_weight_g||100,0)} g</small><b>＋</b></button>`).join('')}</div>`;
 box.querySelectorAll('[data-recent]').forEach(b=>b.onclick=()=>{
  const f=recents[+b.dataset.recent];
  addFood(f,f.last_weight_g||100);
  notice(words(`${f.name} (${fmt(f.last_weight_g||100,0)} g) ditambahkan.`,`Added ${f.name} (${fmt(f.last_weight_g||100,0)} g).`));
 });
}
async function loadTemplatesBar(){
 const box=$('#templates-bar');
 if(!box)return;
 const cached=cacheGet('templates:'+lang,300000);
 const draw=list=>{
  if(!box.isConnected)return;
  if(!list?.length){box.innerHTML='';return}
  box.innerHTML=`<p class="fine" style="margin:0 0 6px">${words('Menu favorit (1 klik):','Favorite meals (1-click):')}</p><div class="template-chips">${list.map(t=>`<span class="chip"><button type="button" data-tpl-log="${esc(t.id)}">★ ${esc(t.name)}</button><button type="button" data-tpl-del="${esc(t.id)}" aria-label="${words('Hapus favorit','Delete favorite')}">×</button></span>`).join('')}</div>`;
  box.querySelectorAll('[data-tpl-log]').forEach(b=>b.onclick=async()=>{
   try{
    const saved=await api(`/templates/${b.dataset.tplLog}/log`,'POST',{logged_date:editor.day,meal_type:editor.type});
    close();await editor.done(saved);notice(words('Menu favorit tercatat.','Favorite meal logged.'));
   }catch(ex){notice(ex.message)}
  });
  box.querySelectorAll('[data-tpl-del]').forEach(b=>b.onclick=async()=>{
   if(!window.confirm(words('Hapus template favorit ini?','Delete this favorite template?')))return;
   try{await api('/templates/'+b.dataset.tplDel,'DELETE');cacheDel('templates:'+lang);loadTemplatesBar()}catch(ex){notice(ex.message)}
  });
 };
 if(cached)draw(cached);
 try{
  const list=await api('/templates');
  cacheSet('templates:'+lang,list);
  draw(list);
 }catch{}
}
async function openHiddenCatalog(){
 try{
  const hidden=await api('/foods/hidden');
  modal(words('Katalog tersembunyi','Hidden catalog'),hidden.length
   ? `<p class="sub">${words('Makanan bawaan yang Anda hapus dari katalog dapat dipulihkan di sini.','Built-in catalog foods you removed can be restored here.')}</p><ul class="list">${hidden.map(f=>`<li class="rowline"><span>${esc(f.name)}</span><button class="ghost" data-restore="${esc(f.id)}">${words('Pulihkan','Restore')}</button></li>`).join('')}</ul><button class="ghost" id="back-cat">${tr("Kembali")}</button>`
   : `<p class="sub">${words('Belum ada makanan katalog yang disembunyikan.','No hidden catalog foods yet.')}</p><button class="ghost" id="back-cat">${tr("Kembali")}</button>`);
  $('#back-cat').onclick=show;
  $('#modal-body').querySelectorAll('[data-restore]').forEach(b=>b.onclick=async()=>{
   await api(`/foods/${b.dataset.restore}/restore`,'POST');
   invalidateCatalogCache();
   notice(words('Makanan dipulihkan ke katalog.','Food restored to catalog.'));
   openHiddenCatalog();
  });
 }catch(ex){notice(ex.message)}
}
function renderResults(e,results,refs=[]){
 if(e!==editor||!$('#results'))return;
 e.choices=results.slice();
 $('#results').innerHTML=results.map((f,i)=>`<div class="result"><div><strong><span class="food-number">${i+1}.</span> ${esc(f.name)}</strong><small>${esc(sources[f.source]||f.source)} · ${fmt(f.calories)} ${tr("kkal")} per 100 g</small><small class="nutrients">${esc(nutrientText(f))}</small></div><div class="result-actions"><button class="icon danger" type="button" data-del-food="${esc(f.id)}" title="${words('Hapus dari katalog','Remove from catalog')}" aria-label="${words('Hapus','Delete')} ${esc(f.name)}">🗑</button><button class="icon" type="button" data-food="${i}" aria-label="${tr("Tambah")} ${esc(f.name)}">＋</button></div></div>`).join('')||("<p class=\"sub\">"+tr("Makanan belum ada. Tambahkan melalui Makanan pribadi.")+"</p>");
 $('#results').querySelectorAll('[data-food]').forEach(b=>b.onclick=()=>addFood(results[+b.dataset.food]));
 $('#results').querySelectorAll('[data-del-food]').forEach(b=>b.onclick=async()=>{
  const fid=b.dataset.delFood;
  const target=results.find(x=>x.id===fid);
  if(!window.confirm(words(`Hapus "${target?.name||''}" dari katalog makanan Anda? Riwayat jurnal lama tetap aman.`,`Remove "${target?.name||''}" from your catalog? Past journal logs stay intact.`)))return;
  try{
   const res=await api('/foods/'+encodeURIComponent(fid),'DELETE');
   invalidateCatalogCache();
   notice(res.mode==='deleted'?words('Makanan pribadi dihapus dari katalog.','Custom food deleted from catalog.'):words('Makanan dihapus dari katalog Anda (bisa dipulihkan kapan saja).','Food removed from your catalog (can be restored anytime).'));
   search();
  }catch(ex){notice(ex.message)}
 });
 if(e.replacing&&refs.length){
  const extra=refs.filter(f=>!results.some(r=>r.id===f.id));
  e.choices.push(...extra);
  const box=$('#results');
  box.insertAdjacentHTML('beforeend',extra.map((f,i)=>`<div class="result"><div><strong><span class="food-number">${results.length+i+1}.</span> ${esc(f.name)}</strong><small>USDA SR Legacy · <a target="_blank" rel="noopener" href="https://fdc.nal.usda.gov/food-details/${esc(f.id)}/nutrients">FDC ${esc(f.id)}</a> · ${fmt(f.calories)} ${tr("kkal")} per 100 g</small><small>${esc(nutrientText(f))}</small></div><button type="button" data-ref="${i}">${tr("Gunakan")}</button></div>`).join(''));
  if(!results.length&&extra.length)box.querySelector('p.sub')?.remove();
  box.querySelectorAll('[data-ref]').forEach(b=>b.onclick=()=>addFood(extra[Number(b.dataset.ref)]));
 }
}
async function search(){
 const e=editor,seq=++e.seq;e.choices=[];
 renderRecentBar();
 const term=e.query.trim();
 try{
  const items=await ensureCatalog();
  if(e!==editor||seq!==e.seq||!$('#results'))return;
  const scored=[];
  for(const item of items){
   const s=scoreLocalFood(item,term);
   if(s!==null)scored.push([s,(item.name||'').toLowerCase(),item]);
  }
  scored.sort((a,b)=>a[0]-b[0]||(a[1]<b[1]?-1:a[1]>b[1]?1:0));
  const top=scored.slice(0,60).map(x=>x[2]);
  renderResults(e,top,[]);
  if(e.replacing){
   const refQuery=(e.refQuery??e.query).trim();
   if(refQuery){
    const refs=await api('/foods/reference?q='+encodeURIComponent(refQuery)).catch(()=>[]);
    if(e===editor&&seq===e.seq&&$('#results'))renderResults(e,top,refs);
   }
  }
 }catch(ex){
  // Fallback to server search if catalog endpoint fails
  try{
   const results=await api('/foods/search?q='+encodeURIComponent(e.query));
   if(e===editor&&seq===e.seq&&$('#results'))renderResults(e,results,[]);
  }catch(ex2){if(e===editor&&$('#results'))$('#results').textContent=ex2.message||ex.message}
 }
}
async function voiceFood(e,speech){
 const status=$('#entry .voice-status');
 const number=choiceNumber(speech);
 function pick(food){
  addFood(food);
  const current=$('#entry .voice-status');
  if(current)current.textContent=words('Dipilih: ','Selected: ')+food.name;
 }
 if(number!==null){
  if(e.choices?.[number])pick(e.choices[number]);
  else status.textContent=words('Pilih nomor bahan yang tampil.','Choose an ingredient number shown in the list.');
  return;
 }
 const text=speech.toLowerCase().trim().replace(/[.!?]+$/,'').replace(/^(pilih|tambahkan|tambah|choose|pick|add)\s+/,'');
 const amount=text.match(/(?:^|\s)(\d+(?:[.,]\d+)?)\s*(?:g|gram|grams)\b/i);
 e.spokenGrams=amount?Number(amount[1].replace(',','.')):null;
 if(e.spokenGrams!==null&&(e.spokenGrams<=0||e.spokenGrams>3000)){status.textContent=tr('Periksa porsi. Berat per item harus lebih dari 0 dan maksimal 3.000 gram.');e.spokenGrams=null;return}
 const term=text.replace(amount?.[0]||'','').trim();
 const synonyms={
  'chicken breast':'dada ayam','chicken thigh':'paha atas ayam','chicken drumstick':'paha bawah ayam',
  chicken:'ayam','ground beef':'daging sapi giling',fish:'ikan',tilapia:'ikan nila',shrimp:'udang',squid:'cumi-cumi',
  'brown rice':'nasi merah','white rice':'nasi putih',egg:'telur',eggs:'telur',banana:'pisang',avocado:'alpukat',
  strawberries:'stroberi',strawberry:'stroberi',papaya:'pepaya',guava:'jambu biji',spinach:'bayam',oat:'oats',
  'greek yogurt':'greek','greek yoghurt':'greek',tofu:'tahu',tempeh:'tempe','sesame oil':'minyak wijen',
  'olive oil':'minyak zaitun','soy sauce':'kecap asin','oyster sauce':'saus tiram','tomato sauce':'saus tomat',
  'apple cider vinegar':'cuka apel','green beans':'buncis',broccoli:'brokoli',carrot:'wortel',kale:'kangkung'
 };
 const query=synonyms[term]||term;
 e.query=query;e.refQuery=term;
 const qEl=$('#query');if(qEl)qEl.value=query;
 await search();
 if(editor!==e||!status.isConnected)return;
 const exact=e.choices.find(f=>f.name.toLowerCase()===query||(f.alt_name||'').toLowerCase()===query);
 if(exact||e.choices.length===1){pick(exact||e.choices[0]);return}
 $('#results')?.scrollIntoView({behavior:'smooth',block:'nearest'});
 status.textContent=e.choices.length?words(`Ditemukan ${e.choices.length} pilihan untuk “${query}”. Ucapkan “pilih nomor …” atau ketuk ＋.`,`Found ${e.choices.length} options for “${query}”. Say “choose number …” or tap ＋.`):words(`“${query}” belum ditemukan di katalog. Coba sebut kata singkat lain.`,`No match for “${query}”. Try a shorter keyword.`);
}
function customForm(){
 modal((tr("Makanan pribadi")),`<p class="sub">${tr("Salin nilai gizi per <strong>100 gram</strong> dari label atau resepmu.")}</p><form>${field((tr("Nama makanan")),'name','text','maxlength="100"')}${field((tr("Energi")+" ("+tr("kkal")+")"),'calories','number','step="any" min="0" max="1000"')}<div class="pair">${field((tr("Karbohidrat")+" (g)"),'carbs_g','number','step="any" min="0" max="100"')}${field('Protein (g)','protein_g','number','step="any" min="0" max="100"')}</div>${field((tr("Lemak")+" (g)"),'fat_g','number','step="any" min="0" max="100"')}<label class="field">${tr("Serat (g, opsional)")}<input name="fiber_g" type="number" step="any" min="0" max="100" placeholder="${tr("Kosongkan jika tidak tercantum")}"></label><p class="error" role="alert"></p><div class="actions"><button class="btn" type="submit">${tr("Simpan makanan")}</button><button class="ghost" type="button" id="back">${tr("Kembali")}</button></div></form>`);
 $('#back').onclick=show;
 submit($('#modal-body form'),async d=>{for(const k of ['calories','carbs_g','protein_g','fat_g'])d[k]=Number(d[k]);d.fiber_g=d.fiber_g===''?null:Number(d.fiber_g);const f=await api('/foods/custom','POST',d);invalidateCatalogCache();show();addFood(f)});
}
const presetMem={};
async function ensurePresets(){
 const curLang=lang;
 if(presetMem[curLang]?.length)return presetMem[curLang];
 const cached=cacheGet('presets-v38:'+curLang,24*3600000);
 if(Array.isArray(cached)&&cached.length){presetMem[curLang]=cached;return cached;}
 const res=await api('/foods/presets?language='+curLang);
 const items=res?.items||[];
 presetMem[curLang]=items;
 cacheSet('presets-v38:'+curLang,items);
 return items;
}
function presetsUI(){
 const e=editor;
 const cats={
  all:words('Semua','All'),
  breakfast:words('Sarapan','Breakfast'),
  main:words('Nusantara','Local'),
  international:'🌍 Global',
  snack:words('Camilan','Snacks'),
  drink:words('Minuman','Drinks'),
 };
 e.presetCat=e.presetCat||'all';
 e.presetMult=e.presetMult||1;
 e.presetQ=e.presetQ||'';
 $('#entry').innerHTML=`<p class="sub">${words('60+ paket menu Indonesia & Global siap catat dalam 1 ketuk — bahan & makro sudah terhitung otomatis.','60+ Indonesian & Global meal combos in 1 tap — ingredients & macros pre-calculated.')}</p>
 <div class="preset-controls">
  <input id="preset-q" placeholder="${words('Cari kombo: nasi padang, ramen, soto, burger, kopi…','Search combos: rendang, ramen, soto, burger…')}" value="${esc(e.presetQ)}" autocomplete="off">
  <div class="preset-mult" role="group" aria-label="${words('Skala porsi','Portion scale')}">
   ${[0.5,1,1.5].map(m=>`<button type="button" class="portion-chip ${e.presetMult===m?'active':''}" data-pmult="${m}">${m}×</button>`).join('')}
  </div>
 </div>
 <div class="portion-chips" id="preset-cats" style="margin-bottom:10px">
  ${Object.entries(cats).map(([k,v])=>`<button type="button" class="portion-chip ${e.presetCat===k?'active':''}" data-pcat="${k}">${esc(v)}</button>`).join('')}
 </div>
 <div id="preset-list" class="scroll"><p class="sub">${words('Memuat kombo…','Loading combos…')}</p></div>`;

 let allItems=[];
 const renderList=()=>{
  const box=$('#preset-list');
  if(!box)return;
  const q=e.presetQ.trim().toLowerCase();
  const m=e.presetMult||1;
  const filtered=allItems.filter(p=>{
   if(e.presetCat!=='all'&&p.category!==e.presetCat)return false;
   if(!q)return true;
   return (p.name||'').toLowerCase().includes(q)||(p.alt_name||'').toLowerCase().includes(q);
  });
  box.innerHTML=filtered.map(p=>`<div class="result preset-item"><div><strong>${esc(p.name)}</strong><small>${esc(p.portion)} (${m}×) · <b>${fmt(p.calories*m)} ${tr("kkal")}</b></small><small class="nutrients">${tr("Karbohidrat")} ${fmt(p.carbs_g*m,1)}g · Protein ${fmt(p.protein_g*m,1)}g · ${tr("Lemak")} ${fmt(p.fat_g*m,1)}g</small></div><button class="btn preset-log-btn" type="button" data-plog="${esc(p.id)}">＋ ${words('Catat','Log')}</button></div>`).join('')||`<p class="sub">${words('Kombo tidak ditemukan.','No matching combo.')}</p>`;
  box.querySelectorAll('[data-plog]').forEach(btn=>btn.onclick=async()=>{
   btn.disabled=true;
   try{
    const saved=await api('/meals/preset','POST',{
     request_id:e.request_id+'-'+btn.dataset.plog,
     preset_id:btn.dataset.plog,
     meal_type:e.type,
     logged_date:e.day,
     multiplier:e.presetMult||1,
    });
    close();
    await e.done(saved);
    notice(words('Kombo makanan tercatat!','Meal combo logged!'));
   }catch(ex){notice(ex.message);btn.disabled=false}
  });
 };

 $('#preset-q').oninput=ev=>{e.presetQ=ev.target.value;renderList()};
 $('#preset-cats').querySelectorAll('[data-pcat]').forEach(b=>b.onclick=()=>{
  e.presetCat=b.dataset.pcat;
  $('#preset-cats').querySelectorAll('[data-pcat]').forEach(x=>x.classList.toggle('active',x===b));
  renderList();
 });
 $('#entry').querySelectorAll('[data-pmult]').forEach(b=>b.onclick=()=>{
  e.presetMult=Number(b.dataset.pmult);
  $('#entry').querySelectorAll('[data-pmult]').forEach(x=>x.classList.toggle('active',x===b));
  renderList();
 });
 ensurePresets().then(items=>{allItems=items;renderList()}).catch(ex=>{if($('#preset-list'))$('#preset-list').innerHTML=`<p class="error">${esc(ex.message)}</p>`});
}

async function compress(blob){
 let url,bitmap;
 try{
  let img;
  if(typeof createImageBitmap==='function'){
    bitmap=await createImageBitmap(blob);
    img=bitmap;
  }else{
    url=URL.createObjectURL(blob);img=new Image();
    await new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=reject;img.src=url});
  }
  const width=img.naturalWidth||img.width,height=img.naturalHeight||img.height;
  const scale=Math.min(1,640/Math.max(width,height)),c=document.createElement('canvas');
  c.width=Math.max(1,Math.round(width*scale));c.height=Math.max(1,Math.round(height*scale));
  const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(img,0,0,c.width,c.height);
  const data=c.toDataURL('image/jpeg',.82).split(',')[1];
  return new Blob([Uint8Array.from(atob(data),ch=>ch.charCodeAt(0))],{type:'image/jpeg'});
 }catch{throw Error((tr("Gambar tidak dapat dibaca. Pilih foto JPEG, PNG atau WebP.")))}
 finally{if(url)URL.revokeObjectURL(url);if(bitmap)bitmap.close()}
}
async function runPhotoScan(){
 const e=editor;
 if(!e||!e.image||e.locked)return;
 if((scanProvider==='groq'||scanProvider==='gemini')&&$('#cloudconsent')&&!$('#cloudconsent').checked){
  if($('#scanerr'))$('#scanerr').textContent=tr("Centang persetujuan untuk mengirim foto ini.");
  return;
 }
 try{localStorage.setItem('macromate-ai-consent','1')}catch{}
 e.locked=true;
 const btn=$('#scanbtn'),drop=$('.calai-dropzone'),st=$('#scan-live-status');
 if(btn){btn.disabled=true;btn.textContent=words('Menganalisis & verifikasi database resmi…','Scanning & verifying official databases…')}
 if(drop)drop.classList.add('is-scanning');
 if(st)st.textContent=words('Mengenali bahan & mencocokkan nilai gizi resmi (TKPI / USDA / Open Food Facts)…','Detecting items & matching official nutrition databases…');
 if($('#scanerr'))$('#scanerr').textContent='';
 const submittedImage=e.image;
 const form=new FormData();
 form.set('file',submittedImage,'meal.jpg');
 form.set('logged_date',e.day);
 form.set('meal_type',e.type);
 const hint=$('#photo-hint')?.value?.trim();
 if(hint)form.set('food_hint',hint);
 if(scanProvider==='groq'||scanProvider==='gemini'){form.set('share_with_groq','true');form.set('share_with_ai','true');}
 try{
  const result=await api('/meals/scan','POST',form);
  invalidateCatalogCache();
  if(e===editor&&$('#modal').open)reviewDraft(result,e.done,submittedImage);
  await e.done();
 }catch(ex){
  if(e===editor&&$('#scanerr'))$('#scanerr').textContent=ex.message;
 }finally{
  e.locked=false;
  if(drop)drop.classList.remove('is-scanning');
  if(st)st.textContent='';
  if(btn){btn.disabled=!e.image;btn.textContent='↻ '+words('Pindai ulang foto','Rescan photo')}
 }
}
async function preparePhoto(blob,autoScan=true){
 const e=editor,revision=++e.photoSeq;
 if($('#scanbtn'))$('#scanbtn').disabled=true;
 try{
  const result=await compress(blob);
  if(e!==editor||revision!==e.photoSeq||!$('#preview'))return;
  e.image=result;
  const el=$('#preview');
  const u=URL.createObjectURL(result);
  el.onload=()=>URL.revokeObjectURL(u);
  el.src=u;el.hidden=false;
  if($('#scanbtn'))$('#scanbtn').disabled=e.locked;
  if($('#scanerr'))$('#scanerr').textContent='';
  if(autoScan&&!e.locked){
   const okConsent=!(scanProvider==='groq'||scanProvider==='gemini')||Boolean($('#cloudconsent')?.checked);
   if(okConsent)runPhotoScan();
  }
 }catch(ex){
  if(e===editor&&revision===e.photoSeq&&$('#scanerr')){e.image=null;$('#preview').hidden=true;$('#scanerr').textContent=ex.message}
 }
}
window.addEventListener('rasa-camera',async({detail})=>{if(!$('#modal').open||!$('#preview'))return;
 if(detail.error){$('#scanerr').textContent=tr(detail.error);return}
 if(detail.base64){const data=Uint8Array.from(atob(detail.base64),c=>c.charCodeAt(0));await preparePhoto(new Blob([data],{type:'image/jpeg'}),true)}});
window.addEventListener('macromate-barcode',({detail})=>{
 if(detail?.code&&$('#barcode-input')){$('#barcode-input').value=detail.code;$('#barcode-lookup')?.click()}
});
let barcodeStream=null,barcodeTimer=null;
function stopBarcodeCam(){
 if(barcodeTimer){clearInterval(barcodeTimer);barcodeTimer=null}
 if(barcodeStream){barcodeStream.getTracks().forEach(t=>t.stop());barcodeStream=null}
 const wrap=$('#barcode-cam-wrap');if(wrap)wrap.hidden=true;
}
$('#modal')?.addEventListener('close',stopBarcodeCam);
function barcodeUI(){
 stopBarcodeCam();
 const canLive=Boolean(navigator.mediaDevices?.getUserMedia);
 $('#entry').innerHTML=`<p class="sub">${words('Pindai barcode atau QR URL kemasan (GS1 Digital Link) dari seluruh Asia & mancanegara — Open Food Facts Global + USDA.','Scan package barcodes or QR URLs (GS1 Digital Link) across all of Asia & worldwide — Open Food Facts Global + USDA.')}</p>
 <div class="barcode-row"><input id="barcode-input" inputmode="text" maxlength="300" placeholder="8998009010101 / https://id.gs1.org/01/..."><button class="btn" type="button" id="barcode-lookup">${words('Cari','Lookup')}</button></div>
 ${canLive?`<div class="actions" style="margin-top:8px"><button class="ghost" type="button" id="barcode-start">📷 ${words('Scan barcode / QR dengan kamera','Scan barcode / QR with camera')}</button></div>
 <div id="barcode-cam-wrap" class="barcode-cam-wrap" hidden><video id="barcode-video" playsinline muted autoplay></video><div class="barcode-guide"></div><button class="ghost" type="button" id="barcode-stop" style="margin-top:8px">${words('Hentikan kamera','Stop camera')}</button></div>`:''}
 <p class="fine" id="barcode-status" role="status"></p><p class="error" role="alert" id="barcode-err"></p><div id="barcode-res"></div>`;

 const lookup=async()=>{
  const code=$('#barcode-input').value.trim();
  const err=$('#barcode-err'),box=$('#barcode-res');
  err.textContent='';box.innerHTML='';
  if(!code){err.textContent=words('Masukkan kode barcode terlebih dahulu.','Enter a barcode first.');return}
  $('#barcode-lookup').disabled=true;
  try{
   const f=await api('/foods/barcode?code='+encodeURIComponent(code));
   box.innerHTML=`<div class="result"><div><strong>${esc(f.name)}</strong><small>${esc(sources[f.source]||f.source||'Open Food Facts')} · ${fmt(f.calories)} ${tr("kkal")} per 100 g</small><small class="nutrients">${esc(nutrientText(f))}</small></div><button class="btn" type="button" id="barcode-add">＋ ${tr("Tambah")}</button></div>`;
   $('#barcode-add').onclick=()=>{addFood(f);notice(words('Produk ditambahkan ke catatan.','Product added to log.'))};
  }catch(ex){
   err.textContent=ex.message;
   if(/belum ada|tidak ditemukan|not found/i.test(ex.message)){
    box.innerHTML=`<button class="ghost" type="button" id="barcode-register" style="margin-top:8px">＋ ${words('Tambahkan produk barcode ini ke katalog bersama','Add this barcode product to shared catalog')}</button>`;
    $('#barcode-register').onclick=()=>{
     modal(words('Tambah produk barcode','Add barcode product'),`<p class="sub">${words('Kode barcode:','Barcode:')} <strong>${esc(code)}</strong> · ${words('Salin nilai gizi per 100 g / 100 ml dari kemasan.','Copy nutrition per 100 g / 100 ml from the label.')}</p><form>${field(tr('Nama makanan'),'name','text','maxlength="100"')}${field(tr('Energi')+' ('+tr('kkal')+')','calories','number','step="any" min="0" max="1000"')}<div class="pair">${field(tr('Karbohidrat')+' (g)','carbs_g','number','step="any" min="0" max="100"')}${field('Protein (g)','protein_g','number','step="any" min="0" max="100"')}</div>${field(tr('Lemak')+' (g)','fat_g','number','step="any" min="0" max="100"')}<label class="field">${tr('Serat (g, opsional)')}<input name="fiber_g" type="number" step="any" min="0" max="100"></label><p class="error" role="alert"></p><div class="actions"><button class="btn" type="submit">${words('Simpan ke katalog bersama','Save to shared catalog')}</button><button class="ghost" type="button" id="bc-back">${tr('Kembali')}</button></div></form>`);
     $('#bc-back').onclick=show;
     submit($('#modal-body form'),async d=>{
      for(const k of ['calories','carbs_g','protein_g','fat_g'])d[k]=Number(d[k]);
      d.fiber_g=d.fiber_g===''?null:Number(d.fiber_g);
      d.code=code;
      const saved=await api('/foods/barcode','POST',d);
      invalidateCatalogCache();
      show();addFood(saved);notice(words('Produk barcode tersimpan ke katalog bersama!','Barcode product saved to shared catalog!'));
     });
    };
   }
  }
  finally{$('#barcode-lookup').disabled=false}
 };
 $('#barcode-lookup').onclick=lookup;
 if($('#barcode-stop'))$('#barcode-stop').onclick=stopBarcodeCam;
 if($('#barcode-start'))$('#barcode-start').onclick=async()=>{
  const err=$('#barcode-err'),st=$('#barcode-status');
  err.textContent='';st.textContent='';
  if(!('BarcodeDetector' in window)){
   err.textContent=words('Browser ini belum mendukung deteksi barcode kamera otomatis (gunakan Chrome/Edge Android/Desktop, atau ketik nomor barcode secara manual).','This browser does not support automatic camera barcode detection yet (use Chrome/Edge or enter the digits manually).');
   return;
  }
  try{
   if(window.ReactNativeWebView){
    const reqId='cam-'+Date.now();
    const granted=await new Promise(resolve=>{
     const done=ev=>{if(ev.detail?.request===reqId){window.removeEventListener('macromate-camera-permission',done);resolve(Boolean(ev.detail.granted))}};
     window.addEventListener('macromate-camera-permission',done);
     window.ReactNativeWebView.postMessage(JSON.stringify({action:'camera-permission',request:reqId}));
     setTimeout(()=>{window.removeEventListener('macromate-camera-permission',done);resolve(true)},5000);
    });
    if(!granted){err.textContent=words('Izin kamera diperlukan untuk memindai barcode / QR.','Camera permission is required to scan barcodes / QR codes.');return}
   }
   const detector=new window.BarcodeDetector({formats:['qr_code','data_matrix','ean_13','ean_8','upc_a','upc_e','code_128','code_39','itf']});
   barcodeStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});
   const video=$('#barcode-video');
   video.srcObject=barcodeStream;
   $('#barcode-cam-wrap').hidden=false;
   st.textContent=words('Arahkan kamera ke barcode atau QR URL kemasan…','Point the camera at the package barcode or QR URL…');
   barcodeTimer=setInterval(async()=>{
    if(!video.isConnected||video.readyState<2)return;
    try{
     const found=await detector.detect(video);
     if(found?.length&&found[0].rawValue){
      const code=found[0].rawValue;
      stopBarcodeCam();
      $('#barcode-input').value=code;
      st.textContent=words('Kode / QR terbaca: ','Code / QR detected: ')+code;
      lookup();
     }
    }catch{}
   },350);
  }catch{
   stopBarcodeCam();
   err.textContent=words('Izin kamera ditolak atau kamera tidak tersedia.','Camera permission denied or camera unavailable.');
  }
 };
}
function photoUI(){
 if(scanProvider==='disabled'){
  $('#entry').innerHTML=("<p class=\"sub\">"+tr("Pemindaian foto belum diaktifkan pada hosting ini. Pilih Cari makanan untuk mencatat porsi.")+"</p>");
  return;
 }
 const native=!!window.ReactNativeWebView;
 $('#entry').innerHTML=`<div class="calai-dropzone">
  <span class="calai-corner tl"></span><span class="calai-corner tr"></span><span class="calai-corner bl"></span><span class="calai-corner br"></span>
  <div class="calai-laser" aria-hidden="true"></div>
  <img id="preview" class="calai-preview" alt="${tr("Foto yang akan dipindai")}" hidden>
  <div class="calai-drop-inner">
   <span class="calai-cam-icon" aria-hidden="true">📷</span>
   <strong>${words('Pilih foto — langsung pindai otomatis','Pick a photo — auto-scans instantly')}</strong>
   <p class="fine" style="margin:4px 0 12px">${words('Resolusi tinggi dioptimalkan otomatis, lalu bahan & nilai gizi dicocokkan ke TKPI, USDA & Open Food Facts.','High-res photos are auto-optimized and verified against official nutrition databases.')}</p>
   ${native?`<div class="actions" style="justify-content:center"><button class="btn" type="button" id="camera">📷 ${tr("Buka kamera")}</button><button class="ghost" type="button" id="gallery">🖼 ${tr("Pilih dari galeri")}</button></div>`:`<label class="btn calai-file-btn">📷 ${words('Pilih atau ambil foto','Choose or take photo')}<input id="photo" class="sr-only-input" type="file" accept="image/*"></label>`}
  </div>
 </div>
 <p class="fine" id="scan-live-status" role="status" style="margin:8px 0 0"></p>
 <label class="field" style="margin-top:10px">${words('Nama makanan / minuman (opsional)','Food / drink name (optional)')}<input id="photo-hint" maxlength="120" placeholder="${words('Misalnya: Montblanc, Bento HokBen, atau Nasi padang','E.g.: Montblanc, Chicken bento, or Ramen')}"></label>
 ${(scanProvider==='groq'||scanProvider==='gemini')?(`<label class="check"><input type="checkbox" id="cloudconsent" checked><span>${words(`Kirim foto ke ${scanProvider==='gemini'?'Gemini':'Groq'} untuk pengenalan bahan otomatis.`,`Send photo to ${scanProvider==='gemini'?'Gemini':'Groq'} for automatic ingredient detection.`)}</span></label>`):''}
 <p class="error" role="alert" id="scanerr"></p>
 <button class="btn full" id="scanbtn" disabled>✦ ${tr("Pindai foto")}</button>`;
 if(native){for(const source of ['camera','gallery'])$('#'+source).onclick=()=>window.ReactNativeWebView.postMessage(JSON.stringify({action:'photo',source}))}
 else $('#photo').onchange=ev=>{if(ev.target.files[0])preparePhoto(ev.target.files[0],true)};
 if(editor.image)preparePhoto(editor.image,false);
 $('#scanbtn').onclick=runPhotoScan;
}
function show(){
 const e=editor,d=e.draft;
 modal(d?(tr("Periksa hasil foto")):(tr("Catat makan")),`${d?photoPanel():''}${select((tr("Waktu makan")),'meal_type',meals,e.type)}
 ${d?("<p class=\"sub\" style=\"margin-top:0\">"+tr("Periksa setiap bahan dan gramnya. Centang tambahan seperti minyak hanya jika belum tercakup.")+"</p>"):`<div class="tabs tabs-4"><button id="manual" class="${e.tab==='manual'?'active':''}">${words('Cari','Search')}</button><button id="presetsTab" class="${e.tab==='presets'?'active':''}">🍽 ${words('Kombo','Combos')}</button><button id="barcodeTab" class="${e.tab==='barcode'?'active':''}">Barcode</button><button id="photoTab" class="${e.tab==='photo'?'active':''}">📷 ${words('Foto','Photo')}</button></div>`}
 ${d&&!e.replacing?`<details class="extra-ingredients"><summary>${tr('Tambah bahan dari katalog')}</summary><div id="entry"></div></details>`:'<div id="entry"></div>'}<div id="cart" ${(e.tab==='photo'||e.tab==='presets')&&!d?'hidden':''}><h3 style="margin:15px 0 4px">${tr("Isi catatan")}</h3><div id="basket"></div><p class="error" role="alert" id="saveerr"></p><button class="btn full" id="save">${tr("Simpan catatan")}</button></div>`);
 if(d){loadSnapshot(e,$('.scan-card'));bindTotalWeight(e,wireBasket)}
 $('[name=meal_type]').onchange=ev=>e.type=ev.target.value;
 if(!d){
  $('#manual').onclick=()=>{stopBarcodeCam();e.tab='manual';show()};
  $('#presetsTab').onclick=()=>{stopBarcodeCam();e.tab='presets';show()};
  $('#barcodeTab').onclick=()=>{e.tab='barcode';show()};
  $('#photoTab').onclick=()=>{stopBarcodeCam();if(scanProvider==='disabled'){notice((tr("Pemindaian foto belum diaktifkan. Gunakan pencatatan manual.")));return}if(e.rows.length&&!window.confirm((tr("Berpindah ke foto akan memulai catatan baru. Lanjutkan?"))))return;e.rows=[];e.tab='photo';show()};
 }
 if(e.tab==='photo'&&!d)photoUI();
 else if(e.tab==='presets'&&!d)presetsUI();
 else if(e.tab==='barcode'&&!d)barcodeUI();
 else{
 $('#entry').innerHTML=`<div id="recent-bar"></div><div id="templates-bar"></div><label class="field">${e.replacing?(tr("Ganti")+" ")+esc(e.replacing.item_name)+(" "+tr("dengan")):d?(tr("Tambah bahan dari katalog")):(tr("Cari bahan atau masakan"))}<input id="query" placeholder="${tr("Misalnya nasi, kangkung, brokoli, atau telur")}" value="${esc(e.query)}" autocomplete="off"></label><button class="ghost voice-button" type="button" id="food-voice" aria-pressed="false">${words('Pilih bahan dengan suara','Choose an ingredient by voice')}</button><small class="fine">${words('Ucapkan “brokoli 100 gram” atau “pilih nomor dua”.','Say “broccoli 100 grams” or “choose number two”.')}</small><p class="voice-status" role="status"></p><div id="results" class="scroll"></div><div class="rowline" style="margin-top:8px"><button class="link" id="custom">＋ ${tr("Makanan pribadi")}</button><button class="link" id="hidden-cat">${words('Pulihkan katalog','Restore catalog')}</button></div>`;
 $('#custom').onclick=customForm;
 $('#hidden-cat').onclick=openHiddenCatalog;
 $('#query').oninput=ev=>{e.query=ev.target.value;e.refQuery=null;e.spokenGrams=null;search()};
 bindVoice($('#food-voice'),$('#entry .voice-status'),speech=>voiceFood(e,speech));
 renderRecentBar();
 loadTemplatesBar();
 const extra=$('.extra-ingredients');
 if(extra)extra.addEventListener('toggle',()=>{if(extra.open)search()});else search();
 }
 if(e.replacing){
  const cancel=document.createElement('button');cancel.type='button';cancel.className='link';cancel.textContent=(tr("Batalkan penggantian"));
  const hint=document.createElement('small');hint.textContent=(tr("Untuk mencari di USDA, gunakan kata Inggris seperti quinoa cooked. Periksa jenis dan olahan sebelum memilih Gunakan."));$('#entry').prepend(hint);
  cancel.onclick=()=>{e.replacing=null;e.query='';show()};$('#entry').append(cancel);
  $('#cart').hidden=true;
 }
 wireBasket();
 $('#save').onclick=async()=>{const rows=e.rows.filter(r=>r.checked),err=$('#saveerr'),btn=$('#save');
 if(!rows.length){err.textContent=(tr("Tambahkan minimal satu makanan."));return}
 if(d&&rows.some(r=>!r.food_id)){err.textContent=(tr("Gunakan Ganti bahan untuk mencocokkan bahan yang dipilih, atau hapus bahan tersebut."));return}
 if(rows.some(r=>!Number.isFinite(r.grams)||r.grams<=0||r.grams>3000)){err.textContent=(tr("Periksa porsi. Berat per item harus lebih dari 0 dan maksimal 3.000 gram."));return}
 btn.disabled=true;
 try{
  const saved=await api(d?`/meals/${d.id}/confirm`:'/meals/manual',d?'PUT':'POST',{request_id:e.request_id,meal_type:e.type,logged_date:e.day,items:rows.map(r=>({food_id:r.food_id||null,candidate:r.candidate??null,cooking_method:r.cooking_method||'',weight_g:r.grams}))});
  recordRecentLocal(rows);
  close();await e.done(saved);notice((tr("Catatan makan tersimpan.")));
 }catch(ex){err.textContent=ex.message}finally{btn.disabled=false}};
}
