import React, {useEffect, useRef, useState} from 'react';
import ExitDialog from './ExitDialog';
import {ActivityIndicator, Animated, AppState, BackHandler, Linking, PermissionsAndroid, Platform, Share, StatusBar, StyleSheet, Text, TouchableOpacity, useColorScheme, View} from 'react-native';
import {SafeAreaProvider, SafeAreaView} from 'react-native-safe-area-context';
import {WebView} from 'react-native-webview';
import * as Picker from 'expo-image-picker';
import * as Manipulator from 'expo-image-manipulator';

import {useVoice} from './voice';
import {requestReminderPermission, syncScheduledReminder} from './reminders';
import {getHealthStatus, openHealthSettings, syncHealthData} from './health';

const h = React.createElement;
const configured = process.env.EXPO_PUBLIC_SERVER_URL || '';
function getOrigin() {
  try {
    const u = new URL(configured);
    if (u.protocol === 'https:' || (__DEV__ && u.protocol === 'http:')) return u.origin;
  } catch {}
  return '';
}
const origin = getOrigin();
const style = StyleSheet.create({
  fill: {flex: 1},
  center: {flex: 1, justifyContent: 'center', padding: 32, gap: 14},
  title: {fontSize: 31, fontWeight: '700'},
  body: {fontSize: 16},
  button: {borderRadius: 24, alignSelf: 'flex-start', paddingHorizontal: 22, paddingVertical: 12, backgroundColor: '#233c30'},
  splash: {
    ...StyleSheet.absoluteFillObject,
    justifyContent: 'center',
    alignItems: 'center',
    gap: 12,
    zIndex: 20,
  },
  brandBadge: {
    width: 58,
    height: 58,
    borderRadius: 18,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 4,
  },
  brandLetter: {fontSize: 28, fontWeight: '800'},
  splashTitle: {fontSize: 26, fontWeight: '800', letterSpacing: -0.4},
  splashSub: {fontSize: 14, opacity: 0.8},
});

