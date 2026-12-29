const local = process.env.RASA_LOCAL_HTTP === '1';
module.exports = {
  extra: {
    eas: {
      projectId: 'd2f6c6a7-90a3-41f6-a627-a707dc894b6c',
    },
  },
  name: 'VibeFuel',
  slug: 'rasa-jurnal',
  version: '1.5.0',
  orientation: 'portrait',
  splash: {
    backgroundColor: '#0B0C0E',
    resizeMode: 'contain',
  },
  android: {
    package: 'id.jurnalrasa.mobile',
    versionCode: 6,
    permissions: [
      'android.permission.CAMERA',
      'android.permission.RECORD_AUDIO',
      'android.permission.MODIFY_AUDIO_SETTINGS',
    ],
  },
  ios: {
    bundleIdentifier: 'id.jurnalrasa.mobile',
    buildNumber: '6',
    supportsTablet: true,
    infoPlist: {
      NSLocalNetworkUsageDescription: 'Mengakses server jurnal di jaringan lokal Anda.',
      NSMicrophoneUsageDescription: 'Gunakan mikrofon untuk mencari bahan atau menu dengan suara.',
      NSSpeechRecognitionUsageDescription: 'Ubah ucapan Anda menjadi pencarian makanan dan menu.',
      NSCameraUsageDescription: 'Ambil foto makanan dan pindai barcode atau QR Code untuk jurnal gizi Anda.',
      NSPhotoLibraryUsageDescription: 'Pilih foto makanan dari galeri untuk dicatat di VibeFuel.',
      ...(local ? {NSAppTransportSecurity: {NSAllowsLocalNetworking: true, NSAllowsArbitraryLoadsInWebContent: true}} : {}),
    },
  },
  plugins: [
    ['expo-image-picker', {
      photosPermission: 'Pilih foto makanan untuk jurnal Anda.',
      cameraPermission: 'Ambil foto makanan untuk jurnal Anda.',
    }],
    ['expo-build-properties', {android: {usesCleartextTraffic: local}}],
  ],
};

// Ikon launcher VibeFuel
const previousConfig = module.exports;
function withVibeFuelIcon(config) {
  if (config.expo) return {...config, expo: withVibeFuelIcon(config.expo)};
  const icon = './assets/vibefuel/icon.png';
  const android = config.android || {};
  const ios = config.ios || {};
  return {
    ...config,
    icon,
    ios: {
      ...ios,
      icon,
    },
    android: {
      ...android,
      icon,
      adaptiveIcon: {
        ...android.adaptiveIcon,
        foregroundImage: './assets/vibefuel/foreground.png',
        backgroundColor: '#0B0C0E',
      },
    },
  };
}
module.exports = typeof previousConfig === 'function'
  ? (...args) => withVibeFuelIcon(previousConfig(...args))
  : withVibeFuelIcon(previousConfig);
