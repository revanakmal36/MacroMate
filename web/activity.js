// VibeFuel v5.8.0 — Scientific Active Burn (2024 Adult Compendium + ACSM), Cloud-Synced Activity & Health Connect

const ACT_KEY = 'macromate-activities-v1';
const WEAR_KEY = 'macromate-wearable-v1';
const INC_KEY = 'macromate-include-burn-v1';
const WATER_LOG_KEY = 'macromate-water-logs-v1';
const MIGRATED_KEY = 'macromate-act-migrated-v54';
const HEALTH_LINKED_KEY = 'macromate-health-linked-v1';
const HEALTH_LAST_SYNC_KEY = 'macromate-health-last-sync-v1';
let _healthReqSeq = 0;

// 2024 Adult Compendium of Physical Activities (Herrmann et al., JSHS 2024, DOI: 10.1016/j.jshs.2023.10.010)
const COMPENDIUM_METS = {
 'Home workout': {light: 2.8, moderate: 3.8, vigorous: 7.5, code: '02022', builder: true},
 'Latihan beban': {light: 3.5, moderate: 5.0, vigorous: 6.0, code: '02052', builder: true},
 'HIIT / Sirkuit': {light: 6.5, moderate: 8.0, vigorous: 11.0, code: '02214', builder: true},
 'Lari': {light: 7.0, moderate: 9.8, vigorous: 11.8, code: '12050', builder: false},
 'Jalan cepat': {light: 3.5, moderate: 4.8, vigorous: 5.5, code: '17200', builder: false},
 'Bersepeda': {light: 4.0, moderate: 7.0, vigorous: 10.0, code: '01020', builder: false},
 'Futsal / Basket': {light: 6.0, moderate: 8.0, vigorous: 9.3, code: '15055', builder: false},
 'Renang': {light: 5.8, moderate: 7.0, vigorous: 9.8, code: '18240', builder: false},
 'Yoga / Stretching': {light: 2.3, moderate: 2.7, vigorous: 4.0, code: '02150', builder: false},
 'Lainnya': {light: 3.3, moderate: 4.5, vigorous: 6.5, code: '02056', builder: false},
};

// Movement-specific Compendium MET lookup (calisthenics & resistance)
const MOVE_MET_RULES = [
 {re: /burpee|mountain\s*climb|jumping\s*jack|jump\s*squat|hiit|sprint|box\s*jump/i, met: 8.0},
 {re: /kettlebell|clean|snatch|thruster/i, met: 9.0},
 {re: /deadlift|squat|lunge|leg\s*press|bulgarian|hip\s*thrust/i, met: 5.5},
 {re: /pull[\s-]*up|chin[\s-]*up|dip|row|bench\s*press|overhead|shoulder\s*press|push[\s-]*up/i, met: 4.8},
 {re: /plank|crunch|sit[\s-]*up|russian\s*twist|leg\s*raise|core|ab/i, met: 3.8},
 {re: /curl|tricep|lateral\s*raise|calf|fly|extension/i, met: 3.5},
];

const QUICK_MOVES = [
 {name: 'Push-up', sets: 3, reps: '12 rep', weight: 0},
 {name: 'Squat', sets: 4, reps: '15 rep', weight: 0},
 {name: 'Plank', sets: 3, reps: '45 dtk', weight: 0},
 {name: 'Lunges', sets: 3, reps: '12 rep', weight: 0},
 {name: 'Burpee', sets: 3, reps: '10 rep', weight: 0},
 {name: 'Dumbbell Row', sets: 3, reps: '12 rep', weight: 10},
 {name: 'Bench Press', sets: 4, reps: '10 rep', weight: 30},
 {name: 'Deadlift', sets: 4, reps: '8 rep', weight: 40},
];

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

