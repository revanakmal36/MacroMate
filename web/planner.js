import {confirmAction} from './confirm-actions.js';
import {lang,tr} from './language.js?v=menu-2';
import {api,esc,fmt,meals,nutrientText,select,today} from './core.js?v=menu-2';
import {bindVoice,choiceNumber,words} from './voice.js?v=menu-2';
import {openRecipe} from './log.js?v=gemini-1';

export function plannerScreen(root,profile,onSave){
 if(!profile.biometrics){
  root.innerHTML='<div class="box"><h1>'+words('Menu saya','My menu')+'</h1><a href="#profil">'+words('Lengkapi profil untuk mendapatkan rekomendasi menu.','Complete your profile to get menu suggestions.')+'</a></div>';
  return;
 }
 const labels={lose:tr('Menurunkan berat badan'),maintain:tr('Menjaga berat badan'),gain:tr('Menaikkan berat badan')};
 root.innerHTML=`<section class="planner"><div class="top"><div><h1>${words('Rekomendasi <em>menu.</em>','Meal <em>ideas.</em>')}</h1><p class="sub">${words('Pilih waktu makan atau tanyakan menu dengan bahan yang kamu suka.','Choose a meal or ask for a dish with your favorite ingredients.')}</p></div></div>
 <form class="card planner-form"><div class="pair">${select(tr('Tujuan'),'goal',labels,profile.biometrics.goal_type)}${select(tr('Waktu makan'),'meal',meals,'lunch')}</div>
 <label class="field">${words('Menu apa yang kamu inginkan?','What would you like to eat?')}<input name="question" maxlength="180" placeholder="${words('Misalnya, makan siang dengan tempe','For example, lunch with tempeh')}"></label>
 <div class="actions"><button class="btn" type="submit">${words('Cari menu','Find meals')}</button><button class="ghost voice-button" type="button" id="menu-voice" aria-pressed="false">${words('Gunakan suara','Use voice')}</button></div>
 <p class="fine">${words('Ucapkan nama bahan atau “pilih nomor dua” untuk membuka resep dari daftar.','Say an ingredient or “choose number two” to open a recipe from the list.')}</p><p class="voice-status" role="status"></p></form>
 <details class="card"><summary>${words('Menu saya · tambah manual','My menus · add manually')}</summary>
 <form id="manual-menu" class="planner-form"><label class="field">${words('Nama menu','Menu name')}<input name="title" required maxlength="100"></label>
 <label class="field">${words('Bahan dan porsi (opsional)','Ingredients and portions (optional)')}<textarea name="ingredients" maxlength="2000"></textarea></label>
 <label class="field">${words('Cara membuat (opsional)','Method (optional)')}<textarea name="method" maxlength="3000"></textarea></label>
 <button class="btn">${words('Simpan menu','Save menu')}</button></form><p role="status" id="personal-status"></p><div id="personal-list"></div></details>
 <p id="menu-info" role="status"></p><div id="recipe-list" class="recipe-grid"></div><a class="science-link" href="#sains">${tr('Dasar ilmiah')} ↗</a></section>`;
 const form=root.querySelector('form'),list=root.querySelector('#recipe-list'),info=root.querySelector('#menu-info');
 const personal=root.querySelector('#manual-menu'), saved=root.querySelector('#personal-list'), status=root.querySelector('#personal-status');
 function displayMenus(rows){
  saved.replaceChildren();
  for(const row of rows){
   const details=document.createElement('details'),title=document.createElement('summary');
   title.textContent=row.title;details.append(title);
   for(const value of [row.ingredients,row.method].filter(Boolean)){
    const p=document.createElement('p');p.style.whiteSpace='pre-wrap';p.textContent=value;details.append(p);
   }
   saved.append(details);
  }
 }
 const initial=api('/menu/personal').then(displayMenus).catch(e=>status.textContent=e.message);
 personal.onsubmit=async event=>{
  event.preventDefault();const button=personal.querySelector('button');if(button.disabled)return;
  button.disabled=true;
  try{
   if(!await confirmAction('Tambahkan menu ini ke Menu Saya?','Add this menu to My menus?','Tambahkan','Add'))return;
   await initial;
   const menu=await api('/menu/personal','POST',Object.fromEntries(new FormData(personal)));
   displayMenus([menu]);personal.reset();status.textContent=words('Menu tersimpan.','Menu saved.');
   displayMenus(await api('/menu/personal'));
  }catch(e){status.textContent=e.message}finally{button.disabled=false}
 };
 let recipes=[],selectedMeal='lunch',seq=0;
 function choose(index){
  const card=list.querySelectorAll('details')[index];
  if(!card)return false;
  card.open=true;card.querySelector('summary').focus();card.scrollIntoView({block:'nearest'});return true;
 }
 function recipeLinks(title, id){
  const query = encodeURIComponent(words('resep ', 'recipe ') + title.trim());
  const video = id === 'nasi-ayam'
   ? '<a href="https://www.youtube.com/watch?v=0cDcq1hwjVc">'+words('Video variasi nasi ayam · California WIC','Chicken and rice variation · California WIC')+'</a>' : '';
  return `<p class="actions"><a href="https://www.google.com/search?q=${query}">${words('Cari resep di Google','Find recipes on Google')}</a>
   <a href="https://www.youtube.com/results?search_query=${query}">${words('Cari video di YouTube','Find videos on YouTube')}</a>${video}</p>`;
 }
 function recipeCard(r,index){
  return `<details class="card recipe"><summary><span class="recipe-number">${index+1}</span><span><strong>${esc(r.title)}</strong><small>${fmt(r.totals.calories)} ${tr('kkal')} · ${fmt(r.totals.protein_g,1)} g protein</small></span></summary>
  <div class="recipe-body"><p class="nutrients">${esc(nutrientText(r.totals))}</p>
  <h3>${words('Bahan untuk satu porsi','Ingredients for one serving')}</h3><ul class="recipe-ingredients">${r.ingredients.map(i=>`<li><span>${esc(i.food.name)}</span><strong>${fmt(i.grams)} g</strong></li>`).join('')}</ul>
  <h3>${words('Cara membuat','Method')}</h3><ol>${r.steps.map(s=>'<li>'+esc(s)+'</li>').join('')}</ol>
  ${recipeLinks(r.title,r.id)}
  <button type="button" class="ghost" data-log="${index}">${words('Catat menu untuk hari ini','Log this meal for today')}</button></div></details>`;
 }
 async function search(){
  const attempt=++seq;recipes=[];list.innerHTML='';info.textContent=words('Mencari menu…','Finding meals…');
  const params=new URLSearchParams({q:form.question.value,goal:form.goal.value,meal:form.meal.value,language:lang});
  try{
   const result=await api('/menu/recommendations?'+params);
   if(attempt!==seq||!form.isConnected)return;
   form.goal.value=result.goal;form.meal.value=result.meal;selectedMeal=result.meal;recipes=result.recipes;
   if(!recipes.length){
    info.textContent=result.unknown_terms.length?words('Kata yang belum dikenali: ','Words not recognized: ')+result.unknown_terms.join(', ')+'. '+words('Coba nama bahan seperti ayam, oat, atau tempe.','Try an ingredient such as chicken, oats, or tempeh.'):words('Belum ada resep yang cocok. Coba waktu makan atau bahan lain.','No matching recipes yet. Try another meal time or ingredient.');
    if(form.question.value.trim())list.innerHTML=recipeLinks(form.question.value);
    return;
   }
   info.textContent=words('Target harian ','Daily target ')+fmt(result.target_kcal)+' '+tr('kkal')+' · '+words('Perkiraan alokasi untuk ','Planning share for ')+meals[selectedMeal].toLowerCase()+' '+Math.round(result.share*100)+'%.';
   list.innerHTML=recipes.map(recipeCard).join('');
   list.querySelectorAll('[data-log]').forEach(b=>b.onclick=()=>openRecipe(today(),selectedMeal,onSave,recipes[Number(b.dataset.log)].ingredients));
  }catch(e){if(attempt===seq&&form.isConnected)info.textContent=e.message}
 }
 form.onsubmit=e=>{e.preventDefault();search()};
 form.goal.onchange=form.meal.onchange=()=>{form.question.value='';search()};
 bindVoice(form.querySelector('#menu-voice'),form.querySelector('.voice-status'),async speech=>{
  const n=choiceNumber(speech);
  if(n!==null){if(!choose(n))form.querySelector('.voice-status').textContent=words('Pilih nomor resep yang tampil.','Choose a recipe number shown in the list.');return}
  const clean=speech.replace(/^(pilih|buka|choose|select|open)\s+/i,'').replace(/[.!?]+$/,'').trim();
  const exact=recipes.findIndex(r=>r.title.toLocaleLowerCase()===clean.toLocaleLowerCase());
  if(exact>=0){choose(exact);return}
  form.question.value=clean;await search();if(recipes.length===1)choose(0);
 });
 search();
}
