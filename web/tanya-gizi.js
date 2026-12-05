import {api, session} from './core.js?v=menu-2';
import {lang} from './language.js?v=menu-2';

const words = (id, en) => lang === 'en' ? en : id;
const el = (tag, text = '') => {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
};

const styles = el('link');
styles.rel = 'stylesheet';
styles.href = new URL('./nutrition-chat.css?v=v2-4', import.meta.url).href;
document.head.append(styles);

function bubble(role, author, text, sources = []) {
  const item = el('article');
  item.className = 'chat-line ' + role;
  item.append(el('small', author));
  text.split(/\n\s*\n/).filter(Boolean).forEach(part => item.append(el('p', part)));
  for (const source of sources) {
    const para = el('p');
    para.className = 'chat-source';
    if (source.url) {
      const link = el('a', source.name + ' ↗');
      link.href = source.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      para.append(link);
    } else {
      para.textContent = source.name;
    }
    item.append(para);
  }
  return item;
}

const launch = el('button');
launch.className = 'round nutrition-launcher';
launch.type = 'button';
launch.setAttribute('aria-haspopup', 'dialog');
launch.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"><path d="M20.5 11.5a8.5 8.5 0 0 1-8.5 8.5c-1.2 0-2.5-.2-3.5-.7L4 20.5l1.2-4.3a8.5 8.5 0 1 1 15.3-4.7Z"/><path d="M8 10h8M8 13.5h5"/></svg>';
const refresh = () => {
  launch.title = words('Tanya gizi', 'Nutrition chat');
  launch.setAttribute('aria-label', launch.title);
};
refresh();
new MutationObserver(refresh).observe(document.documentElement, {attributes:true, attributeFilter:['lang']});

let activeDialog;
export function setChatAvailable(available) {
  if (available && session()?.access_token) {
    if (!launch.isConnected) document.querySelector('.header-tools')?.prepend(launch);
    return;
  }
  launch.remove();
  activeDialog?.remove();
  activeDialog = undefined;
}

// Automatically show Tanya Gizi ONLY when authenticated (hidden on login/register page).
const account = document.querySelector('#account');
const syncAccount = () => setChatAvailable(Boolean(account?.querySelector('.profile-icon') && session()?.access_token));
if (account) new MutationObserver(syncAccount).observe(account, {childList:true});
syncAccount();

launch.onclick = () => {
  if (!launch.isConnected || !session()?.access_token || activeDialog?.open) return;
  const dialog = el('dialog');
  activeDialog = dialog;
  dialog.className = 'nutrition-chat';
  const header = el('div');
  header.className = 'rowline';
  const heading = el('h2', launch.title);
  heading.id = 'nutrition-chat-title';
  dialog.setAttribute('aria-labelledby', heading.id);
  const close = el('button', words('Tutup', 'Close'));
  close.className = 'ghost';
  close.onclick = () => dialog.close();
  header.append(heading, close);
  dialog.append(header);

  const history = [];
  const log = el('div');
  log.className = 'chat-log';
  log.setAttribute('role', 'log');
  const note = el('p', words(
    'Pesan dan konteks percakapan dikirim ke penyedia AI yang dikonfigurasi. Hindari data identitas pribadi.',
    'Your messages and recent conversation are sent to the configured AI provider. Leave out identifying details.'
  ));
  note.className = 'fine';

  const form = el('form');
  const ctxLabel = el('label');
  ctxLabel.className = 'check';
  const ctxCheck = document.createElement('input');
  ctxCheck.type = 'checkbox';
  ctxCheck.checked = true;
  const ctxSpan = el('span', words(
    'Sertakan ringkasan kalori & makro hari ini agar jawaban lebih personal',
    'Include today’s calorie & macro summary for tailored advice'
  ));
  ctxLabel.append(ctxCheck, ctxSpan);

  const label = el('label', words('Pertanyaan Anda', 'Your question'));
  label.className = 'field';
  const input = el('textarea');
  input.maxLength = 800;
  input.required = true;
  input.rows = 2;
  input.placeholder = words('Contoh: Rekomendasi makan malam untuk sisa kaloriku hari ini?', 'Example: Dinner ideas for my remaining calories today?');
  label.append(input);

  const send = el('button', words('Kirim', 'Send'));
  send.type = 'submit';
  send.className = 'btn';
  form.append(ctxLabel, label, send);

  const status = el('p');
  status.setAttribute('role', 'status');
  dialog.append(note, log, form, status);
  document.body.append(dialog);
  dialog.addEventListener('close', () => {
    dialog.remove();
    if (activeDialog === dialog) activeDialog = undefined;
  }, {once:true});
  dialog.showModal();
  input.focus();

  form.onsubmit = async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question || send.disabled) return;
    send.disabled = true;
    input.readOnly = true;
    status.textContent = words('Menyusun jawaban…', 'Preparing answer…');
    try {
      const result = await api('/chat', 'POST', {
        question,
        history: history.slice(-6),
        language: lang,
        include_context: ctxCheck.checked,
      });
      if (!dialog.isConnected) return;
      log.append(
        bubble('from-user', words('Anda', 'You'), question),
        bubble('from-bot', 'MacroMate', result.text, result.sources || [])
      );
      history.push({role:'user', content:question}, {role:'assistant', content:result.text});
      input.value = '';
      status.textContent = '';
      log.scrollTop = log.scrollHeight;
    } catch (err) {
      if (dialog.isConnected) status.textContent = err.message;
    } finally {
      send.disabled = false;
      input.readOnly = false;
      if (dialog.isConnected) input.focus();
    }
  };
};
