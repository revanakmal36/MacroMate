import {confirmAction} from './confirm-actions.js';
import {api,fmt,today} from './core.js?v=menu-2';
import {locale} from './language.js?v=menu-2';
import {words} from './voice.js?v=menu-2';

export async function weightCard(box){
 const w=words;
 box.innerHTML='<h2></h2><p role="status"></p><dl class="weight-stats"></dl><div class="weight-chart"></div><details><summary></summary><form></form></details>';
 box.querySelector('h2').textContent=w('Perkembangan berat badan','Weight progress');
 box.querySelector('summary').textContent=w('Catat berat dan target','Log weight and target');
 const status=box.querySelector('p'),form=box.querySelector('form');
 form.innerHTML=`<label>${w('Tanggal timbang','Weigh-in date')}<input name="day" type="date" required max="${today()}" value="${today()}"></label>
 <label>${w('Hasil timbang (kg)','Weight (kg)')}<input name="kg" type="number" min="0.1" max="500" step="0.1" required></label>
 <label>${w('Target (kg)','Goal (kg)')}<input name="target" type="number" min="0.1" max="500" step="0.1" required></label>
 <button class="btn">${w('Simpan','Save')}</button>`;
 async function draw(){
  const {rows,target}=await api('/weight');
  if(!rows.length){status.textContent=w('Catat hasil timbang pertama untuk memulai grafik.','Log your first weigh-in to start your chart.');return}
  form.elements.target.value=target;
  const start=rows[0].kg,last=rows.at(-1).kg,range=target-start;
  const percent=range?Math.round(100*Math.max(0,Math.min(1,(last-start)/range))):null;
  status.textContent='';
  const metrics=[
    [w('Awal','Start'),fmt(start,1)+' kg'],
    [w('Terakhir','Latest'),fmt(last,1)+' kg'],
    [w('Target','Goal'),fmt(target,1)+' kg']
  ];
  const stats=box.querySelector('.weight-stats');
  stats.replaceChildren();
  for(const [label,value] of metrics){
    const group=document.createElement('div');
    const term=document.createElement('dt');
    const amount=document.createElement('dd');
    term.textContent=label;
    amount.textContent=value;
    group.append(term,amount);
    stats.append(group);
  }
  const dates=new Intl.DateTimeFormat(locale,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const dateLabel=day=>dates.format(new Date(day+'T12:00:00Z'));
  const firstDay=rows[0].day,lastDay=rows.at(-1).day;
  const period=firstDay===lastDay ? dateLabel(firstDay) :
    dateLabel(firstDay)+w(' sampai ',' to ')+dateLabel(lastDay);
  const vals=rows.map(r=>r.kg),min=vals.reduce((a,b)=>Math.min(a,b),target)-1,max=vals.reduce((a,b)=>Math.max(a,b),target)+1;
  const begin=Date.parse(rows[0].day),end=Date.parse(rows.at(-1).day);
  const y=v=>94-82*(v-min)/(max-min),x=d=>begin===end ? 150 : 10+280*(Date.parse(d)-begin)/(end-begin);
  const points=rows.map(r=>x(r.day)+','+y(r.kg)).join(' ');
  box.querySelector('.weight-chart').innerHTML=`<svg viewBox="0 0 300 105" role="img" aria-label="${w('Grafik hasil timbang, garis putus-putus adalah target','Weight history, dashed line indicates goal')}"><path d="M10 ${y(target)}h280" stroke="#718347" stroke-dasharray="4 4"/><polyline points="${points}" fill="none" stroke="#234635" stroke-width="2"/><circle cx="${x(rows.at(-1).day)}" cy="${y(last)}" r="3" fill="#234635"/></svg><div class="weight-caption"><small>${period}</small>${percent===null?'':'<strong>'+percent+'% '+w('menuju target','of goal')+'</strong>'}</div>`;
 }
 form.onsubmit=async e=>{
  e.preventDefault();const button=form.querySelector('button');button.disabled=true;
  try{if(!await confirmAction('Simpan hasil timbang dan target berat badan?','Save this weigh-in and weight goal?','Simpan','Save'))return;await api('/weight','PUT',{day:form.elements.day.value,kg:Number(form.elements.kg.value),target:Number(form.elements.target.value)});await draw();box.querySelector('details').open=false}
  catch(err){status.textContent=err.message}finally{button.disabled=false}
 };
 try{await draw()}catch(err){status.textContent=err.message}
}
