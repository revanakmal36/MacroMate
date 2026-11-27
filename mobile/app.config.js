const local = process.env.RASA_LOCAL_HTTP === '1';
module.exports = {
  name:'MacroMate', slug:'rasa-jurnal', version:'1.0.0', orientation:'portrait',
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
