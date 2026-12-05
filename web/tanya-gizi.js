import {api, session} from './core.js?v=menu-2';
import {lang} from './language.js?v=menu-2';

const words = (id, en) => lang === 'en' ? en : id;
const el = (tag, text = '') => {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
};
const launch = el('button');
launch.className = 'btn';
launch.style.cssText = 'position:fixed;bottom:calc(1rem + env(safe-area-inset-bottom));right:1rem;z-index:8';
const refresh = () => { launch.textContent = words('Tanya gizi', 'Nutrition chat'); };
refresh();
new MutationObserver(refresh).observe(document.documentElement, {attributes:true, attributeFilter:['lang']});
document.body.append(launch);

launch.onclick = () => {
  const loggedIn = Boolean(session());
  const dialog = el('dialog');
  dialog.style.cssText = 'width:min(34rem,94vw);padding:1.1rem;border:1px solid var(--line);border-radius:18px;color:var(--ink);background:var(--card)';
  const header = el('div');
  header.className = 'rowline';
  const heading = el('h2', launch.textContent);
  heading.id = 'nutrition-chat-title';
  dialog.setAttribute('aria-labelledby', heading.id);
  const close = el('button', words('Tutup','Close'));
  close.className = 'ghost';
  close.onclick = () => dialog.close();
  header.append(heading, close);
  dialog.append(header);
  const history = [];
  const log = el('div');
  log.setAttribute('role', 'log');
  log.style.cssText = 'overflow:auto;max-height:40vh;white-space:pre-wrap;overflow-wrap:anywhere';
  const note = el('p', loggedIn
    ? words('Pesan dan konteks percakapan ini dikirim ke penyedia AI yang dikonfigurasi. Hindari data identitas pribadi.',
            'Your messages and recent conversation are sent to the configured AI provider. Leave out identifying details.')
    : words('Mode tamu aktif: kamu bisa langsung bertanya soal gizi umum sebelum masuk. Masuk untuk menyertakan ringkasan kalori harianmu.',
            'Guest mode: ask general nutrition questions right away. Sign in to include your daily calorie & macro summary.'));
  note.className = 'fine';
  const form = el('form');

  let ctxCheck = null;
  if (loggedIn) {
    const ctxLabel = el('label');
    ctxLabel.className = 'check';
    ctxCheck = document.createElement('input');
    ctxCheck.type = 'checkbox';
    ctxCheck.checked = true;
    const ctxSpan = el('span', words('Sertakan ringkasan kalori & makro hari ini agar jawaban lebih personal',
      'Include today’s calorie & macro summary for tailored advice'));
    ctxLabel.append(ctxCheck, ctxSpan);
    form.append(ctxLabel);
  }

  const label = el('label', words('Pertanyaan Anda','Your question'));
  label.className = 'field';
  const input = el('textarea');
  input.maxLength = 800;
  input.required = true;
  input.rows = 2;
  input.placeholder = words('Contoh: Berapa kebutuhan protein harian untuk dewasa sehat?', 'Example: How much daily protein do healthy adults need?');
  label.append(input);
  const send = el('button', words('Kirim','Send'));
  send.type = 'submit';
  send.className = 'btn';
  form.append(label, send);
  const status = el('p');
  status.setAttribute('role', 'status');
  dialog.append(note, log, form, status);
  document.body.append(dialog);
  dialog.addEventListener('close', () => dialog.remove(), {once:true});
  dialog.showModal();
  input.focus();

  form.onsubmit = async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question || send.disabled) return;
    send.disabled = true;
    input.readOnly = true;
    status.textContent = words('Menyusun jawaban…','Preparing answer…');
    try {
      const result = await api('/chat', 'POST', {
        question,
        history: history.slice(-6),
        language: lang,
        include_context: Boolean(ctxCheck && ctxCheck.checked),
      });
      if (!dialog.isConnected) return;
      log.append(el('strong', words('Anda','You')), el('p', question), el('strong', 'MacroMate'), el('p', result.text));
      for (const source of result.sources || []) {
        const para = el('p');
        if (source.url) {
          const link = el('a', source.name);
          link.href = source.url;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          para.append(link);
        } else {
          para.textContent = source.name;
        }
        para.className = 'fine';
        log.append(para);
      }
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
