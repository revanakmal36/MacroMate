import React,{useEffect,useRef,useState} from 'react';
import {BackHandler,Linking,Platform,StatusBar,StyleSheet,Text,TouchableOpacity,View} from 'react-native';
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context';
import {WebView} from 'react-native-webview';
import * as Picker from 'expo-image-picker';
import * as Manipulator from 'expo-image-manipulator';

const h=React.createElement;
const configured=process.env.EXPO_PUBLIC_SERVER_URL||'';
function getOrigin(){
  try{
    const u=new URL(configured);
    if(u.protocol==='https:'||(__DEV__&&u.protocol==='http:'))return u.origin;
  }catch{}
  return '';
}
const origin=getOrigin();
const style=StyleSheet.create({
  fill:{flex:1,backgroundColor:'#f8f8f1'},center:{flex:1,justifyContent:'center',padding:32,gap:14},
  title:{fontSize:31,color:'#233c30',fontWeight:'700'},body:{fontSize:16,color:'#425948'},
  button:{borderRadius:24,alignSelf:'flex-start',paddingHorizontal:22,paddingVertical:12,backgroundColor:'#233c30'}
});
function Journal(){
 const web=useRef(null),inCamera=useRef(false),canBack=useRef(false);
 const [attempt,setAttempt]=useState(0),[error,setError]=useState('');
 useEffect(()=>{
  if(Platform.OS!=='android')return;
  const sub=BackHandler.addEventListener('hardwareBackPress',()=>{
    if(canBack.current&&web.current){web.current.goBack();return true}return false;
  });return ()=>sub.remove();
 },[]);
 function publish(detail){
  web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("rasa-camera",{detail:'+JSON.stringify(detail)+'}));true;');
 }
 async function message({nativeEvent}){
  let msg;
  try{if(new URL(nativeEvent.url).origin!==origin)return;msg=JSON.parse(nativeEvent.data)}catch{return}
  if(msg.action!=='photo'||!['camera','gallery'].includes(msg.source)||inCamera.current)return;
  inCamera.current=true;
  try{
    const camera=msg.source==='camera';
    if(camera&&!(await Picker.requestCameraPermissionsAsync()).granted){publish({error:'Izin kamera diperlukan untuk mengambil foto.'});return}
    const opts={mediaTypes:['images'],quality:0.85};
    const result=camera?await Picker.launchCameraAsync(opts):await Picker.launchImageLibraryAsync(opts);
    if(result.canceled)return;
    const img=result.assets[0];
    const actions=Math.max(img.width,img.height)>800?[{resize:img.width>=img.height?{width:800}:{height:800}}]:[];
    const small=await Manipulator.manipulateAsync(img.uri,actions,{compress:0.8,format:Manipulator.SaveFormat.JPEG,base64:true});
    publish({base64:small.base64});
  }catch{publish({error:'Foto gagal dibaca. Coba lagi atau pilih gambar lain.'})}
  finally{inCamera.current=false}
 }
 function navigate(req){
  if(req.url==='about:blank')return false;
  try{const u=new URL(req.url);if(u.origin===origin)return true;
   if(u.protocol==='https:'&&u.hostname==='doi.org')Linking.openURL(u.href).catch(()=>{});
  }catch{}
  return false;
 }
 const offline=!origin||error;
 return h(SafeAreaView,{style:style.fill},
   h(StatusBar,{barStyle:'dark-content',backgroundColor:'#f8f8f1'}),
   offline?h(View,{style:style.center},h(Text,{style:style.title},'MacroMate'),
     h(Text,{style:style.body},origin?'Server jurnal belum terjangkau. Periksa koneksi lalu coba lagi.':'Atur EXPO_PUBLIC_SERVER_URL ke alamat server MacroMate, lalu buka ulang aplikasi.'),
     origin?h(TouchableOpacity,{style:style.button,onPress:()=>{setError('');setAttempt(n=>n+1)}},h(Text,{style:{color:'white'}},'Coba lagi')):null)
   :h(WebView,{key:attempt,ref:web,source:{uri:origin+'/'},onMessage:message,
     onNavigationStateChange:s=>{canBack.current=s.canGoBack},onShouldStartLoadWithRequest:navigate,
     originWhitelist:['http://*','https://*'],setSupportMultipleWindows:false,javaScriptCanOpenWindowsAutomatically:false,
     allowFileAccess:false,allowFileAccessFromFileURLs:false,allowUniversalAccessFromFileURLs:false,
     onError:()=>setError('offline'),style:style.fill}));
}
export default function App(){return h(SafeAreaProvider,null,h(Journal))}
