import React,{useEffect,useRef,useState} from 'react';
import {Alert,BackHandler,Linking,Platform,StatusBar,StyleSheet,Text,TouchableOpacity,View} from 'react-native';
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context';
import {WebView} from 'react-native-webview';
import * as Picker from 'expo-image-picker';
import * as Manipulator from 'expo-image-manipulator';

import {useVoice} from './voice';
import {requestReminderPermission,syncScheduledReminder} from './reminders';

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
 const backPending=useRef(0),backSequence=useRef(0),exitPrompt=useRef(false),backTimer=useRef(null);
 const handleVoice=useVoice(web);
 const reminderQueue=useRef(Promise.resolve());
 const [language,setLanguage]=useState('id');
 const [attempt,setAttempt]=useState(0),[error,setError]=useState('');
 function finishBack(){
  if(canBack.current && web.current){web.current.goBack();return}
  if(exitPrompt.current)return;
  exitPrompt.current=true;
  const reset=()=>{exitPrompt.current=false};
  const en=language==='en';
  Alert.alert(en?'Leave VibeFuel?':'Keluar dari VibeFuel?',
   en?'Leave the app now? Unsaved edits may be lost.':'Tutup aplikasi sekarang? Isian yang belum disimpan bisa hilang.',[
    {text:en?'Cancel':'Batal',style:'cancel',onPress:reset},
    {text:en?'Exit':'Keluar',onPress:()=>{reset();BackHandler.exitApp()}}
   ],{cancelable:true,onDismiss:reset});
 }
 useEffect(()=>{
  if(Platform.OS!=='android')return;
  const sub=BackHandler.addEventListener('hardwareBackPress',()=>{
    if(exitPrompt.current||backPending.current)return true;
    if(!web.current||error){finishBack();return true}
    const request=++backSequence.current;
    backPending.current=request;
    backTimer.current=setTimeout(()=>{if(backPending.current===request){backPending.current=0;finishBack()}},1500);
    web.current.injectJavaScript(`(function(){
      window.ReactNativeWebView.postMessage(JSON.stringify({action:'back-start',request:${request}}));
      var handled=window.vibeFuelCloseDialog ? window.vibeFuelCloseDialog() : false;
      window.ReactNativeWebView.postMessage(JSON.stringify({action:'back-result',request:${request},handled:handled}));
    })();true;`);
    return true;
  });return ()=>{sub.remove();clearTimeout(backTimer.current);backPending.current=0};
 },[language,error]);
 function publish(detail){
  web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("rasa-camera",{detail:'+JSON.stringify(detail)+'}));true;');
 }
 async function message({nativeEvent}){
  let msg;
  try{if(new URL(nativeEvent.url).origin!==origin)return;msg=JSON.parse(nativeEvent.data)}catch{return}
  if(msg.action==='back-start' && msg.request===backPending.current){clearTimeout(backTimer.current);return}
  if(msg.action==='back-result'){
   if(msg.request!==backPending.current)return;
   clearTimeout(backTimer.current);
   if(!msg.handled)finishBack();
   backPending.current=0;
   return;
  }
  if(msg.action==='language'&&['id','en'].includes(msg.language)){setLanguage(msg.language);return}
  if(msg.action==='calorie-milestone'){
   try{
    const notifications=require('expo-notifications');
    if(!(await notifications.getPermissionsAsync()).granted)return;
    notifications.setNotificationHandler({handleNotification:async()=>({
     shouldShowBanner:true,shouldShowList:true,shouldShowAlert:true,shouldPlaySound:false,shouldSetBadge:false
    })});
    await notifications.scheduleNotificationAsync({content:{title:'VibeFuel',body:String(msg.text).slice(0,180)},trigger:null});
   }catch{/* The journal still displays the milestone. */}
   return;
  }
  if(msg.action==='reminder-permission'||msg.action==='sync-reminder'){
   const run=async()=>{
    const notifications=require('expo-notifications');
    if(msg.action==='sync-reminder'){await syncScheduledReminder(notifications,msg);return}
    const granted=await requestReminderPermission(notifications,Platform.OS,msg.language==='en');
    return granted;
   };
   const result=reminderQueue.current.then(run);
   reminderQueue.current=result.catch(()=>{});
   if(msg.action==='reminder-permission'){
    const granted=await result.catch(()=>false);
    const detail=JSON.stringify({request:msg.request,granted});
    web.current?.injectJavaScript('window.dispatchEvent(new CustomEvent("macromate-reminder-permission",{detail:'+detail+'}));true;');
   }
   return;
  }
  if(msg.action==='voice'||msg.action==='cancel-voice'){await handleVoice(msg);return}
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
   const recipeLink=(u.origin==='https://www.google.com' && u.pathname==='/search') ||
    (u.origin==='https://www.youtube.com' && ['/results','/watch'].includes(u.pathname));
   const healthSource = (u.origin==='https://www.who.int' && u.pathname==='/news-room/fact-sheets/detail/healthy-diet') ||
    (u.origin==='https://www.nhs.uk' && u.pathname==='/conditions/malnutrition/') ||
    (u.origin==='https://pubmed.ncbi.nlm.nih.gov' && /^\/\d+\/$/.test(u.pathname));
   if(recipeLink || healthSource || u.origin==='https://doi.org')Linking.openURL(u.href).catch(()=>{});
  }catch{}
  return false;
 }
 const offline=!origin||error;
 return h(SafeAreaView,{style:style.fill},
   h(StatusBar,{barStyle:'dark-content',backgroundColor:'#f8f8f1'}),
   offline?h(View,{style:style.center},h(Text,{style:style.title},'VibeFuel'),
     h(Text,{style:style.body},language==='en'?(origin?'Cannot reach the journal server. Check your connection and try again.':'Set EXPO_PUBLIC_SERVER_URL to your VibeFuel server and reopen the app.'):origin?'Server jurnal belum terjangkau. Periksa koneksi lalu coba lagi.':'Atur EXPO_PUBLIC_SERVER_URL ke alamat server VibeFuel, lalu buka ulang aplikasi.'),
     origin?h(TouchableOpacity,{style:style.button,onPress:()=>{setError('');setAttempt(n=>n+1)}},h(Text,{style:{color:'white'}},language==='en'?'Try again':'Coba lagi')):null)
   :h(WebView,{key:attempt,ref:web,source:{uri:origin+'/'},onMessage:message,
     onNavigationStateChange:s=>{canBack.current=s.canGoBack},onShouldStartLoadWithRequest:navigate,
     originWhitelist:['http://*','https://*'],setSupportMultipleWindows:false,javaScriptCanOpenWindowsAutomatically:false,
     allowFileAccess:false,allowFileAccessFromFileURLs:false,allowUniversalAccessFromFileURLs:false,
     onError:()=>setError('offline'),style:style.fill}));
}
export default function App(){return h(SafeAreaProvider,null,h(Journal))}
