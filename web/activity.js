// VibeFuel v5.2 — Additive Activity, Weighted Load, Home Workout Builder & Water Log Helpers
// Local persistence only until wearable/backend sync (Health Connect, Strava, WHOOP) is connected.

const ACT_KEY = 'macromate-activities-v1';
const INC_KEY = 'macromate-include-burn-v1';
const WATER_LOG_KEY = 'macromate-water-logs-v1';

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => Math.round(Number(n) || 0).toLocaleString('id-ID');

export function loadAllActivities(){
 try { return JSON.parse(localStorage.getItem(ACT_KEY) || '{}') || {}; }
 catch { return {}; }
}
export function getDayActivities(day){
 const all = loadAllActivities();
 return Array.isArray(all[day]) ? all[day] : [];
}
export function saveDayActivities(day, list){
 const all = loadAllActivities();
 all[day] = list;
 try { localStorage.setItem(ACT_KEY, JSON.stringify(all)); } catch {}
}
export function getDayBurn(day){
 return getDayActivities(day).reduce((sum, a) => sum + (Number(a.kcal) || 0), 0);
}
export function getIncludeBurn(){
 try { return localStorage.getItem(INC_KEY) === '1'; } catch { return false; }
}
export function setIncludeBurn(val){
 try { localStorage.setItem(INC_KEY, val ? '1' : '0'); } catch {}
}

// Local timestamps for Opsi C hydration card (synced visually alongside backend /water calls)
function loadWaterLogs(){
 try { return JSON.parse(localStorage.getItem(WATER_LOG_KEY) || '{}') || {}; }
 catch { return {}; }
}
export function getDayWaterLogs(day){
 const all = loadWaterLogs();
 return Array.isArray(all[day]) ? all[day] : [];
}
export function pushWaterLog(day, ml){
 const all = loadWaterLogs();
 const list = Array.isArray(all[day]) ? all[day] : [];
 const now = new Date();
 const t = String(now.getHours()).padStart(2,'0') + ':' + String(now.getMinutes()).padStart(2,'0');
 list.unshift({t, ml: Number(ml) || 0});
 all[day] = list.slice(0, 12);
 try { localStorage.setItem(WATER_LOG_KEY, JSON.stringify(all)); } catch {}
}
export function popWaterLog(day){
 const all = loadWaterLogs();
 const list = Array.isArray(all[day]) ? all[day] : [];
 if (list.length) list.shift();
 all[day] = list;
 try { localStorage.setItem(WATER_LOG_KEY, JSON.stringify(all)); } catch {}
}

