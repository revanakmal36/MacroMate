import {useEffect, useRef} from 'react';
import {PermissionsAndroid, Platform} from 'react-native';
import {requireOptionalNativeModule} from 'expo';

const speech = requireOptionalNativeModule('ExpoSpeechRecognition');

async function ensureAndroidMicPermission() {
  if (Platform.OS !== 'android') return true;
  try {
    const res = await PermissionsAndroid.request(
      PermissionsAndroid.PERMISSIONS.RECORD_AUDIO,
      {
        title: 'Izin Mikrofon VibeFuel',
        message: 'VibeFuel memerlukan izin mikrofon agar kamu bisa mencari makanan dan menu dengan suara.',
        buttonPositive: 'Izinkan',
        buttonNegative: 'Tolak',
      }
    );
    return res === PermissionsAndroid.RESULTS.GRANTED;
  } catch {
    return false;
  }
}

export function useVoice(web) {
  const active = useRef(null);
  function send(request, detail) {
    const payload = JSON.stringify({request, ...detail});
    web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("macromate-voice",{detail:' + payload + '}));true;');
  }
  useEffect(() => {
    if (!speech) return;
    const finish = detail => {
      if (active.current) {
        send(active.current, detail);
        active.current = null;
      }
    };
    const subscriptions = [
      speech.addListener('result', e => {
        if (e.isFinal && e.results?.[0]?.transcript) finish({text: e.results[0].transcript});
      }),
      speech.addListener('error', e => finish({error: e.error})),
      speech.addListener('end', () => finish({error: 'no-speech'})),
    ];
    return () => {
      subscriptions.forEach(s => s.remove());
      if (active.current) {
        active.current = null;
        speech.abort();
      }
    };
  }, []);

  return async msg => {
    if (typeof msg.request !== 'string' || msg.request.length > 80) return;
    if (msg.action === 'cancel-voice') {
      if (active.current === msg.request) {
        active.current = null;
        speech?.abort();
      }
      return;
    }
    // Always request Android RECORD_AUDIO runtime permission first so VibeFuel appears in Phone Mic Permissions.
    const micGranted = await ensureAndroidMicPermission();
    if (!micGranted) {
      send(msg.request, {error: 'not-allowed'});
      return;
    }
    if (!speech || !['id-ID', 'en-US', 'zh-CN', 'es-ES', 'fr-FR', 'ar-SA', 'ja-JP', 'ko-KR'].includes(msg.language)) {
      // Trigger WebView SpeechRecognition fallback now that Android RECORD_AUDIO permission is granted.
      send(msg.request, {error: 'unavailable'});
      return;
    }
    if (active.current) {
      send(msg.request, {error: 'busy'});
      return;
    }
    active.current = msg.request;
    try {
      const permission = await speech.requestPermissionsAsync();
      if (active.current !== msg.request) return;
      if (!permission.granted) {
        send(msg.request, {error: 'not-allowed'});
        active.current = null;
        return;
      }
      speech.start({lang: msg.language, interimResults: false, continuous: false, maxAlternatives: 1});
    } catch {
      if (active.current === msg.request) {
        active.current = null;
        send(msg.request, {error: 'unavailable'});
      }
    }
  };
}
