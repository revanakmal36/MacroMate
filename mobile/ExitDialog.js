import React from 'react';
import {Modal, View, Text, Pressable, ScrollView, StyleSheet} from 'react-native';

const h=React.createElement;
const s=StyleSheet.create({
  shade:{flex:1,justifyContent:'center',alignItems:'center',padding:20,backgroundColor:'rgba(23,51,39,0.52)'},
  card:{width:'100%',maxWidth:400,maxHeight:'85%',borderRadius:24,padding:24,backgroundColor:'#fffef9',borderWidth:1,borderColor:'#d8ded2',elevation:8},
  title:{fontFamily:'serif',fontSize:28,color:'#233c30',marginBottom:10},
  detail:{fontSize:16,lineHeight:24,color:'#55655b'},
  actions:{flexDirection:'row',flexWrap:'wrap',gap:10,marginTop:22},
  button:{flexGrow:1,minWidth:90,minHeight:46,borderRadius:24,borderWidth:1,borderColor:'#c3cdbf',justifyContent:'center',alignItems:'center',padding:9},
  primary:{backgroundColor:'#233c30',borderColor:'#233c30'},
  text:{fontSize:16,fontWeight:'600',color:'#233c30'}, light:{color:'#fffef9'}
});
export default function ExitDialog({visible,english,onCancel,onExit}){
  function button(label,onPress,primary){
    return h(Pressable,{accessibilityRole:'button',onPress,style:({pressed})=>[s.button,primary&&s.primary,pressed&&{opacity:.78}]},
      h(Text,{style:[s.text,primary&&s.light]},label));
  }
  return h(Modal,{visible,transparent:true,animationType:'fade',onRequestClose:onCancel},
    h(View,{style:s.shade},h(View,{style:s.card,accessibilityViewIsModal:true},
      h(ScrollView,{bounces:false},h(Text,{style:s.title,accessibilityRole:'header'},english?'Leave VibeFuel?':'Keluar dari VibeFuel?'),
        h(Text,{style:s.detail},english?'Unsaved changes may be lost.':'Isian yang belum disimpan bisa hilang.'),
        h(View,{style:s.actions},button(english?'Cancel':'Batal',onCancel,false),button(english?'Exit':'Keluar',onExit,true))))));
}