// Micronutrient disclosure HTML (reads real fields from data.consumed, zero fake numbers)
export function microDisclosureHtml(consumed, words){
 const c = consumed || {};
 const rows = [
  {name: words('Gula', 'Sugar'), note: words('Batas maks harian', 'Daily max limit'), val: c.sugar_g, target: 50, unit: 'g', maxLimit: true},
  {name: words('Serat', 'Fiber'), note: words('Kebutuhan harian', 'Daily goal'), val: c.fiber_g, target: 30, unit: 'g'},
  {name: words('Natrium', 'Sodium'), note: words('Batas maks harian', 'Daily max limit'), val: c.sodium_mg, target: 2000, unit: 'mg', maxLimit: true},
  {name: words('Magnesium', 'Magnesium'), note: words('Mineral', 'Mineral'), val: c.magnesium_mg, target: 360, unit: 'mg'},
  {name: words('Kalium', 'Potassium'), note: words('Mineral', 'Mineral'), val: c.potassium_mg, target: 3500, unit: 'mg'},
  {name: words('Kalsium', 'Calcium'), note: words('Mineral', 'Mineral'), val: c.calcium_mg, target: 1000, unit: 'mg'},
  {name: words('Zat Besi', 'Iron'), note: words('Mineral', 'Mineral'), val: c.iron_mg, target: 9, unit: 'mg'},
  {name: words('Vitamin D', 'Vitamin D'), note: words('Vitamin', 'Vitamin'), val: c.vitamin_d_mcg, target: 15, unit: 'mcg'},
  {name: words('Vitamin C', 'Vitamin C'), note: words('Vitamin', 'Vitamin'), val: c.vitamin_c_mg, target: 90, unit: 'mg'},
  {name: words('Vitamin B12', 'Vitamin B12'), note: words('Vitamin', 'Vitamin'), val: c.vitamin_b12_mcg, target: 2.4, unit: 'mcg'},
 ];
 const fiberTxt = c.fiber_g != null ? `${Number(c.fiber_g).toFixed(1).replace('.', ',')} g` : '—';
 const sugarTxt = c.sugar_g != null ? `${Math.round(Number(c.sugar_g))} g` : '—';
 const mgTxt = c.magnesium_mg != null ? `${Math.round(Number(c.magnesium_mg))} mg` : '—';
 const listHtml = rows.map(m => {
  const has = m.val != null && !Number.isNaN(Number(m.val));
  const num = has ? Number(m.val) : 0;
  const pct = has ? Math.round((num / m.target) * 100) : 0;
  let cls = 'low', col = 'var(--brand)';
  if (!has) { cls = 'low'; col = 'var(--line)'; }
  else if (m.maxLimit && pct >= 80) { cls = 'warn'; col = '#d97706'; }
  else if (pct >= 45) { cls = 'ok'; col = 'var(--brand)'; }
  const valStr = has ? (Number.isInteger(num) ? fmt(num) : num.toFixed(1).replace('.', ',')) : '—';
  return `<div class="vf-micro-row">
   <div><span class="vf-micro-name">${esc(m.name)}</span><span class="vf-micro-sub">${esc(m.note)}</span></div>
   <div class="vf-micro-bar"><i style="width:${has ? Math.min(100, pct) : 0}%;background:${col}"></i></div>
   <div class="vf-micro-amt num"><strong>${valStr}</strong> / ${m.target.toLocaleString('id-ID')} ${m.unit}</div>
   <div class="vf-micro-pct num ${cls}">${has ? `${pct}%` : '—'}</div>
  </div>`;
 }).join('');

 return `<div class="vf-micro-disclosure">
  <button type="button" class="vf-micro-trigger" id="vf-micro-toggle" aria-expanded="false">
   <span class="vf-micro-trigger-left">
    <strong>${words('Mikronutrisi & kebutuhan lain', 'Micronutrients & more')}</strong>
    <span class="vf-micro-quick num">${words('Gula', 'Sugar')} ${sugarTxt} · ${words('Serat', 'Fiber')} ${fiberTxt} · Mg ${mgTxt}</span>
   </span>
   <span class="vf-micro-chev" id="vf-micro-chev">
    <span>${words('Lihat detail', 'View details')}</span>
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
   </span>
  </button>
  <div class="vf-micro-panel" id="vf-micro-panel" hidden>
   ${listHtml}
   <p class="fine" style="margin:8px 0 0">${c.micro_estimated
    ? words('Serat dihitung langsung dari catatan makanan; mikronutrisi lain menggabungkan data label produk dan estimasi referensi TKPI/USDA per 100 g.', 'Fiber is summed directly from logged items; other micronutrients combine product labels with TKPI/USDA per-100g references.')
    : words('Nilai mikronutrisi dihitung dari catatan makanan terkonfirmasi hari ini.', 'Micronutrient totals are summed from today’s confirmed meal logs.')}</p>
  </div>
 </div>`;
}

