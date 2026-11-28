const local = process.env.RASA_LOCAL_HTTP === '1';
module.exports = {
  extra: {
    eas: {
      projectId: 'd2f6c6a7-90a3-41f6-a627-a707dc894b6c',
    },
  },
  name:'VibeFuel', slug:'rasa-jurnal', version:'1.0.0', orientation:'portrait',
  android:{package:'id.jurnalrasa.mobile',blockedPermissions:['android.permission.RECORD_AUDIO']},
  ios:{bundleIdentifier:'id.jurnalrasa.mobile',supportsTablet:true,infoPlist:{
    NSLocalNetworkUsageDescription:'Mengakses server jurnal di jaringan lokal Anda.',
    ...(local ? {NSAppTransportSecurity:{NSAllowsLocalNetworking:true,NSAllowsArbitraryLoadsInWebContent:true}} : {})
  }},
  plugins:[
    ['expo-image-picker',{photosPermission:'Pilih foto makanan untuk jurnal Anda.',cameraPermission:'Ambil foto makanan untuk jurnal Anda.',microphonePermission:false}],
    ['expo-build-properties',{android:{usesCleartextTraffic:local}}]
  ]
};

// Ikon launcher VibeFuel
const previousConfig = module.exports;
function withVibeFuelIcon(config) {
  if (config.expo) return {...config, expo: withVibeFuelIcon(config.expo)};
  const icon = './assets/vibefuel/icon.png';
  const android = config.android || {};
  return {
    ...config, icon,
    android: {
      ...android, icon,
      adaptiveIcon: {
        ...android.adaptiveIcon,
        foregroundImage: './assets/vibefuel/foreground.png',
        backgroundColor: '#233C30'
      }
    }
  };
}
module.exports = typeof previousConfig === 'function'
  ? (...args) => withVibeFuelIcon(previousConfig(...args))
  : withVibeFuelIcon(previousConfig);
