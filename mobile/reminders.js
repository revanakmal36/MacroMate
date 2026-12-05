export async function requestReminderPermission(notifications, platform, isEn) {
  try {
    const {status} = await notifications.requestPermissionsAsync();
    return status === 'granted';
  } catch {
    return false;
  }
}

export async function syncScheduledReminder(notifications, msg) {
  try {
    await notifications.cancelAllScheduledNotificationsAsync();
    if (!msg.schedule_at) return;
    const triggerDate = new Date(msg.schedule_at);
    if (Number.isNaN(triggerDate.getTime()) || triggerDate <= new Date()) return;
    await notifications.scheduleNotificationAsync({
      content: {
        title: msg.language === 'en' ? 'MacroMate Reminder' : 'Pengingat MacroMate',
        body: msg.language === 'en' ? 'Remember to log your meals today.' : 'Jangan lupa lengkapi catatan makan hari ini.',
      },
      trigger: triggerDate,
    });
  } catch {}
}