// Mount Opsi C Hydration extra UI (segments + timestamps) + bind micro disclosure + activity toggle
export function hydrationOpsiCHtml(day, water, lastWaterId, words, plusIcon){
 if (!water) return '';
 const target = Number(water.target_ml) || 2050;
 const total = Number(water.consumed_ml) || 0;
 const pct = Math.min(100, Number(water.percent) || Math.round((total / target) * 100));
 const rem = Math.max(0, target - total);
 const cupSize = target / 8;
 let cups = '';
 for (let i = 0; i < 8; i++){
  const fill = Math.max(0, Math.min(100, ((total - i * cupSize) / cupSize) * 100));
  cups += `<div class="vf-cup"><i style="width:${fill.toFixed(0)}%"></i></div>`;
 }
 const filled = Math.min(8, Math.floor(total / cupSize));
 const logs = getDayWaterLogs(day);
 const logHtml = logs.length
  ? logs.slice(0, 3).map(l => `<div class="vf-hy-log-row num"><span>${esc(l.t)}</span><strong>+${fmt(l.ml)} ml</strong></div>`).join('')
  : `<div class="vf-hy-log-row"><span>${words('Belum ada catatan waktu minum.', 'No timestamped logs yet.')}</span></div>`;

 return `<section class="card water-panel vf-hydration-card">
  <div>
   <p class="card-kicker">${words('Hidrasi harian', 'Daily hydration')}</p>
   <div class="vf-hy-val num">${fmt(total)} <small>/ ${fmt(target)} ml</small></div>
   <div class="fine num" style="margin-top:2px">${rem > 0 ? words(`Sisa ${fmt(rem)} ml untuk capai target`, `${fmt(rem)} ml left to goal`) : words('Target hidrasi hari ini tercapai', 'Daily hydration goal reached')}</div>
   <div style="margin-top:12px">
    <div class="vf-cups" aria-hidden="true">${cups}</div>
    <div class="vf-cup-meta num"><span>${words(`${filled} dari 8 gelas (~${Math.round(cupSize)} ml)`, `${filled} of 8 cups (~${Math.round(cupSize)} ml)`)}</span><span>${pct}%</span></div>
   </div>
  </div>
  <div style="margin-top:12px">
   <div class="vf-hy-log">
    <div class="vf-hy-log-title">${words('Catatan terakhir', 'Recent intake')}</div>
    ${logHtml}
   </div>
   <div class="vf-hy-actions">
    <button class="ghost vf-hy-primary" type="button" data-water="250">+250 ml</button>
    <button class="ghost" type="button" data-water="500">+500 ml</button>
    <button class="ghost" type="button" data-water="600">+600 ml</button>
    ${lastWaterId ? `<button class="ghost vf-hy-undo" type="button" id="water-undo">${words('Batal', 'Undo')}</button>` : ''}
   </div>
  </div>
 </section>`;
}

export function journalActivitySummaryHtml(day, words){
 const list = getDayActivities(day);
 const burn = getDayBurn(day);
 const inc = getIncludeBurn();
 return `<section class="card vf-act-summary">
  <div>
   <div class="rowline" style="align-items:flex-start;margin-bottom:6px">
    <div>
     <p class="card-kicker">${words('Ringkasan aktivitas', 'Activity summary')}</p>
     <h3 style="margin:3px 0 0">${words('Pembakaran hari ini', 'Burned today')}</h3>
    </div>
    <div class="vf-burn-num num">${fmt(burn)} <span>${words('kkal', 'kcal')}</span></div>
   </div>
   <p class="fine" style="margin:0 0 10px">${list.length
    ? words(`${list.length} sesi tercatat hari ini. Sensor langkah HP belum terhubung.`, `${list.length} session(s) logged today. Phone step sensor not connected.`)
    : words('Belum ada aktivitas dicatat hari ini. Sensor langkah HP belum terhubung.', 'No activities logged today. Phone step sensor not connected.')}</p>
  </div>
  <div>
   <div class="vf-switch-row">
    <div>
     <strong>${words('Tambahkan ke target makan', 'Add to daily food budget')}</strong>
     <span class="fine">${words('Kalori aktivitas menambah sisa kalori harian.', 'Burned calories add to remaining daily kcal.')}</span>
    </div>
    <label class="vf-switch">
     <input type="checkbox" id="vf-include-burn" ${inc ? 'checked' : ''}>
     <span class="vf-slider"></span>
    </label>
   </div>
   <a href="#olahraga" class="ghost vf-act-cta">${words('Catat aktivitas & workout di Olahraga →', 'Log activity & workout in Workouts →')}</a>
  </div>
 </section>`;
}

