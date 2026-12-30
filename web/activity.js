// VibeFuel v5.4 — Cloud-Synced Activity Logs (Neon PG), Wearable Readouts, StrideLab Bridge & Hydration Opsi C

const ACT_KEY = 'macromate-activities-v1';
const WEAR_KEY = 'macromate-wearable-v1';
const INC_KEY = 'macromate-include-burn-v1';
const WATER_LOG_KEY = 'macromate-water-logs-v1';
const MIGRATED_KEY = 'macromate-act-migrated-v54';
const HEALTH_LINKED_KEY = 'macromate-health-linked-v1';
const HEALTH_LAST_SYNC_KEY = 'macromate-health-last-sync-v1';
let _healthReqSeq = 0;

function callNativeHealth(action, payload = {}, timeoutMs = 15000){
 return new Promise(resolve => {
  if (!window.ReactNativeWebView) { resolve({ok: false, available: false, reason: 'web'}); return; }
  const reqId = ++_healthReqSeq;
  const evName = action === 'health-status' ? 'vibefuel-health-status' : 'vibefuel-health-sync';
  let done = false;
  const finish = (detail) => {
   if (done) return;
   done = true;
   window.removeEventListener(evName, onEv);
   clearTimeout(timer);
   resolve(detail || {ok: false, reason: 'empty'});
  };
  const onEv = (e) => {
   if (e?.detail?.request !== reqId) return;
   finish(e.detail);
  };
  const timer = setTimeout(() => finish({ok: false, reason: 'timeout'}), timeoutMs);
  window.addEventListener(evName, onEv);
  try {
   window.ReactNativeWebView.postMessage(JSON.stringify({action, request: reqId, ...payload}));
  } catch {
   finish({ok: false, reason: 'post_failed'});
  }
 });
}

export async function syncNativeHealth(apiFn, day, {requestPermissions = true, language = 'id'} = {}){
 if (!window.ReactNativeWebView || !apiFn) return {ok: false, reason: 'web'};
 const nativeRes = await callNativeHealth('health-sync', {date: day, requestPermissions, language}, requestPermissions ? 30000 : 12000);
 if (!nativeRes?.ok) return nativeRes || {ok: false, reason: 'failed'};
 const body = {
  source: nativeRes.source || 'health_connect',
  logged_date: nativeRes.logged_date || day,
  steps: nativeRes.steps ?? null,
  active_kcal: nativeRes.active_kcal ?? null,
  sleep_hours: nativeRes.sleep_hours ?? null,
  resting_hr: nativeRes.resting_hr ?? null,
  hrv_ms: nativeRes.hrv_ms ?? null,
  workouts: Array.isArray(nativeRes.workouts) ? nativeRes.workouts : [],
 };
 const res = await apiFn('/activities/sync-health', 'POST', body);
 if (res?.date) hydrateActivityFromBundle(res.date, res);
 try {
  localStorage.setItem(HEALTH_LINKED_KEY, '1');
  localStorage.setItem(HEALTH_LAST_SYNC_KEY, String(Date.now()));
 } catch {}
 return {ok: true, native: nativeRes, res};
}

