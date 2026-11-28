import {lang} from './language.js?v=menu-2';

let active;
export function confirmAction(id, en, actionID='Lanjutkan', actionEN='Continue') {
  if (active) return Promise.resolve(false);
  const previous = document.activeElement;
  const dialog = document.createElement('dialog');
  dialog.className = 'vf-confirm';
  dialog.setAttribute('aria-labelledby','vf-confirm-title');
  const heading = document.createElement('h2');
  heading.id = 'vf-confirm-title';
  heading.textContent = lang === 'en' ? en : id;
  const buttons = document.createElement('div');
  buttons.className = 'vf-confirm-actions';
  const cancel = document.createElement('button');
  cancel.type = 'button';
  cancel.className = 'ghost';
  cancel.textContent = lang === 'en' ? 'Cancel' : 'Batal';
  const proceed = document.createElement('button');
  proceed.type = 'button';
  proceed.className = 'btn';
  proceed.textContent = lang === 'en' ? actionEN : actionID;
  buttons.append(cancel, proceed);
  dialog.append(heading, buttons);
  document.body.append(dialog);
  active = dialog;
  return new Promise(resolve => {
    cancel.onclick = () => dialog.close('cancel');
    proceed.onclick = () => dialog.close('accept');
    dialog.addEventListener('close', () => {
      active = undefined;
      dialog.remove();
      if (previous?.isConnected) previous.focus({preventScroll:true});
      resolve(dialog.returnValue === 'accept');
    }, {once:true});
    dialog.showModal();
    cancel.focus();
  });
}
export function discardInput() {
  return confirmAction('Buang perubahan yang belum disimpan?', 'Discard unsaved changes?', 'Buang', 'Discard');
}
window.vibeFuelCloseDialog = () => {
  if (active) { if(active.open)active.close('cancel'); return true; }
  const dialog = [...document.querySelectorAll('dialog[open]')].at(-1);
  if (!dialog) return false;
  if (dialog.dispatchEvent(new Event('cancel', {cancelable:true}))) dialog.close();
  return true;
};