function Journal() {
  const systemScheme = useColorScheme();
  const web = useRef(null), inCamera = useRef(false), inHealth = useRef(false), canBack = useRef(false);
  const backPending = useRef(0), backSequence = useRef(0), exitPrompt = useRef(false), backTimer = useRef(null);
  const lastResume = useRef(0);
  const splashOpacity = useRef(new Animated.Value(1)).current;
  const handleVoice = useVoice(web);
  const reminderQueue = useRef(Promise.resolve());
  const [language, setLanguage] = useState('id');
  const [theme, setTheme] = useState(systemScheme === 'dark' ? 'dark' : 'light');
  const [attempt, setAttempt] = useState(0), [error, setError] = useState('');
  const [booting, setBooting] = useState(true);
  const [exitVisible, setExitVisible] = useState(false);

  function hideSplash() {
    if (!booting) return;
    Animated.timing(splashOpacity, {toValue: 0, duration: 180, useNativeDriver: true}).start(() => setBooting(false));
  }

  useEffect(() => {
    if (!booting) return;
    const guard = setTimeout(hideSplash, 2200);
    return () => clearTimeout(guard);
  }, [booting, attempt]);

  function dismissExit() { exitPrompt.current = false; setExitVisible(false); }
  function finishBack() {
    if (canBack.current && web.current) { web.current.goBack(); return; }
    if (exitPrompt.current) return;
    exitPrompt.current = true;
    setExitVisible(true);
  }

  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (exitPrompt.current || backPending.current) return true;
      if (!web.current || error) { finishBack(); return true; }
      const request = ++backSequence.current;
      backPending.current = request;
      backTimer.current = setTimeout(() => { if (backPending.current === request) { backPending.current = 0; finishBack(); } }, 1500);
      web.current.injectJavaScript(`(function(){
        window.ReactNativeWebView.postMessage(JSON.stringify({action:'back-start',request:${request}}));
        var handled=window.vibeFuelCloseDialog ? window.vibeFuelCloseDialog() : false;
        window.ReactNativeWebView.postMessage(JSON.stringify({action:'back-result',request:${request},handled:handled}));
      })();true;`);
      return true;
    });
    return () => { sub.remove(); clearTimeout(backTimer.current); backPending.current = 0; };
  }, [language, error]);

  useEffect(() => {
    let prev = AppState.currentState;
    const sub = AppState.addEventListener('change', next => {
      if (prev.match(/inactive|background/) && next === 'active') {
        const now = Date.now();
        if (now - lastResume.current >= 1500) {
          lastResume.current = now;
          web.current?.injectJavaScript('window.dispatchEvent(new Event("macromate-resume"));true;');
        }
      }
      prev = next;
    });
    return () => sub.remove();
  }, []);

  function publish(detail) {
    web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("rasa-camera",{detail:' + JSON.stringify(detail) + '}));true;');
  }

  function emitHealth(eventName, detail) {
    web.current?.injectJavaScript(`window.dispatchEvent(new CustomEvent(${JSON.stringify(eventName)},{detail:${JSON.stringify(detail)}}));true;`);
  }

  async function message({nativeEvent}) {
    let msg;
    try {
      if (new URL(nativeEvent.url).origin !== origin) return;
      msg = JSON.parse(nativeEvent.data);
    } catch { return; }
    if (msg.action === 'back-start' && msg.request === backPending.current) { clearTimeout(backTimer.current); return; }
    if (msg.action === 'back-result') {
      if (msg.request !== backPending.current) return;
      clearTimeout(backTimer.current);
      if (!msg.handled) finishBack();
      backPending.current = 0;
      return;
    }
    if (msg.action === 'language' && ['id', 'en', 'zh', 'es', 'fr', 'ar', 'ja', 'ko'].includes(msg.language)) { setLanguage(msg.language); return; }
    if (msg.action === 'web-ready') { hideSplash(); return; }
    if (msg.action === 'theme' && ['light', 'dark'].includes(msg.theme)) { setTheme(msg.theme); return; }
    if (msg.action === 'share-file' && typeof msg.text === 'string') {
      try {
        await Share.share({
          title: String(msg.title || 'VibeFuel Report').slice(0, 120),
          message: msg.text,
        });
      } catch {}
      return;
    }
    if (msg.action === 'open-health-settings') { await openHealthSettings(); return; }
    if (msg.action === 'health-status') {
      const st = await getHealthStatus(msg.language || language);
      emitHealth('vibefuel-health-status', {request: msg.request, ...st});
      return;
    }
    if (msg.action === 'health-sync') {
      if (inHealth.current) {
        emitHealth('vibefuel-health-sync', {request: msg.request, ok: false, reason: 'busy', error: language !== 'id' ? 'Sync already in progress.' : 'Sinkronisasi sedang berjalan.'});
        return;
      }
      inHealth.current = true;
      try {
        const res = await syncHealthData({
          date: msg.date,
          requestPermissions: msg.requestPermissions !== false,
          language: msg.language || language,
        });
        emitHealth('vibefuel-health-sync', {request: msg.request, ...res});
      } finally {
        inHealth.current = false;
      }
      return;
    }
    if (msg.action === 'calorie-milestone') {
      try {
        const notifications = require('expo-notifications');
        if (!(await notifications.getPermissionsAsync()).granted) return;
        notifications.setNotificationHandler({
          handleNotification: async () => ({
            shouldShowBanner: true, shouldShowList: true, shouldShowAlert: true, shouldPlaySound: false, shouldSetBadge: false,
          }),
        });
        await notifications.scheduleNotificationAsync({content: {title: 'VibeFuel', body: String(msg.text).slice(0, 180)}, trigger: null});
      } catch {}
      return;
    }
    if (msg.action === 'reminder-permission' || msg.action === 'sync-reminder') {
      const run = async () => {
        const notifications = require('expo-notifications');
        if (msg.action === 'sync-reminder') { await syncScheduledReminder(notifications, msg); return; }
        return await requestReminderPermission(notifications, Platform.OS, msg.language !== 'id');
      };
      const result = reminderQueue.current.then(run);
      reminderQueue.current = result.catch(() => {});
      if (msg.action === 'reminder-permission') {
        const granted = await result.catch(() => false);
        const detail = JSON.stringify({request: msg.request, granted});
        web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("macromate-reminder-permission",{detail:' + detail + '}));true;');
      }
      return;
    }
    if (msg.action === 'camera-permission') {
      let granted = true;
      if (Platform.OS === 'android') {
        try {
          const res = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.CAMERA, {
            title: 'Izin Kamera VibeFuel',
            message: 'VibeFuel memerlukan izin kamera untuk memindai barcode, QR Code, dan foto makanan.',
            buttonPositive: 'Izinkan',
            buttonNegative: 'Tolak',
          });
          granted = res === PermissionsAndroid.RESULTS.GRANTED;
        } catch {
          granted = false;
        }
      }
      const detail = JSON.stringify({request: msg.request, granted});
      web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("macromate-camera-permission",{detail:' + detail + '}));true;');
      return;
    }
    if (msg.action === 'voice' || msg.action === 'cancel-voice') { await handleVoice(msg); return; }
    if (msg.action !== 'photo' || !['camera', 'gallery'].includes(msg.source) || inCamera.current) return;
    inCamera.current = true;
    try {
      const camera = msg.source === 'camera';
      if (camera && !(await Picker.requestCameraPermissionsAsync()).granted) {
        publish({error: 'Izin kamera diperlukan untuk mengambil foto.'});
        return;
      }
      const opts = {mediaTypes: ['images'], quality: 0.85};
      const result = camera ? await Picker.launchCameraAsync(opts) : await Picker.launchImageLibraryAsync(opts);
      if (result.canceled) return;
      const img = result.assets[0];
      const actions = Math.max(img.width, img.height) > 1024 ? [{resize: img.width >= img.height ? {width: 1024} : {height: 1024}}] : [];
      const small = await Manipulator.manipulateAsync(img.uri, actions, {compress: 0.80, format: Manipulator.SaveFormat.JPEG, base64: true});
      publish({base64: small.base64});
    } catch { publish({error: 'Foto gagal dibaca. Coba lagi atau pilih gambar lain.'}); }
    finally { inCamera.current = false; }
  }

  function navigate(req) {
    if (req.url === 'about:blank') return false;
    try {
      const u = new URL(req.url);
      if (u.origin === origin) return true;
      // Allow Strava OAuth login/authorization flow inside WebView so callback returns straight to VibeFuel
      if ((u.origin === 'https://www.strava.com' || u.origin === 'https://strava.com') && (u.pathname.startsWith('/oauth/') || u.pathname.startsWith('/login') || u.pathname.startsWith('/session'))) return true;
      const recipeLink = (u.origin === 'https://www.google.com' && u.pathname === '/search') ||
        (u.origin === 'https://www.youtube.com' && ['/results', '/watch'].includes(u.pathname));
      const healthSource = (u.origin === 'https://www.who.int' && (u.pathname === '/news-room/fact-sheets/detail/healthy-diet' || u.pathname.startsWith('/publications/'))) ||
        (u.origin === 'https://www.nhs.uk' && u.pathname === '/conditions/malnutrition/') ||
        (u.origin === 'https://pubmed.ncbi.nlm.nih.gov' && /^\/\d+\/$/.test(u.pathname));
      const companionApp = u.origin === 'https://strava-opal.vercel.app';
      const stravaSettings = (u.origin === 'https://www.strava.com' && u.pathname.startsWith('/settings'));
      if (recipeLink || healthSource || companionApp || stravaSettings || u.origin === 'https://doi.org') Linking.openURL(u.href).catch(() => {});
    } catch {}
    return false;
  }

  function retryLoad() {
    splashOpacity.setValue(1);
    setBooting(true);
    setError('');
    setAttempt(n => n + 1);
  }

  const dark = theme === 'dark';
  const bg = dark ? '#0b0c0e' : '#f6f7f5';
  const fg = dark ? '#f4f5f7' : '#111318';
  const sub = dark ? '#8e95a2' : '#6b7280';
  const accent = dark ? '#16a34a' : '#15803d';
  const accentFg = '#ffffff';
  const offline = !origin || error;

  return h(
    SafeAreaView,
    {style: [style.fill, {backgroundColor: bg}]},
    h(ExitDialog, {visible: exitVisible, english: language !== 'id', onCancel: dismissExit, onExit: () => { dismissExit(); BackHandler.exitApp(); }}),
    h(StatusBar, {barStyle: dark ? 'light-content' : 'dark-content', backgroundColor: bg}),
    offline
      ? h(
          View,
          {style: style.center},
          h(Text, {style: [style.title, {color: fg}]}, 'VibeFuel'),
          h(
            Text,
            {style: [style.body, {color: sub}]},
            language !== 'id'
              ? origin
                ? 'Cannot reach the journal server. Check your connection and try again.'
                : 'Set EXPO_PUBLIC_SERVER_URL to your VibeFuel server and reopen the app.'
              : origin
                ? 'Server jurnal belum terjangkau. Periksa koneksi lalu coba lagi.'
                : 'Atur EXPO_PUBLIC_SERVER_URL ke alamat server VibeFuel, lalu buka ulang aplikasi.'
          ),
          origin
            ? h(
                TouchableOpacity,
                {style: style.button, onPress: retryLoad},
                h(Text, {style: {color: 'white'}}, language !== 'id' ? 'Try again' : 'Coba lagi')
              )
            : null
        )
      : h(
          View,
          {style: style.fill},
          h(WebView, {
            key: attempt,
            ref: web,
            source: {uri: origin + '/'},
            onMessage: message,
            onNavigationStateChange: s => { canBack.current = s.canGoBack; },
            onShouldStartLoadWithRequest: navigate,
            onLoadProgress: ({nativeEvent}) => { if (nativeEvent.progress >= 0.7) hideSplash(); },
            onLoadEnd: hideSplash,
            onRenderProcessGone: retryLoad,
            onContentProcessDidTerminate: retryLoad,
            originWhitelist: ['http://*', 'https://*'],
            cacheEnabled: true,
            cacheMode: 'LOAD_DEFAULT',
            androidLayerType: 'hardware',
            overScrollMode: 'never',
            showsVerticalScrollIndicator: false,
            domStorageEnabled: true,
            sharedCookiesEnabled: true,
            thirdPartyCookiesEnabled: true,
            setSupportMultipleWindows: false,
            javaScriptCanOpenWindowsAutomatically: false,
            allowFileAccess: false,
            allowFileAccessFromFileURLs: false,
            allowUniversalAccessFromFileURLs: false,
            mixedContentMode: 'never',
            allowsInlineMediaPlayback: true,
            allowsAirPlayForMediaPlayback: false,
            automaticallyAdjustContentInsets: false,
            mediaCapturePermissionGrantType: 'grantIfSameHostElsePrompt',
            pullToRefreshEnabled: false,
            textZoom: 100,
            allowsBackForwardNavigationGestures: true,
            onError: () => { setBooting(false); setError('offline'); },
            style: [style.fill, {backgroundColor: bg}],
          }),
          booting
            ? h(
                Animated.View,
                {pointerEvents: 'none', style: [style.splash, {backgroundColor: bg, opacity: splashOpacity}]},
                h(View, {style: [style.brandBadge, {backgroundColor: accent}]},
                  h(Text, {style: [style.brandLetter, {color: accentFg}]}, 'V')
                ),
                h(Text, {style: [style.splashTitle, {color: fg}]}, 'VibeFuel'),
                h(Text, {style: [style.splashSub, {color: sub}]}, language !== 'id' ? 'Opening your nutrition journal…' : 'Membuka jurnal gizimu…'),
                h(ActivityIndicator, {size: 'small', color: accent, style: {marginTop: 8}})
              )
            : null
        )
  );
}

export default function App() { return h(SafeAreaProvider, null, h(Journal)); }
