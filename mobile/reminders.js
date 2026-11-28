const ID='macromate-intake';
const CHANNEL='intake-reminders';

export async function requestReminderPermission(notifications,platform,english){
 if(platform==='android'){
  await notifications.setNotificationChannelAsync(CHANNEL,{
   name:english?'Daily intake':'Asupan harian',importance:notifications.AndroidImportance.DEFAULT
  });
 }
 const permission=await notifications.requestPermissionsAsync();
 return permission.granted;
}

export async function syncScheduledReminder(notifications,msg){
 const all=await notifications.getAllScheduledNotificationsAsync();
 const existing=all.find(r=>r.identifier===ID);
 const timestamp=msg.at?Date.parse(msg.at):NaN;
 const delay=timestamp-Date.now();
 const allowed=delay>0&&delay<=24*60*60*1000&&(await notifications.getPermissionsAsync()).granted;
 const english=msg.language==='en';
 const key=String(timestamp)+(english?'en':'id');
 if(allowed&&existing?.content.data?.scheduleKey===key)return;
 if(existing)await notifications.cancelScheduledNotificationAsync(ID);
 if(!allowed)return;
 await notifications.scheduleNotificationAsync({
  identifier:ID,
  content:{title:english?'Daily journal reminder':'Pengingat jurnal harian',
   body:english?'Open VibeFuel to review today’s logged intake.':'Buka VibeFuel untuk memeriksa catatan asupan hari ini.',
   data:{scheduleKey:key}},
  trigger:{type:notifications.SchedulableTriggerInputTypes.DATE,date:new Date(timestamp),channelId:CHANNEL}
 });
}