export async function autoSyncNativeHealth(apiFn, day){
 try {
  if (!window.ReactNativeWebView || !apiFn) return false;
  if (localStorage.getItem(HEALTH_LINKED_KEY) !== '1') return false;
  const last = Number(localStorage.getItem(HEALTH_LAST_SYNC_KEY) || 0);
  if (Date.now() - last < 10 * 60 * 1000) return false;
  const out = await syncNativeHealth(apiFn, day, {requestPermissions: false});
  return Boolean(out?.ok);
 } catch {
  return false;
 }
}
const STRIDELAB_URL = 'https://strava-opal.vercel.app/';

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
 all[day] = Array.isArray(list) ? list : [];
 try { localStorage.setItem(ACT_KEY, JSON.stringify(all)); } catch {}
}
export function getDayWearable(day){
 try {
  const all = JSON.parse(localStorage.getItem(WEAR_KEY) || '{}') || {};
  return all[day] || null;
 } catch { return null; }
}
export function saveDayWearable(day, wearable){
 try {
  const all = JSON.parse(localStorage.getItem(WEAR_KEY) || '{}') || {};
  all[day] = wearable || null;
  localStorage.setItem(WEAR_KEY, JSON.stringify(all));
 } catch {}
}
export function hydrateActivityFromBundle(day, bundleAct){
 if (!bundleAct || typeof bundleAct !== 'object') return;
 if (Array.isArray(bundleAct.items)) saveDayActivities(day, bundleAct.items);
 if ('wearable' in bundleAct) saveDayWearable(day, bundleAct.wearable || null);
}
export function getDayBurn(day, bundleAct){
 if (bundleAct && typeof bundleAct.total_kcal === 'number') return Math.round(bundleAct.total_kcal);
 return getDayActivities(day).reduce((sum, a) => sum + (Number(a.kcal) || 0), 0);
}
export function getIncludeBurn(){
 try { return localStorage.getItem(INC_KEY) === '1'; } catch { return false; }
}
export function setIncludeBurn(val){
 try { localStorage.setItem(INC_KEY, val ? '1' : '0'); } catch {}
}

// One-time background migration of legacy localStorage activities to Neon PostgreSQL
export async function migrateLocalActivitiesOnce(apiFn){
 try {
  if (localStorage.getItem(MIGRATED_KEY) === '1') return;
  const all = loadAllActivities();
  const hasAny = Object.values(all).some(arr => Array.isArray(arr) && arr.length > 0);
  if (!hasAny) {
   localStorage.setItem(MIGRATED_KEY, '1');
   return;
  }
  await apiFn('/activities/sync-local', 'POST', {days: all});
  localStorage.setItem(MIGRATED_KEY, '1');
 } catch {}
}