export function bindMicroDisclosure(root, words){
 const btn = root.querySelector('#vf-micro-toggle');
 const panel = root.querySelector('#vf-micro-panel');
 const chev = root.querySelector('#vf-micro-chev');
 if (!btn || !panel || !chev) return;
 btn.onclick = () => {
  const open = panel.hidden;
  panel.hidden = !open;
  btn.setAttribute('aria-expanded', String(open));
  chev.classList.toggle('open', open);
  const label = chev.querySelector('span');
  if (label) label.textContent = open ? words('Sembunyikan', 'Hide details') : words('Lihat detail', 'View details');
 };
}

// Mount full Activity + Weighted Load + Home Workout Builder inside Olahraga tab
export function olahragaActivityHtml(day, words){
 return `<div class="vf-olahraga-add">
  <div class="vf-step-notice">
   <div>
    <strong>${words('Langkah harian: Belum terhubung', 'Daily steps: Not connected')}</strong>
    <div class="fine">${words('Sinkronisasi otomatis ke Health Connect, Apple Health, Strava, dan WHOOP akan hadir di pembaruan berikutnya.', 'Automatic sync with Health Connect, Apple Health, Strava, and WHOOP will arrive in a future update.')}</div>
   </div>
   <span class="fine num" style="font-weight:600">0 ${words('langkah', 'steps')}</span>
  </div>
  <div class="vf-olahraga-grid">
   <section class="card">
    <div class="section-head">
     <h2>${words('Catat aktivitas & workout', 'Log activity & workout')}</h2>
     <span class="fine">${words('Manual', 'Manual')}</span>
    </div>
    <form id="vf-act-form" class="vf-form-grid">
     <label class="field">${words('Jenis aktivitas', 'Activity type')}
      <select id="vf-act-type">
       <option value="Home workout|6.0">${words('Home workout (isi gerakan sendiri)', 'Home workout (custom moves)')}</option>
       <option value="Latihan beban|5.5">${words('Latihan beban / Gym', 'Weight training / Gym')}</option>
       <option value="Lari|9.5">${words('Lari', 'Running')}</option>
       <option value="Jalan cepat|4.5">${words('Jalan cepat', 'Brisk walking')}</option>
       <option value="Bersepeda|7.5">${words('Bersepeda', 'Cycling')}</option>
       <option value="Futsal / Basket|8.0">${words('Futsal / Basket', 'Futsal / Basketball')}</option>
       <option value="Renang|8.5">${words('Renang', 'Swimming')}</option>
       <option value="Lainnya|5.0">${words('Aktivitas lainnya', 'Other activity')}</option>
      </select>
     </label>
     <label class="field">${words('Durasi (menit)', 'Duration (min)')}
      <input id="vf-act-dur" type="number" min="5" max="300" value="40" required>
     </label>
     <label class="field">${words('Intensitas', 'Intensity')}
      <select id="vf-act-int">
       <option value="0.85">${words('Ringan', 'Light')}</option>
       <option value="1" selected>${words('Sedang', 'Moderate')}</option>
       <option value="1.2">${words('Berat', 'Vigorous')}</option>
      </select>
     </label>
     <label class="field">${words('Tambahan beban (kg, opsional)', 'Added weight (kg, optional)')}
      <input id="vf-act-load" type="number" min="0" max="300" step="0.5" placeholder="${words('Mis. 10 (rompi / dumbbell)', 'E.g. 10 (vest / dumbbell)')}">
     </label>
     <label class="field vf-full">${words('Detail aktivitas / catatan (opsional)', 'Activity details / notes (optional)')}
      <textarea id="vf-act-detail" rows="2" placeholder="${words('Contoh: rute 4 km, jeda istirahat 60 detik, variasi gerakan', 'Example: 4 km route, 60s rest, exercise notes')}"></textarea>
     </label>
     <div class="vf-hw-box vf-full" id="vf-hw-builder">
      <div class="rowline" style="margin-bottom:8px">
       <strong style="font-size:.85rem">${words('Daftar gerakan Home Workout', 'Home Workout exercises')}</strong>
       <span class="fine num" id="vf-hw-count">0 ${words('gerakan', 'moves')}</span>
      </div>
      <div class="vf-hw-add-row">
       <label class="field vf-hw-name">${words('Nama gerakan', 'Exercise name')}<input id="vf-hw-move" type="text" placeholder="${words('Push-up, Squat, Plank', 'Push-up, Squat, Plank')}"></label>
       <label class="field">${words('Set', 'Sets')}<input id="vf-hw-sets" type="number" min="1" max="20" value="3"></label>
       <label class="field">${words('Rep / Waktu', 'Reps / Time')}<input id="vf-hw-reps" type="text" placeholder="12 rep"></label>
       <label class="field">${words('Beban (kg)', 'Load (kg)')}<input id="vf-hw-weight" type="number" min="0" max="200" step="0.5" placeholder="0"></label>
       <button type="button" class="ghost" id="vf-hw-add">${words('+ Gerakan', '+ Move')}</button>
      </div>
      <div class="vf-hw-list" id="vf-hw-list"></div>
     </div>
     <div class="vf-full rowline" style="flex-wrap:wrap;gap:10px;margin-top:4px">
      <span class="fine">${words('Estimasi pembakaran:', 'Estimated burn:')} <strong class="num" id="vf-est-kcal" style="color:var(--burn,#ea580c)">240 ${words('kkal', 'kcal')}</strong></span>
      <button type="submit" class="btn">${words('Simpan ke riwayat', 'Save session')}</button>
     </div>
    </form>
   </section>
   <section class="card">
    <div class="section-head">
     <h2>${words('Riwayat aktivitas hari ini', "Today's activity log")}</h2>
     <span class="fine num" id="vf-act-count">0 ${words('sesi', 'sessions')}</span>
    </div>
    <div id="vf-act-history"></div>
   </section>
  </div>
 </div>`;
}