export async function syncNativeHealth(apiFn, day, {requestPermissions = true, language = 'id', mode = 'all'} = {}){
 if (!window.ReactNativeWebView || !apiFn) return {ok: false, reason: 'web'};
 const nativeRes = await callNativeHealth('health-sync', {date: day, requestPermissions, language, mode}, requestPermissions ? 30000 : 12000);
 if (!nativeRes?.ok) return nativeRes || {ok: false, reason: 'failed'};
 const incSteps = mode !== 'workouts';
 const incWorkouts = mode !== 'steps';
 const body = {
  source: nativeRes.source || 'health_connect',
  logged_date: nativeRes.logged_date || day,
  steps: incSteps ? (nativeRes.steps ?? null) : null,
  active_kcal: incSteps ? (nativeRes.active_kcal ?? null) : null,
  sleep_hours: incSteps ? (nativeRes.sleep_hours ?? null) : null,
  resting_hr: incSteps ? (nativeRes.resting_hr ?? null) : null,
  hrv_ms: incSteps ? (nativeRes.hrv_ms ?? null) : null,
  workouts: incWorkouts && Array.isArray(nativeRes.workouts) ? nativeRes.workouts : [],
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

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => Math.round(Number(n) || 0).toLocaleString('id-ID');

// ACSM net active calorie calculation for steps (matches server/activities.py)
export function calcStepsActiveKcal(steps, bio){
 const n = Number(steps) || 0;
 if (n <= 0) return 0;
 const weightKg = Math.max(30, Number(bio?.weight_kg) || 68);
 const heightCm = Math.max(120, Number(bio?.height_cm) || 170);
 const strideM = (heightCm / 100) * 0.414;
 const distKm = (n * strideM) / 1000;
 const walkMin = (distKm * 1000) / (1.34 * 60);
 return Math.max(0, Math.round(((3.5 - 1.0) * 3.5 * weightKg / 200) * walkMin));
}

function parseRepsOrSeconds(raw){
 const s = String(raw || '').toLowerCase();
 const num = parseFloat(s.replace(',', '.')) || 12;
 if (/dtk|detik|sec|s\b/.test(s)) return {reps: Math.max(1, Math.round(num / 3)), secPerSet: Math.max(10, num)};
 if (/mnt|menit|min|m\b/.test(s)) return {reps: Math.max(1, Math.round(num * 20)), secPerSet: Math.max(30, num * 60)};
 return {reps: Math.max(1, Math.round(num)), secPerSet: Math.max(15, num * 3.2)};
}

function inferMoveMet(name){
 const txt = String(name || '');
 for (const r of MOVE_MET_RULES) {
  if (r.re.test(txt)) return r.met;
 }
 return 4.2;
}

export function calcScientificWorkout({typeKey, dur, intensityKey, loadKg, moves, bio}){
 const weightKg = Math.max(30, Number(bio?.weight_kg) || 68);
 const entry = COMPENDIUM_METS[typeKey] || COMPENDIUM_METS['Lainnya'];
 const intKey = ['light', 'moderate', 'vigorous'].includes(intensityKey) ? intensityKey : 'moderate';
 let met = entry[intKey] || entry.moderate;
 const safeDur = Math.max(5, Number(dur) || 30);
 const extraLoad = Math.max(0, Number(loadKg) || 0);
 let totalSets = 0;
 let tonnageKg = 0;

 if (entry.builder && Array.isArray(moves) && moves.length > 0) {
  let weightedMetSum = 0;
  let weightSum = 0;
  for (const m of moves) {
   const sets = Math.max(1, Number(m.sets) || 3);
   const {reps} = parseRepsOrSeconds(m.reps);
   const w = Math.max(0, Number(m.weight) || 0);
   totalSets += sets;
   tonnageKg += sets * reps * w;
   const baseM = inferMoveMet(m.name);
   const loadBoost = w > 0 ? Math.min(1.6, (w / weightKg) * 1.4) : 0;
   const mMet = baseM + loadBoost;
   weightedMetSum += mMet * sets;
   weightSum += sets;
  }
  const intFactor = intKey === 'light' ? 0.88 : intKey === 'vigorous' ? 1.18 : 1.0;
  if (weightSum > 0) {
   met = Math.max(2.5, Math.min(11.5, (weightedMetSum / weightSum) * intFactor));
  }
 } else if (extraLoad > 0) {
  // Added backpack/vest/dumbbell load increases metabolic demand proportionally to body weight
  const loadRatio = Math.min(0.45, extraLoad / weightKg);
  met = Math.min(12.5, met * (1 + loadRatio * 0.65));
 }

 // ACSM Net Active Energy Expenditure: ((MET - 1.0) * 3.5 * weight_kg / 200) * duration_min
 const netMet = Math.max(0.8, met - 1.0);
 const kcal = Math.max(1, Math.round(((netMet * 3.5 * weightKg) / 200) * safeDur));
 return {
  kcal,
  met: Number(met.toFixed(1)),
  totalSets,
  tonnageKg: Math.round(tonnageKg),
  weightKg: Math.round(weightKg),
 };
}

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
 if ('wearable' in bundleAct) {
  const w = bundleAct.wearable ? {...bundleAct.wearable} : null;
  if (w && typeof bundleAct.steps_kcal === 'number') w.steps_kcal = bundleAct.steps_kcal;
  saveDayWearable(day, w);
 }
}
export function getDayBurnBreakdown(day, bundleAct, bio){
 const list = Array.isArray(bundleAct?.items) ? bundleAct.items : getDayActivities(day);
 const wearable = bundleAct?.wearable ?? getDayWearable(day);
 const activityKcal = typeof bundleAct?.activity_kcal === 'number'
  ? Math.round(bundleAct.activity_kcal)
  : list.reduce((sum, a) => sum + (Number(a.kcal) || 0), 0);
 let stepsKcal = 0;
 if (typeof bundleAct?.steps_kcal === 'number') {
  stepsKcal = Math.round(bundleAct.steps_kcal);
 } else if (wearable?.steps_kcal != null) {
  stepsKcal = Math.round(Number(wearable.steps_kcal) || 0);
 } else if (wearable?.active_kcal != null && Number(wearable.active_kcal) > 0) {
  stepsKcal = Math.round(Number(wearable.active_kcal));
 } else if (wearable?.steps) {
  stepsKcal = calcStepsActiveKcal(wearable.steps, bio);
 }
 const totalKcal = typeof bundleAct?.total_kcal === 'number'
  ? Math.round(bundleAct.total_kcal)
  : (activityKcal + stepsKcal);
 return {
  activityKcal,
  stepsKcal,
  totalKcal,
  steps: wearable?.steps != null ? Number(wearable.steps) : null,
  sessions: list.length,
  wearable,
  list,
 };
}
export function getDayBurn(day, bundleAct, bio){
 return getDayBurnBreakdown(day, bundleAct, bio).totalKcal;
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

function wearableReadout(wearable, words, stepsKcal = 0){
 if (!wearable) return '';
 const parts = [];
 if (wearable.steps != null) {
  const sKcalTxt = stepsKcal > 0 ? ` (+${fmt(stepsKcal)} ${words('kkal aktif', 'active kcal')})` : '';
  parts.push(`${fmt(wearable.steps)} ${words('langkah', 'steps')}${sKcalTxt}`);
 }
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
export function hydrationOpsiCHtml(day, water, lastWaterId, words){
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

export function journalActivitySummaryHtml(day, words, bundleAct, bio){
 const b = getDayBurnBreakdown(day, bundleAct, bio);
 const wText = wearableReadout(b.wearable, words, b.stepsKcal);
 const inc = getIncludeBurn();
 const subLine = b.sessions > 0 && b.stepsKcal > 0
  ? words(`${b.sessions} sesi (${fmt(b.activityKcal)} kkal) + langkah (${fmt(b.stepsKcal)} kkal aktif).`, `${b.sessions} session(s) (${fmt(b.activityKcal)} kcal) + steps (${fmt(b.stepsKcal)} active kcal).`)
  : b.sessions > 0
   ? words(`${b.sessions} sesi olahraga tercatat (tersinkron ke akun).`, `${b.sessions} workout session(s) logged (cloud-synced).`)
   : b.stepsKcal > 0
    ? words('Dihitung otomatis dari langkah aktif hari ini (ACSM Net Active).', 'Auto-calculated from today’s active steps (ACSM Net Active).')
    : words('Belum ada aktivitas dicatat hari ini. Sinkronkan Health Connect atau catat manual.', 'No activities logged today. Sync Health Connect or log manually.');
 return `<section class="card vf-act-summary">
  <div>
   <div class="rowline" style="align-items:flex-start;margin-bottom:6px">
    <div>
     <p class="card-kicker">${words('Ringkasan aktivitas', 'Activity summary')}</p>
     <h3 style="margin:3px 0 0">${words('Pembakaran hari ini', 'Burned today')}</h3>
    </div>
    <div class="vf-burn-num num">${fmt(b.totalKcal)} <span>${words('kkal', 'kcal')}</span></div>
   </div>
   <p class="fine" style="margin:0 0 ${wText ? '6px' : '10px'}">${subLine}</p>
   ${wText ? `<p class="fine num" style="margin:0 0 10px;color:var(--brand);font-weight:600">${esc(wText)}</p>` : ''}
  </div>
  <div>
   <div class="vf-switch-row">
    <div>
     <strong>${words('Tambahkan ke target makan', 'Add to daily food budget')}</strong>
     <span class="fine">${words('Kalori aktif menambah sisa kalori harian.', 'Active burn adds to remaining daily kcal.')}</span>
    </div>
    <label class="vf-switch">
     <input type="checkbox" id="vf-include-burn" ${inc ? 'checked' : ''}>
     <span class="vf-slider"></span>
    </label>
   </div>
   <a href="#olahraga" class="ghost vf-act-cta">${words('Catat & kelola aktivitas di Olahraga →', 'Log & manage workouts →')}</a>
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

function burnHeroInnerHtml(b, words, inc){
 const stepsPct = b.totalKcal > 0 ? Math.round((b.stepsKcal / b.totalKcal) * 100) : 0;
 const actPct = b.totalKcal > 0 ? Math.max(0, 100 - stepsPct) : 0;
 return `<div class="vf-burn-hero-top">
  <div>
   <p class="card-kicker" style="margin:0 0 2px">${words('Total pembakaran aktif hari ini', "Today's total active burn")}</p>
   <div class="vf-burn-hero-val num">${fmt(b.totalKcal)} <small>${words('kkal aktif', 'active kcal')}</small></div>
   <p class="fine" style="margin:4px 0 0">${words('Energi bersih di atas metabolisme istirahat (BMR) · 2024 Adult Compendium & ACSM.', 'Net energy burned above resting BMR · 2024 Adult Compendium & ACSM.')}</p>
  </div>
  <label class="vf-burn-toggle-pill">
   <input type="checkbox" id="vf-olahraga-include-burn" ${inc ? 'checked' : ''}>
   <span>${words('Tambah ke target makan', 'Add to food budget')}</span>
  </label>
 </div>
 <div class="vf-burn-bar" aria-hidden="true">
  <i class="vf-bar-steps" style="width:${stepsPct}%"></i>
  <i class="vf-bar-sessions" style="width:${actPct}%"></i>
 </div>
 <div class="vf-burn-splits">
  <div class="vf-burn-split">
   <span class="vf-dot vf-dot-steps"></span>
   <div>
    <small>${words('Langkah harian', 'Daily steps')}${b.steps != null ? ` (${fmt(b.steps)})` : ''}${b.wearable?.steps_deduped ? ` · ${words('non-sesi', 'net')}` : ''}</small>
    <strong class="num">${fmt(b.stepsKcal)} ${words('kkal', 'kcal')}</strong>
   </div>
  </div>
  <div class="vf-burn-split">
   <span class="vf-dot vf-dot-sessions"></span>
   <div>
    <small>${words('Sesi olahraga', 'Workout sessions')} (${b.sessions})</small>
    <strong class="num">${fmt(b.activityKcal)} ${words('kkal', 'kcal')}</strong>
   </div>
  </div>
 </div>`;
}

// Mount full Scientific Activity Calculator + Total Burn Hero + Health Connect + History inside Olahraga tab
export function olahragaActivityHtml(day, words, bio){
 const b = getDayBurnBreakdown(day, null, bio);
 const wText = wearableReadout(b.wearable, words, b.stepsKcal);
 const inc = getIncludeBurn();
 const weightLabel = Math.round(Number(bio?.weight_kg) || 68);
 return `<div class="vf-olahraga-add">
  <section class="card vf-burn-hero" id="vf-burn-hero">
   ${burnHeroInnerHtml(b, words, inc)}
  </section>
  <div class="vf-olahraga-grid">
   <section class="card">
    <div class="section-head">
     <h2>${words('Catat aktivitas & workout', 'Log activity & workout')}</h2>
     <span class="fine num">${words(`BB ${weightLabel} kg`, `BW ${weightLabel} kg`)} · ${words('Tersinkron cloud', 'Cloud synced')}</span>
    </div>
    <form id="vf-act-form" class="vf-form-grid">
     <label class="field">${words('Jenis aktivitas', 'Activity type')}
      <select id="vf-act-type">
       <option value="Home workout">${words('Home workout (isi gerakan sendiri)', 'Home workout (custom moves)')}</option>
       <option value="Latihan beban">${words('Latihan beban / Gym', 'Weight training / Gym')}</option>
       <option value="HIIT / Sirkuit">${words('HIIT / Sirkuit', 'HIIT / Circuit')}</option>
       <option value="Lari">${words('Lari', 'Running')}</option>
       <option value="Jalan cepat">${words('Jalan cepat', 'Brisk walking')}</option>
       <option value="Bersepeda">${words('Bersepeda', 'Cycling')}</option>
       <option value="Futsal / Basket">${words('Futsal / Basket', 'Futsal / Basketball')}</option>
       <option value="Renang">${words('Renang', 'Swimming')}</option>
       <option value="Yoga / Stretching">${words('Yoga / Peregangan', 'Yoga / Stretching')}</option>
       <option value="Lainnya">${words('Aktivitas lainnya', 'Other activity')}</option>
      </select>
     </label>
     <label class="field">${words('Durasi (menit)', 'Duration (min)')}
      <input id="vf-act-dur" type="number" min="5" max="300" value="40" required>
     </label>
     <label class="field">${words('Intensitas', 'Intensity')}
      <select id="vf-act-int">
       <option value="light">${words('Ringan', 'Light')}</option>
       <option value="moderate" selected>${words('Sedang', 'Moderate')}</option>
       <option value="vigorous">${words('Berat', 'Vigorous')}</option>
      </select>
     </label>
     <label class="field">${words('Tambahan beban (kg, opsional)', 'Added load (kg, optional)')}
      <input id="vf-act-load" type="number" min="0" max="300" step="0.5" placeholder="${words('Mis. 10 (rompi / ransel)', 'E.g. 10 (vest / pack)')}">
     </label>
     <label class="field vf-full">${words('Detail aktivitas / catatan (opsional)', 'Activity details / notes (optional)')}
      <textarea id="vf-act-detail" rows="2" placeholder="${words('Contoh: rute 4 km, jeda istirahat 60 detik, variasi gerakan', 'Example: 4 km route, 60s rest, exercise notes')}"></textarea>
     </label>
     <div class="vf-hw-box vf-full" id="vf-hw-builder">
      <div class="rowline" style="margin-bottom:6px">
       <strong style="font-size:.85rem" id="vf-hw-title">${words('Daftar gerakan & beban', 'Exercises & load')}</strong>
       <span class="fine num" id="vf-hw-count">0 ${words('gerakan', 'moves')}</span>
      </div>
      <div class="vf-preset-row" aria-label="${words('Tambah cepat gerakan', 'Quick add moves')}">
       ${QUICK_MOVES.map((p, i) => `<button type="button" class="vf-preset-chip" data-preset="${i}">+ ${esc(p.name)}</button>`).join('')}
      </div>
      <div class="vf-hw-add-row">
       <label class="field vf-hw-name">${words('Nama gerakan', 'Exercise name')}<input id="vf-hw-move" type="text" placeholder="${words('Push-up, Squat, Deadlift', 'Push-up, Squat, Deadlift')}"></label>
       <label class="field">${words('Set', 'Sets')}<input id="vf-hw-sets" type="number" min="1" max="20" value="3"></label>
       <label class="field">${words('Rep / Waktu', 'Reps / Time')}<input id="vf-hw-reps" type="text" placeholder="12 rep"></label>
       <label class="field">${words('Beban (kg)', 'Load (kg)')}<input id="vf-hw-weight" type="number" min="0" max="300" step="0.5" placeholder="0"></label>
       <button type="button" class="ghost" id="vf-hw-add">${words('+ Gerakan', '+ Move')}</button>
      </div>
      <div class="vf-hw-list" id="vf-hw-list"></div>
     </div>
     <div class="vf-full rowline vf-est-footer">
      <div>
       <div class="fine">${words('Estimasi kkal aktif:', 'Estimated active burn:')} <strong class="num" id="vf-est-kcal" style="color:var(--burn,#ea580c);font-size:1.05rem">133 ${words('kkal', 'kcal')}</strong></div>
       <div class="fine num" id="vf-est-meta" style="font-size:.76rem;margin-top:2px"></div>
      </div>
      <button type="submit" class="btn" id="vf-act-submit">${words('Simpan ke riwayat', 'Save session')}</button>
     </div>
    </form>
   </section>
   <div class="vf-olahraga-side">
    <section class="card vf-import-card">
     <div class="section-head" style="margin-bottom:6px">
      <div>
       <p class="card-kicker" style="margin:0 0 2px">Health Connect · Apple Health · GPX / TCX</p>
       <h2 style="margin:0">${words('Impor & sinkronisasi', 'Import & sync')}</h2>
      </div>
     </div>
     <p class="fine" id="vf-wearable-line" style="margin:0 0 10px">${wText
      ? esc(wText)
      : words('Sinkronkan Health Connect / Apple Health atau impor file .GPX, .TCX, atau .JSON.', 'Sync Health Connect / Apple Health or import .GPX, .TCX, or .JSON files.')}</p>
     <div class="vf-sync-stack">
      <div class="vf-sync-row" id="vf-health-slot" hidden></div>
      <div class="vf-sync-row" id="vf-web-sync-row">
       <button type="button" class="btn" id="vf-cloud-refresh-btn" style="padding:8px 13px;font-size:.82rem">${words('Segarkan Data HP / Cloud', 'Refresh Phone / Cloud Data')}</button>
       <button type="button" class="vf-strava-btn" id="vf-sl-toggle"><span class="vf-strava-dot" aria-hidden="true"></span>${words('Impor Strava (GPX / TCX / JSON)', 'Import Strava (GPX / TCX / JSON)')}</button>
      </div>
     </div>
     <div class="vf-sl-drawer" id="vf-sl-drawer" hidden>
      <div class="rowline" style="margin-bottom:6px">
       <strong style="font-size:.82rem">${words('Pilih file atau tempel JSON', 'Choose file or paste JSON')}</strong>
       <button type="button" class="ghost" id="vf-sl-close" style="padding:4px 10px;font-size:.76rem">${words('Tutup', 'Close')}</button>
      </div>
      <textarea id="vf-sl-json" rows="3" class="vf-sl-textarea" placeholder='{"source":"strava","name":"Lari Pagi","distance_km":5.2,"active_kcal":348,"moving_time":"35:20"}'></textarea>
      <div class="rowline" style="margin-top:8px;flex-wrap:wrap;gap:8px">
       <label class="ghost" style="cursor:pointer;padding:7px 11px;font-size:.8rem">
        ${words('Pilih file .GPX / .TCX / .JSON', 'Choose .GPX / .TCX / .JSON')}
        <input type="file" id="vf-sl-file" accept=".gpx,.tcx,.json,application/gpx+xml,application/xml,text/xml,application/json" hidden>
       </label>
       <button type="button" class="btn" id="vf-sl-import" style="padding:7px 12px;font-size:.8rem">${words('Impor ke Riwayat', 'Import to Log')}</button>
      </div>
      <div class="fine" id="vf-sl-status" role="status" style="margin-top:6px"></div>
     </div>
    </section>
    <section class="card vf-history-card">
     <div class="section-head">
      <h2>${words('Riwayat aktivitas hari ini', "Today's activity log")}</h2>
      <span class="fine num" id="vf-act-count">0 ${words('sesi', 'sessions')}</span>
     </div>
     <div id="vf-act-history"></div>
    </section>
   </div>
  </div>
 </div>`;
}

export function bindOlahragaActivity(root, day, words, apiFn, noticeFn, bio){
 const form = root.querySelector('#vf-act-form');
 if (!form) return;
 const burnHero = root.querySelector('#vf-burn-hero');
 const typeEl = root.querySelector('#vf-act-type');
 const durEl = root.querySelector('#vf-act-dur');
 const intEl = root.querySelector('#vf-act-int');
 const loadEl = root.querySelector('#vf-act-load');
 const detailEl = root.querySelector('#vf-act-detail');
 const hwBox = root.querySelector('#vf-hw-builder');
 const hwList = root.querySelector('#vf-hw-list');
 const hwCount = root.querySelector('#vf-hw-count');
 const estEl = root.querySelector('#vf-est-kcal');
 const estMeta = root.querySelector('#vf-est-meta');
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
 let latestBundle = null;

 const renderBurnHero = () => {
  if (!burnHero) return;
  const b = getDayBurnBreakdown(day, latestBundle, bio);
  burnHero.innerHTML = burnHeroInnerHtml(b, words, getIncludeBurn());
  const cb = burnHero.querySelector('#vf-olahraga-include-burn');
  if (cb) {
   cb.onchange = (e) => {
    setIncludeBurn(e.target.checked);
    noticeFn?.(e.target.checked
     ? words('Kalori aktif akan ditambahkan ke target makan di Jurnal.', 'Active burn will be added to your daily food budget.')
     : words('Target makan kembali ke target dasar tanpa tambahan kalori aktif.', 'Daily food budget reset to base target.'));
   };
  }
 };

 const calcEst = () => calcScientificWorkout({
  typeKey: typeEl.value,
  dur: parseInt(durEl.value, 10) || 30,
  intensityKey: intEl.value,
  loadKg: parseFloat(loadEl.value) || 0,
  moves: draftMoves,
  bio,
 });

 const updateEst = () => {
  const res = calcEst();
  estEl.textContent = `${fmt(res.kcal)} ${words('kkal', 'kcal')}`;
  const entry = COMPENDIUM_METS[typeEl.value] || COMPENDIUM_METS['Lainnya'];
  hwBox.hidden = !entry.builder;
  const bits = [`${res.met} MET`, `${res.weightKg} kg`];
  if (res.totalSets > 0) bits.push(`${res.totalSets} set`);
  if (res.tonnageKg > 0) bits.push(`${words('Tonase', 'Volume')} ${fmt(res.tonnageKg)} kg`);
  if (estMeta) estMeta.textContent = bits.join(' · ');
 };

 const renderWearable = () => {
  if (!wearLine) return;
  const b = getDayBurnBreakdown(day, latestBundle, bio);
  const txt = wearableReadout(b.wearable, words, b.stepsKcal);
  if (txt) {
   wearLine.textContent = txt;
   wearLine.style.color = 'var(--brand)';
   wearLine.style.fontWeight = '600';
  }
  renderBurnHero();
 };

 const renderMoves = () => {
  hwCount.textContent = `${draftMoves.length} ${words('gerakan', 'moves')}`;
  if (!draftMoves.length) {
   hwList.innerHTML = `<div class="fine">${words('Tambahkan gerakan untuk kalkulasi MET & tonase beban yang lebih presisi.', 'Add exercises for more precise MET & tonnage calculation.')}</div>`;
   updateEst();
   return;
  }
  hwList.innerHTML = draftMoves.map((m, i) => `<div class="vf-hw-item">
   <div><strong>${esc(m.name)}</strong><div class="fine num">${m.sets} set × ${esc(m.reps)}${m.weight > 0 ? ` · ${m.weight} kg` : ''}</div></div>
   <button type="button" class="vf-rm-btn" data-rm-move="${i}" aria-label="${words('Hapus', 'Remove')}">&times;</button>
  </div>`).join('');
  hwList.querySelectorAll('[data-rm-move]').forEach(b => b.onclick = () => {
   draftMoves.splice(Number(b.dataset.rmMove), 1);
   renderMoves();
  });
  updateEst();
 };

 const renderHistory = () => {
  const list = getDayActivities(day);
  countEl.textContent = `${list.length} ${words('sesi', 'sessions')}`;
  renderBurnHero();
  const recent = Array.isArray(latestBundle?.recent_items) ? latestBundle.recent_items : [];
  if (!list.length) {
   const recentHtml = recent.length
    ? `<div style="margin-top:10px;padding-top:10px;border-top:1px solid var(--line)"><div class="fine" style="font-weight:600;margin-bottom:6px">${words('Sesi terbaru (hari sebelumnya)', 'Recent sessions (earlier days)')}</div>${recent.map(a => `<div class="vf-act-item" style="padding:8px 0"><div class="rowline" style="align-items:flex-start;gap:10px"><div><div style="font-weight:700;font-size:.84rem">${esc(a.type)} <span class="vf-src-chip">${esc(sourceLabel(a.source, words))}</span></div><div class="fine num">${esc(a.logged_date)} · ${a.dur} ${words('menit', 'min')}${a.distance_km ? ` · ${a.distance_km} km` : ''}</div></div><strong class="num" style="color:var(--burn,#ea580c);white-space:nowrap">−${fmt(a.kcal)} ${words('kkal', 'kcal')}</strong></div></div>`).join('')}</div>`
    : '';
   histEl.innerHTML = `<p class="fine">${words('Belum ada sesi aktivitas dicatat hari ini.', 'No activity sessions logged today.')}</p>${recentHtml}`;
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
   ${a.moves?.length ? `<div class="vf-act-moves">${a.moves.map(m => `<div><span>${esc(m.name)}</span><span class="num fine">${m.sets}×${esc(m.reps)}${m.weight > 0 ? ` (${m.weight} kg)` : ''}</span></div>`).join('')}</div>` : ''}
  </div>`).join('');
  histEl.querySelectorAll('[data-rm-act]').forEach(b => b.onclick = async () => {
   const actId = b.dataset.actId;
   const idx = Number(b.dataset.rmAct);
   const prev = getDayActivities(day);
   const next = prev.filter((_, i) => i !== idx);
   saveDayActivities(day, next);
   latestBundle = null;
   renderHistory();
   if (apiFn && actId) {
    try {
     const res = await apiFn(`/activities/${encodeURIComponent(actId)}?date=${encodeURIComponent(day)}`, 'DELETE');
     if (res) { latestBundle = res; hydrateActivityFromBundle(day, res); renderWearable(); renderHistory(); }
    } catch (e) {
     saveDayActivities(day, prev);
     renderHistory();
     noticeFn?.(e?.message || words('Gagal menghapus aktivitas.', 'Failed to delete activity.'));
    }
   }
  });
 };

 // Preset quick-add chips
 root.querySelectorAll('[data-preset]').forEach(btn => {
  btn.onclick = () => {
   const p = QUICK_MOVES[Number(btn.dataset.preset)];
   if (!p) return;
   draftMoves.push({...p});
   renderMoves();
  };
 });

 // Import Drawer interactions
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
     fd.append('tz_offset_min', String(-new Date().getTimezoneOffset()));
     const res = await apiFn('/activities/import-file', 'POST', fd);
     if (res?.date) hydrateActivityFromBundle(res.date, res);
     const cur = res?.date === day ? res : await apiFn(`/activities?date=${encodeURIComponent(day)}`);
     latestBundle = cur;
     hydrateActivityFromBundle(day, cur);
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
   if (!txt) { slStatus.textContent = words('Tempel data JSON atau pilih file .GPX/.TCX terlebih dahulu.', 'Paste JSON data or choose a .GPX/.TCX file first.'); return; }
   slImport.disabled = true;
   slStatus.textContent = words('Menyinkronkan ke cloud…', 'Syncing to cloud…');
   try {
    const res = await apiFn('/activities/import-stridelab', 'POST', {payload: txt, logged_date: day});
    if (res?.date) hydrateActivityFromBundle(res.date, res);
    const cur = res?.date === day ? res : await apiFn(`/activities?date=${encodeURIComponent(day)}`);
    latestBundle = cur;
    hydrateActivityFromBundle(day, cur);
    slJson.value = '';
    slStatus.textContent = '';
    slDrawer.hidden = true;
    renderWearable();
    renderHistory();
    noticeFn?.(words(`Berhasil mengimpor ${res.imported + res.updated} sesi aktivitas.`, `Imported ${res.imported + res.updated} activity session(s).`));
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
  const rawType = typeEl.value;
  const dur = Math.max(5, parseInt(durEl.value, 10) || 30);
  const intensityLabel = intEl.options[intEl.selectedIndex].text;
  const load = Math.max(0, parseFloat(loadEl.value) || 0);
  const detail = detailEl.value.trim();
  const calc = calcEst();
  const entry = COMPENDIUM_METS[rawType] || COMPENDIUM_METS['Lainnya'];
  const moves = entry.builder ? [...draftMoves] : [];
  if (submitBtn) submitBtn.disabled = true;
  try {
   if (apiFn) {
    const res = await apiFn('/activities', 'POST', {
     logged_date: day,
     activity_type: rawType,
     duration_min: dur,
     intensity_label: intensityLabel,
     added_weight_kg: load,
     active_kcal: calc.kcal,
     notes: detail,
     moves,
     source: 'manual',
    });
    latestBundle = res;
    hydrateActivityFromBundle(day, res);
   } else {
    const list = getDayActivities(day);
    list.unshift({type: rawType, dur, intensityLabel, load, detail, kcal: calc.kcal, moves, source: 'manual'});
    saveDayActivities(day, list);
   }
   draftMoves = [];
   detailEl.value = '';
   loadEl.value = '';
   renderMoves();
   renderWearable();
   renderHistory();
   noticeFn?.(words('Aktivitas tersimpan & tersinkron ke akun.', 'Activity saved & synced to cloud.'));
  } catch (err) {
   noticeFn?.(err?.message || words('Gagal menyimpan aktivitas.', 'Failed to save activity.'));
  } finally {
   if (submitBtn) submitBtn.disabled = false;
  }
 };

 // Initial paint from cache + live cloud fetch
 updateEst();
 renderMoves();
 renderWearable();
 renderHistory();

 const cloudRefreshBtn = root.querySelector('#vf-cloud-refresh-btn');
 if (cloudRefreshBtn && apiFn) {
  cloudRefreshBtn.onclick = async () => {
   cloudRefreshBtn.disabled = true;
   const prev = cloudRefreshBtn.textContent;
   cloudRefreshBtn.textContent = words('Menyegarkan…', 'Refreshing…');
   try {
    const fresh = await apiFn(`/activities?date=${encodeURIComponent(day)}`);
    latestBundle = fresh;
    hydrateActivityFromBundle(day, fresh);
    renderWearable();
    renderHistory();
    noticeFn?.(words('Data aktivitas & langkah terbaru dari cloud sudah diperbarui.', 'Latest activity & step data refreshed from cloud.'));
   } catch (e) {
    noticeFn?.(e?.message || words('Gagal menyegarkan data cloud.', 'Failed to refresh cloud data.'));
   } finally {
    cloudRefreshBtn.disabled = false;
    cloudRefreshBtn.textContent = prev;
   }
  };
 }

 const healthSlot = root.querySelector('#vf-health-slot');
 if (healthSlot && window.ReactNativeWebView && apiFn) {
  (async () => {
   const st = await callNativeHealth('health-status', {language: words('id', 'en')}, 4000);
   if (!root.isConnected || !st || st.provider === 'none') return;
   const label = st.label || (st.platform === 'ios' ? 'Apple Health' : 'Health Connect');
   if (cloudRefreshBtn) { cloudRefreshBtn.hidden = true; cloudRefreshBtn.style.display = 'none'; }
   if (slToggle) {
    slToggle.className = 'ghost vf-gpx-btn';
    slToggle.textContent = words('Impor file GPX / TCX / JSON', 'Import GPX / TCX / JSON file');
   }
   healthSlot.innerHTML = `<button type="button" class="btn" id="vf-health-steps-btn" style="padding:8px 13px;font-size:.82rem">${words('Sinkronkan Langkah HP', 'Sync Phone Steps')}</button><button type="button" class="vf-strava-btn" id="vf-health-workouts-btn"><span class="vf-strava-dot" aria-hidden="true"></span>${words('Sinkronkan Sesi Strava / Olahraga', 'Sync Strava / Workout Sessions')}</button><button type="button" class="ghost vf-gpx-btn" id="vf-health-settings-btn">${words('Izin Health Connect', 'Health Permissions')}</button>`;
   healthSlot.hidden = false;
   const settingsBtn = healthSlot.querySelector('#vf-health-settings-btn');
   if (settingsBtn) settingsBtn.onclick = () => {
    try { window.ReactNativeWebView?.postMessage(JSON.stringify({action: 'open-health-settings'})); } catch {}
   };
   const runMode = async (btn, mode) => {
    if (!st.available && st.message) { noticeFn?.(st.message); return; }
    btn.disabled = true;
    const prevHtml = btn.innerHTML;
    btn.textContent = words('Menyinkronkan…', 'Syncing…');
    try {
     const out = await syncNativeHealth(apiFn, day, {requestPermissions: true, language: words('id', 'en'), mode});
     if (!out?.ok) {
      noticeFn?.(out?.error || words(`Gagal menyinkronkan ${label}.`, `Could not sync ${label}.`));
      return;
     }
     latestBundle = out.res || null;
     renderWearable();
     renderHistory();
     if (mode === 'steps') {
      const bits = [];
      if (out.native?.steps != null) {
       const sKcal = out.res?.steps_kcal ?? calcStepsActiveKcal(out.native.steps, bio);
       bits.push(`${fmt(out.native.steps)} ${words('langkah', 'steps')} (+${fmt(sKcal)} ${words('kkal aktif', 'active kcal')})`);
      }
      if (out.native?.sleep_hours != null) bits.push(`${words('tidur', 'sleep')} ${Number(out.native.sleep_hours).toFixed(1).replace('.', ',')} ${words('jam', 'h')}`);
      noticeFn?.(bits.length
       ? `${words('Langkah HP disinkronkan', 'Phone steps synced')}: ${bits.join(' · ')}.`
       : `${words('Belum ada data langkah baru di', 'No new step data in')} ${label}.`);
     } else {
      const sess = (out.res?.synced || 0) + (out.res?.updated || 0);
      const dates = Array.isArray(out.res?.synced_dates) && out.res.synced_dates.length ? ` (${out.res.synced_dates.join(', ')})` : '';
      if (sess > 0) {
       noticeFn?.(words(`${sess} sesi olahraga disinkronkan${dates}.`, `${sess} workout session(s) synced${dates}.`));
      } else if (out.native?.exercise_perm_missing) {
       noticeFn?.(words(`Izin "Olahraga / Exercise" di ${label} belum aktif. Ketuk tombol "Izin Health Connect" untuk mengaktifkannya.`, `Exercise permission in ${label} is not enabled. Tap "Health Permissions" to turn it on.`));
      } else if (out.native?.debug?.exercise_error) {
       noticeFn?.(`${label} error: ${out.native.debug.exercise_error}`);
      } else {
       const verNote = out.native?.apk_version ? ` (APK v${out.native.apk_version}, 30 hari)` : ' (APK lama — build ulang APK v1.7.2 untuk scan 30 hari & fallback Strava)';
       noticeFn?.(words(`0 sesi ditemukan di ${label}${verNote}. Pastikan Strava sudah menulis data di Health Connect → Data dan akses → Olahraga.`, `0 sessions found in ${label}${verNote}. Check Health Connect → Data & access → Exercise to confirm Strava wrote data.`));
      }
     }
    } catch (e) {
     noticeFn?.(e?.message || words(`Gagal menyinkronkan ${label}.`, `Failed to sync ${label}.`));
    } finally {
     btn.disabled = false;
     btn.innerHTML = prevHtml;
    }
   };
   const stepsBtn = healthSlot.querySelector('#vf-health-steps-btn');
   const woBtn = healthSlot.querySelector('#vf-health-workouts-btn');
   if (stepsBtn) stepsBtn.onclick = () => runMode(stepsBtn, 'steps');
   if (woBtn) woBtn.onclick = () => runMode(woBtn, 'workouts');
  })();
 }

 const stravaSlot = root.querySelector('#vf-strava-slot');
 const renderStravaControl = (st) => {
  if (!stravaSlot || !apiFn) return;
  if (st?.connected) {
   const ath = st.athlete_name ? ` (${esc(st.athlete_name)})` : '';
   stravaSlot.innerHTML = `<button type="button" class="vf-strava-btn is-connected" id="vf-strava-sync"><span class="vf-strava-dot" aria-hidden="true"></span>${words('Sinkronkan Strava', 'Sync Strava')}${ath}</button><button type="button" class="ghost" id="vf-strava-disc" style="padding:8px 10px;font-size:.78rem;color:var(--muted)">${words('Putuskan', 'Disconnect')}</button>`;
   stravaSlot.hidden = false;
   const syncBtn = stravaSlot.querySelector('#vf-strava-sync');
   const discBtn = stravaSlot.querySelector('#vf-strava-disc');
   if (syncBtn) syncBtn.onclick = async () => {
    syncBtn.disabled = true;
    const prevTxt = syncBtn.textContent;
    syncBtn.textContent = words('Menyinkronkan…', 'Syncing…');
    try {
     const res = await apiFn(`/integrations/strava/sync?date=${encodeURIComponent(day)}`, 'POST');
     latestBundle = res;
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
   stravaSlot.innerHTML = `<button type="button" class="vf-strava-btn" id="vf-strava-btn"><span class="vf-strava-dot" aria-hidden="true"></span>${words('Hubungkan Strava', 'Connect Strava')}</button>`;
   stravaSlot.hidden = false;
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
   stravaSlot.hidden = true;
  }
 };

 if (apiFn) {
  (async () => {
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
    latestBundle = fresh;
    hydrateActivityFromBundle(day, fresh);
    renderWearable();
    renderHistory();
    if (status?.strava) renderStravaControl(status.strava);
    else renderStravaControl({connected: false});
   } catch {}
  })();
 }
}