// Decode StrideLab URL Bridge payload (#olahraga?stridelab=...) and import to Neon PostgreSQL
export async function checkStrideLabBridge(apiFn, noticeFn, words){
 const hash = location.hash || '';
 const qIdx = hash.indexOf('?');
 const qs = qIdx >= 0 ? hash.slice(qIdx + 1) : (location.search ? location.search.slice(1) : '');
 if (!qs) return null;
 const params = new URLSearchParams(qs);
 const raw = params.get('stridelab');
 if (!raw || raw.length > 32768) return null;
 try {
  let decoded = '';
  try {
   const b64 = raw.replace(/-/g, '+').replace(/_/g, '/');
   const bin = atob(b64);
   const bytes = Uint8Array.from(bin, c => c.charCodeAt(0));
   decoded = new TextDecoder().decode(bytes);
  } catch {
   decoded = decodeURIComponent(raw);
  }
  const parsed = JSON.parse(decoded);
  const res = await apiFn('/activities/import-stridelab', 'POST', {payload: parsed});
  if (res?.date) hydrateActivityFromBundle(res.date, res);
  if (qIdx >= 0) history.replaceState(null, '', location.pathname + hash.slice(0, qIdx));
  else history.replaceState(null, '', location.pathname + '#olahraga');
  noticeFn?.(words('Sesi StrideLab berhasil disinkronkan ke VibeFuel.', 'StrideLab session synced to VibeFuel.'));
  return res;
 } catch (e) {
  noticeFn?.(e?.message || words('Gagal membaca data dari tautan StrideLab.', 'Could not read StrideLab bridge data.'));
  return null;
 }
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

function sourceLabel(src, words){
 const s = String(src || 'manual').toLowerCase();
 if (s === 'strava') return 'Strava';
 if (s === 'whoop') return 'WHOOP';
 if (s === 'smartwatch') return 'Smartwatch';
 if (s === 'stridelab') return 'StrideLab';
 if (s === 'health_connect') return 'Health Connect';
 if (s === 'apple_health') return 'Apple Health';
 if (s === 'gpx') return 'GPX';
 if (s === 'tcx') return 'TCX';
 return words('Manual', 'Manual');
}

function wearableReadout(wearable, words){
 if (!wearable) return '';
 const parts = [];
 if (wearable.steps != null) parts.push(`${fmt(wearable.steps)} ${words('langkah', 'steps')}`);
 if (wearable.recovery_pct != null) parts.push(`Recovery ${Math.round(wearable.recovery_pct)}%`);
 if (wearable.strain != null) parts.push(`Strain ${Number(wearable.strain).toFixed(1).replace('.', ',')}`);
 if (wearable.hrv_ms != null) parts.push(`HRV ${Math.round(wearable.hrv_ms)} ms`);
 if (wearable.sleep_pct != null) parts.push(`${words('Tidur', 'Sleep')} ${Math.round(wearable.sleep_pct)}%`);
 else if (wearable.sleep_hours != null) parts.push(`${words('Tidur', 'Sleep')} ${Number(wearable.sleep_hours).toFixed(1).replace('.', ',')} ${words('jam', 'h')}`);
 if (wearable.resting_hr != null) parts.push(`RHR ${Math.round(wearable.resting_hr)} bpm`);
 return parts.join(' · ');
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

// Mount Opsi C Hydration extra UI (segments + timestamps)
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

export function journalActivitySummaryHtml(day, words, bundleAct){
 const list = Array.isArray(bundleAct?.items) ? bundleAct.items : getDayActivities(day);
 const burn = getDayBurn(day, bundleAct);
 const wearable = bundleAct?.wearable ?? getDayWearable(day);
 const wText = wearableReadout(wearable, words);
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
   <p class="fine" style="margin:0 0 ${wText ? '6px' : '10px'}">${list.length
    ? words(`${list.length} sesi tercatat (tersinkron ke akun).`, `${list.length} session(s) logged (cloud-synced).`)
    : words('Belum ada aktivitas dicatat hari ini. Impor dari StrideLab atau catat manual.', 'No activities logged today. Import from StrideLab or log manually.')}</p>
   ${wText ? `<p class="fine num" style="margin:0 0 10px;color:var(--brand);font-weight:600">${esc(wText)}</p>` : ''}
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
   <a href="#olahraga" class="ghost vf-act-cta">${words('Catat aktivitas & StrideLab di Olahraga →', 'Log activity & StrideLab in Workouts →')}</a>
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

// Mount full Activity + StrideLab Bridge + Home Workout Builder inside Olahraga tab
export function olahragaActivityHtml(day, words){
 const wearable = getDayWearable(day);
 const wText = wearableReadout(wearable, words);
 return `<div class="vf-olahraga-add">
  <div class="vf-step-notice vf-bridge-bar">
   <div style="min-width:0">
    <strong>${words('Sinkronisasi StrideLab & Perangkat', 'StrideLab & Device Sync')}</strong>
    <div class="fine" id="vf-wearable-line">${wText
     ? esc(wText)
     : words('Impor sesi Strava, WHOOP, atau Smartwatch dari StrideLab langsung ke jurnal cloud VibeFuel.', 'Import Strava, WHOOP, or Smartwatch sessions from StrideLab straight into your VibeFuel cloud log.')}</div>
   </div>
   <div class="vf-bridge-actions">
    <span id="vf-health-slot" style="display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap"></span>
    <span id="vf-strava-slot" style="display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap"></span>
    <button type="button" class="btn" id="vf-sl-toggle" style="padding:8px 13px;font-size:.82rem">${words('Impor GPX / TCX / JSON', 'Import GPX / TCX / JSON')}</button>
    <a class="ghost" href="${STRIDELAB_URL}" target="_blank" rel="noopener noreferrer" style="padding:8px 12px;font-size:.82rem;text-decoration:none">${words('Buka StrideLab ↗', 'Open StrideLab ↗')}</a>
   </div>
  </div>
  <section class="card vf-sl-drawer" id="vf-sl-drawer" hidden>
   <div class="rowline" style="margin-bottom:8px">
    <div>
     <p class="card-kicker">Gratis · File .GPX / .TCX &amp; StrideLab JSON</p>
     <h3 style="margin:2px 0 0">${words('Unggah file .GPX / .TCX atau tempel JSON StrideLab', 'Upload .GPX / .TCX file or paste StrideLab JSON')}</h3>
    </div>
    <button type="button" class="ghost" id="vf-sl-close">${words('Tutup', 'Close')}</button>
   </div>
   <p class="fine" style="margin:0 0 8px">${words('Unggah file .GPX / .TCX hasil ekspor gratis dari Strava, Garmin, atau smartwatch, atau tempel JSON dari StrideLab (“Salin Data JSON”).', 'Upload a free .GPX / .TCX export from Strava, Garmin, or your smartwatch, or paste JSON from StrideLab (“Salin Data JSON”).')}</p>
   <textarea id="vf-sl-json" rows="4" class="vf-sl-textarea" placeholder='{"source":"strava","name":"Outdoor Run","distance_km":5.2,"active_kcal":348,"moving_time":"40:46"}'></textarea>
   <div class="rowline" style="margin-top:10px;flex-wrap:wrap;gap:8px">
    <label class="ghost" style="cursor:pointer;padding:8px 12px;font-size:.82rem">
     ${words('Pilih file .GPX / .TCX / .JSON', 'Choose .GPX / .TCX / .JSON')}
     <input type="file" id="vf-sl-file" accept=".gpx,.tcx,.json,application/gpx+xml,application/xml,text/xml,application/json" hidden>
    </label>
    <div style="display:flex;align-items:center;gap:8px">
     <span class="fine" id="vf-sl-status" role="status"></span>
     <button type="button" class="btn" id="vf-sl-import">${words('Impor ke Riwayat', 'Import to Log')}</button>
    </div>
   </div>
  </section>
  <div class="vf-olahraga-grid">
   <section class="card">
    <div class="section-head">
     <h2>${words('Catat aktivitas & workout', 'Log activity & workout')}</h2>
     <span class="fine">${words('Tersinkron cloud', 'Cloud synced')}</span>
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
      <button type="submit" class="btn" id="vf-act-submit">${words('Simpan ke riwayat', 'Save session')}</button>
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

export function bindOlahragaActivity(root, day, words, apiFn, noticeFn){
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
 const wearLine = root.querySelector('#vf-wearable-line');
 const slToggle = root.querySelector('#vf-sl-toggle');
 const slDrawer = root.querySelector('#vf-sl-drawer');
 const slClose = root.querySelector('#vf-sl-close');
 const slJson = root.querySelector('#vf-sl-json');
 const slFile = root.querySelector('#vf-sl-file');
 const slImport = root.querySelector('#vf-sl-import');
 const slStatus = root.querySelector('#vf-sl-status');
 const submitBtn = root.querySelector('#vf-act-submit');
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
 const renderWearable = () => {
  if (!wearLine) return;
  const txt = wearableReadout(getDayWearable(day), words);
  if (txt) {
   wearLine.textContent = txt;
   wearLine.style.color = 'var(--brand)';
   wearLine.style.fontWeight = '600';
  }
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
     <div style="font-weight:700;font-size:.88rem">${esc(a.type)} <span class="vf-src-chip">${esc(sourceLabel(a.source, words))}</span></div>
     <div class="fine num">${a.dur} ${words('menit', 'min')} · ${esc(a.intensityLabel || 'Sedang')}${a.distance_km ? ` · ${a.distance_km} km` : ''}${a.load > 0 ? ` · +${a.load} kg` : ''}</div>
    </div>
    <div style="display:flex;align-items:center;gap:8px">
     <strong class="num" style="color:var(--burn,#ea580c);white-space:nowrap">−${fmt(a.kcal)} ${words('kkal', 'kcal')}</strong>
     <button type="button" class="vf-rm-btn" data-rm-act="${idx}" data-act-id="${esc(a.id || '')}" aria-label="${words('Hapus', 'Delete')}">&times;</button>
    </div>
   </div>
   ${a.detail ? `<p class="fine" style="margin:5px 0 0">${esc(a.detail)}</p>` : ''}
   ${a.moves?.length ? `<div class="vf-act-moves">${a.moves.map(m => `<div><span>${esc(m.name)}</span><span class="num fine">${m.sets}×${esc(m.reps)}${m.weight > 0 ? ` (+${m.weight} kg)` : ''}</span></div>`).join('')}</div>` : ''}
  </div>`).join('');
  histEl.querySelectorAll('[data-rm-act]').forEach(b => b.onclick = async () => {
   const actId = b.dataset.actId;
   const idx = Number(b.dataset.rmAct);
   const prev = getDayActivities(day);
   const next = prev.filter((_, i) => i !== idx);
   saveDayActivities(day, next);
   renderHistory();
   if (apiFn && actId) {
    try {
     const res = await apiFn(`/activities/${encodeURIComponent(actId)}?date=${encodeURIComponent(day)}`, 'DELETE');
     if (res) { hydrateActivityFromBundle(day, res); renderHistory(); }
    } catch (e) {
     saveDayActivities(day, prev);
     renderHistory();
     noticeFn?.(e?.message || words('Gagal menghapus aktivitas.', 'Failed to delete activity.'));
    }
   }
  });
 };

 // StrideLab Drawer interactions
 if (slToggle && slDrawer) {
  slToggle.onclick = () => {
   slDrawer.hidden = !slDrawer.hidden;
   if (!slDrawer.hidden) slJson?.focus();
  };
 }
 if (slClose && slDrawer) slClose.onclick = () => { slDrawer.hidden = true; };
 if (slFile && slJson) {
  slFile.onchange = async () => {
   const f = slFile.files?.[0];
   if (!f) return;
   const lower = f.name.toLowerCase();
   if (lower.endsWith('.gpx') || lower.endsWith('.tcx')) {
    slStatus.textContent = words(`Memproses ${f.name}…`, `Importing ${f.name}…`);
    slImport.disabled = true;
    try {
     const fd = new FormData();
     fd.append('file', f);
     fd.append('logged_date', day);
     const res = await apiFn('/activities/import-file', 'POST', fd);
     if (res?.date) hydrateActivityFromBundle(res.date, res);
     hydrateActivityFromBundle(day, res?.date === day ? res : await apiFn(`/activities?date=${encodeURIComponent(day)}`));
     slStatus.textContent = '';
     slDrawer.hidden = true;
     renderWearable();
     renderHistory();
     noticeFn?.(words(`File ${res.format || 'GPS'} berhasil diimpor ke riwayat (${res.date}).`, `${res.format || 'GPS'} file imported to log (${res.date}).`));
    } catch (e) {
     slStatus.textContent = e?.message || words('Gagal membaca file GPX/TCX.', 'Could not parse GPX/TCX file.');
    } finally {
     slImport.disabled = false;
     slFile.value = '';
    }
    return;
   }
   slJson.value = await f.text();
   slStatus.textContent = words(`File ${f.name} siap diimpor.`, `${f.name} ready to import.`);
  };
 }
 if (slImport && slJson) {
  slImport.onclick = async () => {
   const txt = slJson.value.trim();
   if (!txt) { slStatus.textContent = words('Tempel JSON dari StrideLab terlebih dahulu.', 'Paste StrideLab JSON first.'); return; }
   slImport.disabled = true;
   slStatus.textContent = words('Menyinkronkan ke cloud…', 'Syncing to cloud…');
   try {
    const res = await apiFn('/activities/import-stridelab', 'POST', {payload: txt, logged_date: day});
    if (res?.date) hydrateActivityFromBundle(res.date, res);
    hydrateActivityFromBundle(day, res?.date === day ? res : await apiFn(`/activities?date=${encodeURIComponent(day)}`));
    slJson.value = '';
    slStatus.textContent = '';
    slDrawer.hidden = true;
    renderWearable();
    renderHistory();
    noticeFn?.(words(`Berhasil mengimpor ${res.imported + res.updated} sesi dari StrideLab.`, `Imported ${res.imported + res.updated} session(s) from StrideLab.`));
   } catch (e) {
    slStatus.textContent = e?.message || words('Format JSON tidak valid.', 'Invalid JSON format.');
   } finally {
    slImport.disabled = false;
   }
  };
 }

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
 form.onsubmit = async e => {
  e.preventDefault();
  const [rawType] = typeEl.value.split('|');
  const dur = Math.max(5, parseInt(durEl.value, 10) || 30);
  const intensityLabel = intEl.options[intEl.selectedIndex].text;
  const load = Math.max(0, parseFloat(loadEl.value) || 0);
  const detail = detailEl.value.trim();
  const kcal = calcEst();
  const moves = rawType === 'Home workout' ? [...draftMoves] : [];
  if (submitBtn) submitBtn.disabled = true;
  try {
   if (apiFn) {
    const res = await apiFn('/activities', 'POST', {
     logged_date: day,
     activity_type: rawType,
     duration_min: dur,
     intensity_label: intensityLabel,
     added_weight_kg: load,
     active_kcal: kcal,
     notes: detail,
     moves,
     source: 'manual',
    });
    hydrateActivityFromBundle(day, res);
   } else {
    const list = getDayActivities(day);
    list.unshift({type: rawType, dur, intensityLabel, load, detail, kcal, moves, source: 'manual'});
    saveDayActivities(day, list);
   }
   draftMoves = [];
   detailEl.value = '';
   loadEl.value = '';
   renderMoves();
   renderHistory();
   noticeFn?.(words('Aktivitas tersimpan & tersinkron ke akun.', 'Activity saved & synced to cloud.'));
  } catch (err) {
   noticeFn?.(err?.message || words('Gagal menyimpan aktivitas.', 'Failed to save activity.'));
  } finally {
   if (submitBtn) submitBtn.disabled = false;
  }
 };

 // Initial paint from cache + live cloud fetch + check URL bridge
 updateEst();
 renderMoves();
 renderWearable();
 renderHistory();
 const healthSlot = root.querySelector('#vf-health-slot');
 if (healthSlot && window.ReactNativeWebView && apiFn) {
  (async () => {
   const st = await callNativeHealth('health-status', {language: words('id', 'en')}, 4000);
   if (!root.isConnected || !st || st.provider === 'none') return;
   const label = st.label || (st.platform === 'ios' ? 'Apple Health' : 'Health Connect');
   healthSlot.innerHTML = `<button type="button" class="btn" id="vf-health-sync-btn" style="padding:8px 13px;font-size:.82rem">${words('Sinkronkan', 'Sync')} ${esc(label)}</button>`;
   const hBtn = healthSlot.querySelector('#vf-health-sync-btn');
   if (hBtn) hBtn.onclick = async () => {
    if (!st.available && st.message) {
     noticeFn?.(st.message);
     return;
    }
    hBtn.disabled = true;
    const prevTxt = hBtn.textContent;
    hBtn.textContent = words('Menyinkronkan…', 'Syncing…');
    try {
     const out = await syncNativeHealth(apiFn, day, {requestPermissions: true, language: words('id', 'en')});
     if (!out?.ok) {
      noticeFn?.(out?.error || words(`Gagal menyinkronkan ${label}.`, `Could not sync ${label}.`));
      return;
     }
     renderWearable();
     renderHistory();
     const bits = [];
     if (out.native?.steps != null) bits.push(`${fmt(out.native.steps)} ${words('langkah', 'steps')}`);
     if (out.native?.sleep_hours != null) bits.push(`${words('tidur', 'sleep')} ${Number(out.native.sleep_hours).toFixed(1).replace('.', ',')} ${words('jam', 'h')}`);
     const sess = (out.res?.synced || 0) + (out.res?.updated || 0);
     if (sess > 0) bits.push(`${sess} ${words('sesi', 'session(s)')}`);
     noticeFn?.(bits.length
      ? `${label} ${words('disinkronkan', 'synced')}: ${bits.join(' · ')}.`
      : `${label} ${words('disinkronkan untuk hari ini.', 'synced for today.')}`);
    } catch (e) {
     noticeFn?.(e?.message || words(`Gagal menyinkronkan ${label}.`, `Failed to sync ${label}.`));
    } finally {
     hBtn.disabled = false;
     hBtn.textContent = prevTxt;
    }
   };
  })();
 }
 const stravaSlot = root.querySelector('#vf-strava-slot');
 const renderStravaControl = (st) => {
  if (!stravaSlot || !apiFn) return;
  if (st?.connected) {
   const ath = st.athlete_name ? ` (${esc(st.athlete_name)})` : '';
   stravaSlot.innerHTML = `<button type="button" class="ghost" id="vf-strava-sync" style="padding:8px 12px;font-size:.82rem">${words('Sinkronkan Strava', 'Sync Strava')}${ath}</button><button type="button" class="ghost" id="vf-strava-disc" style="padding:8px 10px;font-size:.78rem;color:var(--muted)">${words('Putuskan', 'Disconnect')}</button>`;
   const syncBtn = stravaSlot.querySelector('#vf-strava-sync');
   const discBtn = stravaSlot.querySelector('#vf-strava-disc');
   if (syncBtn) syncBtn.onclick = async () => {
    syncBtn.disabled = true;
    const prevTxt = syncBtn.textContent;
    syncBtn.textContent = words('Menyinkronkan…', 'Syncing…');
    try {
     const res = await apiFn(`/integrations/strava/sync?date=${encodeURIComponent(day)}`, 'POST');
     hydrateActivityFromBundle(day, res);
     renderWearable();
     renderHistory();
     noticeFn?.(words(`Strava disinkronkan (${res.synced} baru, ${res.updated} diperbarui).`, `Strava synced (${res.synced} new, ${res.updated} updated).`));
    } catch (e) {
     noticeFn?.(e?.message || words('Gagal sinkron Strava.', 'Failed to sync Strava.'));
    } finally {
     syncBtn.disabled = false;
     syncBtn.textContent = prevTxt;
    }
   };
   if (discBtn) discBtn.onclick = async () => {
    if (!window.confirm(words('Putuskan koneksi akun Strava dari VibeFuel?', 'Disconnect your Strava account from VibeFuel?'))) return;
    try {
     await apiFn('/integrations/strava', 'DELETE');
     renderStravaControl({connected: false, configured: true});
     noticeFn?.(words('Koneksi Strava diputuskan.', 'Strava disconnected.'));
    } catch (e) {
     noticeFn?.(e?.message || words('Gagal memutuskan Strava.', 'Could not disconnect Strava.'));
    }
   };
  } else if (st?.configured) {
   stravaSlot.innerHTML = `<button type="button" class="ghost" id="vf-strava-btn" style="padding:8px 12px;font-size:.82rem">${words('Hubungkan Strava', 'Connect Strava')}</button>`;
   const connBtn = stravaSlot.querySelector('#vf-strava-btn');
   if (connBtn) connBtn.onclick = async () => {
    connBtn.disabled = true;
    try {
     const res = await apiFn('/integrations/strava/connect');
     if (res?.auth_url) location.href = res.auth_url;
    } catch (e) {
     noticeFn?.(e?.message || words('Strava OAuth belum diaktifkan di server.', 'Strava OAuth is not configured on the server yet.'));
    } finally {
     connBtn.disabled = false;
    }
   };
  } else {
   stravaSlot.innerHTML = '';
  }
 };

 if (apiFn) {
  (async () => {
   // Handle redirect feedback from /api/integrations/strava/callback
   const h = location.hash || '';
   const qi = h.indexOf('?');
   if (qi >= 0) {
    const sp = new URLSearchParams(h.slice(qi + 1));
    const stFlag = sp.get('strava');
    if (stFlag) {
     history.replaceState(null, '', location.pathname + '#olahraga');
     if (stFlag === 'connected') noticeFn?.(words('Strava berhasil terhubung & aktivitas terbaru disinkronkan.', 'Strava connected & recent activities synced.'));
     else if (stFlag === 'cancelled') noticeFn?.(words('Koneksi Strava dibatalkan.', 'Strava connection cancelled.'));
     else noticeFn?.(words('Gagal menghubungkan Strava. Coba lagi.', 'Could not connect Strava. Please retry.'));
    }
   }
   await migrateLocalActivitiesOnce(apiFn);
   await checkStrideLabBridge(apiFn, noticeFn, words);
   try {
    const [fresh, status] = await Promise.all([
     apiFn(`/activities?date=${encodeURIComponent(day)}`),
     apiFn('/integrations/status').catch(() => null),
    ]);
    if (!root.isConnected) return;
    hydrateActivityFromBundle(day, fresh);
    renderWearable();
    renderHistory();
    if (status?.strava) renderStravaControl(status.strava);
    else renderStravaControl({connected: false});
   } catch {}
  })();
 }
}