export function bindOlahragaActivity(root, day, words){
 const form = root.querySelector('#vf-act-form');
 if (!form) return;
 const typeEl = root.querySelector('#vf-act-type');
 const durEl = root.querySelector('#vf-act-dur');
 const intEl = root.querySelector('#vf-act-int');
 const loadEl = root.querySelector('#vf-act-load');
 const detailEl = root.querySelector('#vf-act-detail');
 const hwBox = root.querySelector('#vf-hw-builder');
 const hwList = root.querySelector('#vf-hw-list');
 const hwCount = root.querySelector('#vf-hw-count');
 const estEl = root.querySelector('#vf-est-kcal');
 const histEl = root.querySelector('#vf-act-history');
 const countEl = root.querySelector('#vf-act-count');
 let draftMoves = [];

 const calcEst = () => {
  const [, rateStr] = typeEl.value.split('|');
  const rate = parseFloat(rateStr) || 5;
  const dur = Math.max(5, parseInt(durEl.value, 10) || 30);
  const mult = parseFloat(intEl.value) || 1;
  const load = Math.max(0, parseFloat(loadEl.value) || 0);
  const lf = load > 0 ? Math.min(1.35, 1 + load * 0.012) : 1;
  return Math.round(dur * rate * mult * lf);
 };
 const updateEst = () => {
  estEl.textContent = `${fmt(calcEst())} ${words('kkal', 'kcal')}`;
  hwBox.hidden = !typeEl.value.startsWith('Home workout');
 };
 const renderMoves = () => {
  hwCount.textContent = `${draftMoves.length} ${words('gerakan', 'moves')}`;
  if (!draftMoves.length) {
   hwList.innerHTML = `<div class="fine">${words('Belum ada gerakan ditambahkan.', 'No exercises added yet.')}</div>`;
   return;
  }
  hwList.innerHTML = draftMoves.map((m, i) => `<div class="vf-hw-item">
   <div><strong>${esc(m.name)}</strong><div class="fine num">${m.sets} set × ${esc(m.reps)}${m.weight > 0 ? ` · +${m.weight} kg` : ''}</div></div>
   <button type="button" class="vf-rm-btn" data-rm-move="${i}" aria-label="${words('Hapus', 'Remove')}">&times;</button>
  </div>`).join('');
  hwList.querySelectorAll('[data-rm-move]').forEach(b => b.onclick = () => {
   draftMoves.splice(Number(b.dataset.rmMove), 1);
   renderMoves();
  });
 };
 const renderHistory = () => {
  const list = getDayActivities(day);
  countEl.textContent = `${list.length} ${words('sesi', 'sessions')}`;
  if (!list.length) {
   histEl.innerHTML = `<p class="fine">${words('Belum ada sesi aktivitas dicatat hari ini.', 'No activity sessions logged today.')}</p>`;
   return;
  }
  histEl.innerHTML = list.map((a, idx) => `<div class="vf-act-item">
   <div class="rowline" style="align-items:flex-start;gap:10px">
    <div>
     <div style="font-weight:700;font-size:.88rem">${esc(a.type)} <span class="vf-src-chip">Manual</span></div>
     <div class="fine num">${a.dur} ${words('menit', 'min')} · ${esc(a.intensityLabel)}${a.load > 0 ? ` · +${a.load} kg` : ''}</div>
    </div>
    <div style="display:flex;align-items:center;gap:8px">
     <strong class="num" style="color:var(--burn,#ea580c);white-space:nowrap">−${fmt(a.kcal)} ${words('kkal', 'kcal')}</strong>
     <button type="button" class="vf-rm-btn" data-rm-act="${idx}" aria-label="${words('Hapus', 'Delete')}">&times;</button>
    </div>
   </div>
   ${a.detail ? `<p class="fine" style="margin:5px 0 0">${esc(a.detail)}</p>` : ''}
   ${a.moves?.length ? `<div class="vf-act-moves">${a.moves.map(m => `<div><span>${esc(m.name)}</span><span class="num fine">${m.sets}×${esc(m.reps)}${m.weight > 0 ? ` (+${m.weight} kg)` : ''}</span></div>`).join('')}</div>` : ''}
  </div>`).join('');
  histEl.querySelectorAll('[data-rm-act]').forEach(b => b.onclick = () => {
   const next = getDayActivities(day);
   next.splice(Number(b.dataset.rmAct), 1);
   saveDayActivities(day, next);
   renderHistory();
  });
 };

 [typeEl, durEl, intEl, loadEl].forEach(el => {
  el.addEventListener('input', updateEst);
  el.addEventListener('change', updateEst);
 });
 root.querySelector('#vf-hw-add').onclick = () => {
  const nameEl = root.querySelector('#vf-hw-move');
  const name = nameEl.value.trim();
  if (!name) { nameEl.focus(); return; }
  const sets = Math.max(1, parseInt(root.querySelector('#vf-hw-sets').value, 10) || 3);
  const reps = root.querySelector('#vf-hw-reps').value.trim() || '12 rep';
  const weight = Math.max(0, parseFloat(root.querySelector('#vf-hw-weight').value) || 0);
  draftMoves.push({name, sets, reps, weight});
  nameEl.value = '';
  root.querySelector('#vf-hw-reps').value = '';
  root.querySelector('#vf-hw-weight').value = '';
  renderMoves();
 };
 form.onsubmit = e => {
  e.preventDefault();
  const [rawType] = typeEl.value.split('|');
  const dur = Math.max(5, parseInt(durEl.value, 10) || 30);
  const intensityLabel = intEl.options[intEl.selectedIndex].text;
  const load = Math.max(0, parseFloat(loadEl.value) || 0);
  const detail = detailEl.value.trim();
  const kcal = calcEst();
  const list = getDayActivities(day);
  list.unshift({
   type: rawType,
   dur,
   intensityLabel,
   load,
   detail,
   kcal,
   moves: rawType === 'Home workout' ? [...draftMoves] : [],
  });
  saveDayActivities(day, list);
  draftMoves = [];
  detailEl.value = '';
  loadEl.value = '';
  renderMoves();
  renderHistory();
 };

 updateEst();
 renderMoves();
 renderHistory();
}
