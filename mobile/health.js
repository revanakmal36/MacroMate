import {Platform} from 'react-native';

function loadHealthConnect() {
  if (Platform.OS !== 'android') return null;
  try {
    return require('react-native-health-connect');
  } catch {
    return null;
  }
}

function loadHealthKit() {
  if (Platform.OS !== 'ios') return null;
  try {
    const mod = require('@kingstinct/react-native-healthkit');
    return mod?.default || mod;
  } catch {
    return null;
  }
}

function localDateIso(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function dayRange(dateStr) {
  const target = /^\d{4}-\d{2}-\d{2}$/.test(String(dateStr || '')) ? String(dateStr) : localDateIso();
  const [y, m, d] = target.split('-').map(Number);
  const start = new Date(y, m - 1, d, 0, 0, 0, 0);
  const end = new Date(y, m - 1, d, 23, 59, 59, 999);
  const sleepStart = new Date(start.getTime() - 12 * 3600 * 1000);
  return {
    date: target,
    start,
    end,
    sleepStart,
    startIso: start.toISOString(),
    endIso: end.toISOString(),
    sleepStartIso: sleepStart.toISOString(),
  };
}

// Android Health Connect ExerciseType IDs -> readable labels
const HC_EXERCISE_NAMES = {
  2: 'Badminton',
  4: 'Basket',
  8: 'Bersepeda',
  9: 'Sepeda statis',
  10: 'Calisthenics',
  11: 'Home workout',
  16: 'Tari / Zumba',
  29: 'Futsal / Sepak bola',
  32: 'Golf',
  35: 'HIIT',
  37: 'Hiking',
  44: 'Bela diri',
  53: 'Pilates',
  56: 'Lari',
  57: 'Lari treadmill',
  70: 'Latihan kekuatan',
  73: 'Renang',
  74: 'Renang kolam',
  76: 'Tenis meja',
  77: 'Tenis',
  78: 'Voli',
  79: 'Jalan cepat',
  80: 'Latihan beban',
  81: 'Latihan beban',
  83: 'Yoga',
};

// Apple HKWorkoutActivityType IDs -> readable labels
const HK_WORKOUT_NAMES = {
  13: 'Bersepeda',
  16: 'Elliptical',
  20: 'Latihan kekuatan',
  24: 'Hiking',
  37: 'Lari',
  46: 'Renang',
  50: 'Latihan beban',
  52: 'Jalan cepat',
  57: 'Yoga',
  58: 'Pilates',
  63: 'HIIT',
  66: 'Badminton',
  6: 'Basket',
  41: 'Futsal / Sepak bola',
};

export async function getHealthStatus(language = 'id') {
  const en = language !== 'id';
  if (Platform.OS === 'android') {
    const hc = loadHealthConnect();
    if (!hc) {
      return {
        ok: true,
        available: false,
        platform: 'android',
        provider: 'health_connect',
        label: 'Health Connect',
        reason: 'native_module_missing',
        message: en
          ? 'Health Connect requires a rebuilt VibeFuel Android APK (EAS build).'
          : 'Health Connect memerlukan build ulang APK VibeFuel (EAS build).',
      };
    }
    try {
      const status = typeof hc.getSdkStatus === 'function' ? await hc.getSdkStatus() : 3;
      const available = status === 3 || status === hc.SdkAvailabilityStatus?.SDK_AVAILABLE;
      const needsUpdate = status === 2 || status === hc.SdkAvailabilityStatus?.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED;
      return {
        ok: true,
        available,
        platform: 'android',
        provider: 'health_connect',
        label: 'Health Connect',
        reason: available ? 'ready' : (needsUpdate ? 'update_required' : 'unavailable'),
        message: available
          ? ''
          : (needsUpdate
              ? (en ? 'Install or update Google Health Connect from Play Store.' : 'Pasang atau perbarui Google Health Connect dari Play Store.')
              : (en ? 'Health Connect is unavailable on this Android device.' : 'Health Connect tidak tersedia di perangkat Android ini.')),
      };
    } catch (err) {
      return {
        ok: true,
        available: false,
        platform: 'android',
        provider: 'health_connect',
        label: 'Health Connect',
        reason: 'error',
        message: String(err?.message || (en ? 'Health Connect check failed.' : 'Gagal memeriksa Health Connect.')),
      };
    }
  }

  if (Platform.OS === 'ios') {
    const hk = loadHealthKit();
    if (!hk) {
      return {
        ok: true,
        available: false,
        platform: 'ios',
        provider: 'apple_health',
        label: 'Apple Health',
        reason: 'native_module_missing',
        message: en
          ? 'Apple Health requires a rebuilt VibeFuel iOS app (EAS build).'
          : 'Apple Health memerlukan build ulang aplikasi iOS VibeFuel (EAS build).',
      };
    }
    try {
      const available = typeof hk.isHealthDataAvailable === 'function' ? await hk.isHealthDataAvailable() : true;
      return {
        ok: true,
        available: Boolean(available),
        platform: 'ios',
        provider: 'apple_health',
        label: 'Apple Health',
        reason: available ? 'ready' : 'unavailable',
        message: available ? '' : (en ? 'Apple Health is not available on this device.' : 'Apple Health tidak tersedia di perangkat ini.'),
      };
    } catch (err) {
      return {
        ok: true,
        available: false,
        platform: 'ios',
        provider: 'apple_health',
        label: 'Apple Health',
        reason: 'error',
        message: String(err?.message || (en ? 'Apple Health check failed.' : 'Gagal memeriksa Apple Health.')),
      };
    }
  }

  return {ok: true, available: false, platform: Platform.OS, provider: 'none', label: '', reason: 'unsupported'};
}

async function syncAndroidHealthConnect(range, requestPermissions, en) {
  const hc = loadHealthConnect();
  if (!hc) {
    return {
      ok: false,
      reason: 'native_module_missing',
      error: en
        ? 'Health Connect native module is not linked in this build yet. Rebuild APK via EAS.'
        : 'Modul Health Connect belum terpasang di APK ini. Lakukan build ulang APK lewat EAS.',
    };
  }

  const initialized = await hc.initialize();
  if (!initialized) {
    return {
      ok: false,
      reason: 'init_failed',
      error: en ? 'Could not initialize Google Health Connect.' : 'Gagal menginisialisasi Google Health Connect.',
    };
  }

  if (typeof hc.getSdkStatus === 'function') {
    const sdk = await hc.getSdkStatus();
    if (sdk !== 3 && sdk !== hc.SdkAvailabilityStatus?.SDK_AVAILABLE) {
      return {
        ok: false,
        reason: 'unavailable',
        error: en
          ? 'Please install or update Google Health Connect from Google Play Store.'
          : 'Silakan pasang atau perbarui Google Health Connect dari Play Store.',
      };
    }
  }

  const perms = [
    {accessType: 'read', recordType: 'Steps'},
    {accessType: 'read', recordType: 'Distance'},
    {accessType: 'read', recordType: 'ActiveCaloriesBurned'},
    {accessType: 'read', recordType: 'TotalCaloriesBurned'},
    {accessType: 'read', recordType: 'ExerciseSession'},
    {accessType: 'read', recordType: 'SleepSession'},
    {accessType: 'read', recordType: 'RestingHeartRate'},
    {accessType: 'read', recordType: 'HeartRateVariabilityRmssd'},
  ];

  if (requestPermissions && typeof hc.requestPermission === 'function') {
    const granted = await hc.requestPermission(perms);
    if (Array.isArray(granted) && granted.length === 0) {
      return {
        ok: false,
        reason: 'denied',
        error: en ? 'Health Connect permission was not granted.' : 'Izin baca Health Connect belum diberikan.',
      };
    }
  }

  const filter = {operator: 'between', startTime: range.startIso, endTime: range.endIso};
  const sleepFilter = {operator: 'between', startTime: range.sleepStartIso, endTime: range.endIso};

  // 1. Steps (prefer aggregateRecord to deduplicate phone + watch)
  let steps = null;
  try {
    if (typeof hc.aggregateRecord === 'function') {
      const agg = await hc.aggregateRecord({recordType: 'Steps', timeRangeFilter: filter});
      if (agg && typeof agg.COUNT_TOTAL === 'number') steps = Math.round(agg.COUNT_TOTAL);
    }
  } catch {}
  if (steps === null) {
    try {
      const res = await hc.readRecords('Steps', {timeRangeFilter: filter});
      const recs = Array.isArray(res?.records) ? res.records : (Array.isArray(res) ? res : []);
      if (recs.length) steps = Math.round(recs.reduce((s, r) => s + (Number(r.count) || 0), 0));
    } catch {}
  }

  // 2. Active Calories
  let active_kcal = null;
  try {
    if (typeof hc.aggregateRecord === 'function') {
      const agg = await hc.aggregateRecord({recordType: 'ActiveCaloriesBurned', timeRangeFilter: filter});
      const v = agg?.ACTIVE_CALORIES_TOTAL?.inKilocalories;
      if (typeof v === 'number' && v >= 0) active_kcal = Math.round(v);
    }
  } catch {}
  if (active_kcal === null) {
    try {
      const res = await hc.readRecords('ActiveCaloriesBurned', {timeRangeFilter: filter});
      const recs = Array.isArray(res?.records) ? res.records : (Array.isArray(res) ? res : []);
      if (recs.length) {
        active_kcal = Math.round(recs.reduce((s, r) => s + (Number(r.energy?.inKilocalories) || 0), 0));
      }
    } catch {}
  }

  // 3. Sleep hours (overnight window)
  let sleep_hours = null;
  try {
    const res = await hc.readRecords('SleepSession', {timeRangeFilter: sleepFilter});
    const recs = Array.isArray(res?.records) ? res.records : (Array.isArray(res) ? res : []);
    if (recs.length) {
      let totalMs = 0;
      for (const r of recs) {
        const s = Date.parse(r.startTime);
        const e = Date.parse(r.endTime);
        if (!Number.isNaN(s) && !Number.isNaN(e) && e > s) totalMs += (e - s);
      }
      if (totalMs > 0) sleep_hours = Number(Math.min(24, totalMs / 3600000).toFixed(2));
    }
  } catch {}

  // 4. Resting Heart Rate
  let resting_hr = null;
  try {
    const res = await hc.readRecords('RestingHeartRate', {timeRangeFilter: filter});
    const recs = Array.isArray(res?.records) ? res.records : (Array.isArray(res) ? res : []);
    if (recs.length) {
      const latest = recs[recs.length - 1];
      const bpm = Number(latest?.beatsPerMinute);
      if (bpm >= 25 && bpm <= 180) resting_hr = Number(bpm.toFixed(1));
    }
  } catch {}

  // 5. HRV (RMSSD ms)
  let hrv_ms = null;
  try {
    const res = await hc.readRecords('HeartRateVariabilityRmssd', {timeRangeFilter: filter});
    const recs = Array.isArray(res?.records) ? res.records : (Array.isArray(res) ? res : []);
    if (recs.length) {
      const latest = recs[recs.length - 1];
      const val = Number(latest?.heartRateVariabilityMillis);
      if (val >= 5 && val <= 300) hrv_ms = Number(val.toFixed(1));
    }
  } catch {}

  // 6. Exercise Sessions (30-day lookback = Health Connect default window + Strava Distance fallback + real diagnostics)
  const workouts = [];
  let sessionKcalToday = 0;
  let exercisePermMissing = false;
  let grantedTypes = [];
  let exerciseError = '';
  let stravaDistCount = 0;
  try {
    if (typeof hc.getGrantedPermissions === 'function') {
      const gp = await hc.getGrantedPermissions();
      if (Array.isArray(gp)) {
        grantedTypes = gp.map(p => p?.recordType).filter(Boolean);
        if (!grantedTypes.includes('ExerciseSession')) exercisePermMissing = true;
      }
    }
  } catch (err) {
    exerciseError = String(err?.message || '');
  }

  const monthStartIso = new Date(range.start.getTime() - 29 * 86400000).toISOString();
  const workoutFilter = {operator: 'between', startTime: monthStartIso, endTime: range.endIso};

  const readWindowKcal = async (startTime, endTime) => {
    const wf = {operator: 'between', startTime, endTime};
    let kcal = 0;
    try {
      if (typeof hc.aggregateRecord === 'function') {
        const cAgg = await hc.aggregateRecord({recordType: 'ActiveCaloriesBurned', timeRangeFilter: wf});
        const v = cAgg?.ACTIVE_CALORIES_TOTAL?.inKilocalories;
        if (typeof v === 'number' && v > 0) kcal = Math.round(v);
      }
    } catch {}
    if (kcal <= 0) {
      try {
        const cRes = await hc.readRecords('ActiveCaloriesBurned', {timeRangeFilter: wf});
        const cRecs = Array.isArray(cRes?.records) ? cRes.records : (Array.isArray(cRes) ? cRes : []);
        if (cRecs.length) kcal = Math.round(cRecs.reduce((acc, rec) => acc + (Number(rec.energy?.inKilocalories) || 0), 0));
      } catch {}
    }
    if (kcal <= 0) {
      try {
        if (typeof hc.aggregateRecord === 'function') {
          const tAgg = await hc.aggregateRecord({recordType: 'TotalCaloriesBurned', timeRangeFilter: wf});
          const v = tAgg?.ENERGY_TOTAL?.inKilocalories;
          if (typeof v === 'number' && v > 0) kcal = Math.round(v);
        }
      } catch {}
    }
    return kcal;
  };

  try {
    const res = await hc.readRecords('ExerciseSession', {timeRangeFilter: workoutFilter});
    const recs = Array.isArray(res?.records) ? res.records : (Array.isArray(res) ? res : []);
    for (const r of recs.slice(0, 30)) {
      const s = Date.parse(r.startTime);
      const e = Date.parse(r.endTime);
      if (Number.isNaN(s) || Number.isNaN(e) || e <= s) continue;
      const durMin = Math.max(1, Number(((e - s) / 60000).toFixed(1)));
      const label = (r.title && String(r.title).trim()) || HC_EXERCISE_NAMES[r.exerciseType] || 'Latihan Health Connect';
      const sessFilter = {operator: 'between', startTime: r.startTime, endTime: r.endTime};

      let distance_km = null;
      try {
        if (typeof hc.aggregateRecord === 'function') {
          const dAgg = await hc.aggregateRecord({recordType: 'Distance', timeRangeFilter: sessFilter});
          const km = dAgg?.DISTANCE?.inKilometers ?? (typeof dAgg?.DISTANCE?.inMeters === 'number' ? dAgg.DISTANCE.inMeters / 1000 : null);
          if (typeof km === 'number' && km > 0.02) distance_km = Number(km.toFixed(2));
        }
      } catch {}
      if (distance_km === null) {
        try {
          const dRes = await hc.readRecords('Distance', {timeRangeFilter: sessFilter});
          const dRecs = Array.isArray(dRes?.records) ? dRes.records : (Array.isArray(dRes) ? dRes : []);
          if (dRecs.length) {
            const meters = dRecs.reduce((acc, rec) => acc + (Number(rec.distance?.inMeters) || 0), 0);
            if (meters > 20) distance_km = Number((meters / 1000).toFixed(2));
          }
        } catch {}
      }

      const sessKcal = await readWindowKcal(r.startTime, r.endTime);
      const sessDate = localDateIso(new Date(s));
      if (sessDate === range.date) sessionKcalToday += sessKcal;

      const originPkg = String(r.metadata?.dataOrigin?.packageName || r.metadata?.dataOrigin || '').toLowerCase();
      const originTag = originPkg.includes('strava') ? 'Strava' : '';
      const rawNotes = r.notes ? String(r.notes).trim().slice(0, 180) : '';
      const combinedNotes = [originTag, rawNotes].filter(Boolean).join(' · ').slice(0, 200);

      workouts.push({
        external_id: r.metadata?.id ? `hc-${r.metadata.id}` : undefined,
        activity_type: label.slice(0, 100),
        logged_date: sessDate,
        duration_min: durMin,
        active_kcal: sessKcal,
        distance_km,
        notes: combinedNotes,
      });
    }
  } catch (err) {
    exerciseError = String(err?.message || err || 'ExerciseSession read failed');
  }

  // Fallback: if Strava wrote Distance records to Health Connect without an ExerciseSession, synthesize them cleanly
  if (workouts.length === 0) {
    try {
      const dRes = await hc.readRecords('Distance', {timeRangeFilter: workoutFilter});
      const dRecs = Array.isArray(dRes?.records) ? dRes.records : (Array.isArray(dRes) ? dRes : []);
      const stravaRecs = dRecs.filter(r => {
        const pkg = String(r.metadata?.dataOrigin?.packageName || r.metadata?.dataOrigin || '').toLowerCase();
        return pkg.includes('strava');
      });
      stravaDistCount = stravaRecs.length;
      for (const r of stravaRecs.slice(0, 20)) {
        const s = Date.parse(r.startTime);
        const e = Date.parse(r.endTime);
        if (Number.isNaN(s) || Number.isNaN(e) || e <= s) continue;
        const durMin = Math.max(1, Number(((e - s) / 60000).toFixed(1)));
        const meters = Number(r.distance?.inMeters) || 0;
        if (meters < 100) continue;
        const distKm = Number((meters / 1000).toFixed(2));
        const sessKcal = await readWindowKcal(r.startTime, r.endTime);
        const sessDate = localDateIso(new Date(s));
        if (sessDate === range.date) sessionKcalToday += sessKcal;
        workouts.push({
          external_id: r.metadata?.id ? `hc-strava-${r.metadata.id}` : undefined,
          activity_type: distKm / (durMin / 60) >= 6.5 ? 'Lari' : 'Jalan cepat',
          logged_date: sessDate,
          duration_min: durMin,
          active_kcal: sessKcal,
          distance_km: distKm,
          notes: 'Strava · Health Connect',
        });
      }
    } catch {}
  }

  // Prevent double-counting today's workout active_kcal inside daily steps/wearable active_kcal
  let nonSessionActiveKcal = active_kcal;
  if (typeof nonSessionActiveKcal === 'number' && sessionKcalToday > 0) {
    nonSessionActiveKcal = Math.max(0, nonSessionActiveKcal - sessionKcalToday);
  }

  return {
    ok: true,
    source: 'health_connect',
    apk_version: '1.7.2',
    logged_date: range.date,
    steps,
    active_kcal: nonSessionActiveKcal,
    sleep_hours,
    resting_hr,
    hrv_ms,
    workouts,
    exercise_perm_missing: exercisePermMissing,
    debug: {
      granted_count: grantedTypes.length,
      has_exercise_perm: grantedTypes.includes('ExerciseSession'),
      exercise_error: exerciseError,
      strava_dist_count: stravaDistCount,
    },
  };
}

async function syncIosHealthKit(range, requestPermissions, en) {
  const hk = loadHealthKit();
  if (!hk) {
    return {
      ok: false,
      reason: 'native_module_missing',
      error: en
        ? 'Apple HealthKit native module is not linked in this build yet. Rebuild iOS via EAS.'
        : 'Modul Apple HealthKit belum terpasang di build iOS ini. Lakukan build ulang lewat EAS.',
    };
  }

  const available = typeof hk.isHealthDataAvailable === 'function' ? await hk.isHealthDataAvailable() : true;
  if (!available) {
    return {
      ok: false,
      reason: 'unavailable',
      error: en ? 'Apple Health is not available on this device.' : 'Apple Health tidak tersedia di perangkat ini.',
    };
  }

  const readTypes = [
    'HKQuantityTypeIdentifierStepCount',
    'HKQuantityTypeIdentifierActiveEnergyBurned',
    'HKQuantityTypeIdentifierRestingHeartRate',
    'HKQuantityTypeIdentifierHeartRateVariabilitySDNN',
    'HKCategoryTypeIdentifierSleepAnalysis',
    'HKWorkoutTypeIdentifier',
  ];

  if (requestPermissions && typeof hk.requestAuthorization === 'function') {
    await hk.requestAuthorization(readTypes, []);
  }

  const opts = {from: range.start, to: range.end};
  const sleepOpts = {from: range.sleepStart, to: range.end};

  // 1. Steps
  let steps = null;
  try {
    const samples = await hk.queryQuantitySamples('HKQuantityTypeIdentifierStepCount', opts);
    if (Array.isArray(samples) && samples.length) {
      steps = Math.round(samples.reduce((s, r) => s + (Number(r.quantity) || 0), 0));
    }
  } catch {}

  // 2. Active kcal
  let active_kcal = null;
  try {
    const samples = await hk.queryQuantitySamples('HKQuantityTypeIdentifierActiveEnergyBurned', opts);
    if (Array.isArray(samples) && samples.length) {
      active_kcal = Math.round(samples.reduce((s, r) => s + (Number(r.quantity) || 0), 0));
    }
  } catch {}

  // 3. Sleep hours (asleep values: 1, 3, 4, 5 in HKCategoryValueSleepAnalysis)
  let sleep_hours = null;
  try {
    const samples = await hk.queryCategorySamples('HKCategoryTypeIdentifierSleepAnalysis', sleepOpts);
    if (Array.isArray(samples) && samples.length) {
      let totalMs = 0;
      for (const r of samples) {
        const val = Number(r.value);
        if (![1, 3, 4, 5].includes(val)) continue;
        const s = Date.parse(r.startDate);
        const e = Date.parse(r.endDate);
        if (!Number.isNaN(s) && !Number.isNaN(e) && e > s) totalMs += (e - s);
      }
      if (totalMs > 0) sleep_hours = Number(Math.min(24, totalMs / 3600000).toFixed(2));
    }
  } catch {}

  // 4. Resting Heart Rate
  let resting_hr = null;
  try {
    const samples = await hk.queryQuantitySamples('HKQuantityTypeIdentifierRestingHeartRate', opts);
    if (Array.isArray(samples) && samples.length) {
      const bpm = Number(samples[samples.length - 1]?.quantity);
      if (bpm >= 25 && bpm <= 180) resting_hr = Number(bpm.toFixed(1));
    }
  } catch {}

  // 5. HRV SDNN
  let hrv_ms = null;
  try {
    const samples = await hk.queryQuantitySamples('HKQuantityTypeIdentifierHeartRateVariabilitySDNN', opts);
    if (Array.isArray(samples) && samples.length) {
      const val = Number(samples[samples.length - 1]?.quantity);
      if (val >= 5 && val <= 300) hrv_ms = Number(val.toFixed(1));
    }
  } catch {}

  // 6. Workouts
  const workouts = [];
  try {
    const samples = await hk.queryWorkoutSamples(opts);
    if (Array.isArray(samples)) {
      for (const w of samples.slice(0, 20)) {
        const durSec = Number(w.duration?.quantity ?? w.duration ?? 0);
        if (durSec <= 0) continue;
        const durMin = Math.max(1, Number((durSec / 60).toFixed(1)));
        const kcal = Math.max(0, Number(w.totalEnergyBurned?.quantity ?? 0));
        const distM = Number(w.totalDistance?.quantity ?? 0);
        const distKm = distM > 0 ? Number((distM / 1000).toFixed(2)) : null;
        const label = HK_WORKOUT_NAMES[w.workoutActivityType] || 'Latihan Apple Health';
        workouts.push({
          external_id: w.uuid ? `ah-${w.uuid}` : undefined,
          activity_type: label,
          logged_date: range.date,
          duration_min: durMin,
          active_kcal: Number(kcal.toFixed(1)),
          distance_km: distKm,
          notes: '',
        });
      }
    }
  } catch {}

  return {
    ok: true,
    source: 'apple_health',
    logged_date: range.date,
    steps,
    active_kcal,
    sleep_hours,
    resting_hr,
    hrv_ms,
    workouts,
  };
}

export async function syncHealthData({date, requestPermissions = true, language = 'id'} = {}) {
  const en = language !== 'id';
  const range = dayRange(date);
  try {
    if (Platform.OS === 'android') {
      return await syncAndroidHealthConnect(range, requestPermissions, en);
    }
    if (Platform.OS === 'ios') {
      return await syncIosHealthKit(range, requestPermissions, en);
    }
    return {
      ok: false,
      reason: 'unsupported',
      error: en ? 'Native health sync is only available on Android and iOS.' : 'Sinkronisasi kesehatan hanya tersedia di Android dan iOS.',
    };
  } catch (err) {
    return {
      ok: false,
      reason: 'error',
      error: String(err?.message || (en ? 'Health sync failed. Please try again.' : 'Sinkronisasi kesehatan gagal. Coba lagi.')),
    };
  }
}

export async function openHealthSettings() {
  if (Platform.OS !== 'android') return false;
  const hc = loadHealthConnect();
  try {
    if (hc && typeof hc.openHealthConnectSettings === 'function') {
      await hc.openHealthConnectSettings();
      return true;
    }
  } catch {}
  return false;
}
