import {lang} from './language.js?v=menu-2';

export function confirmAction(id, en) {
  return window.confirm(lang === 'en' ? en : id);
}

export function discardInput() {
  return confirmAction('Buang perubahan yang belum disimpan?', 'Discard unsaved changes?');
}

// Called by Android before navigating back or offering to close the app.
window.vibeFuelCloseDialog = () => {
  const dialogs = [...document.querySelectorAll('dialog[open]')];
  const dialog = dialogs.at(-1);
  if (!dialog) return false;
  if (dialog.dispatchEvent(new Event('cancel', {cancelable:true}))) dialog.close();
  return true;
};
