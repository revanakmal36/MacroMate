import {api, session} from './core.js?v=v4-2';
import {lang} from './language.js?v=v4-2';

const words = (id, en) => lang === 'en' ? en : id;
const el = (tag, text = '') => {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
};

const styles = el('link');
styles.rel = 'stylesheet';
styles.href = new URL('./nutrition-chat.css?v=v5-3-0', import.meta.url).href;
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
launch.className = 'nutrition-fab';
launch.type = 'button';
launch.setAttribute('aria-haspopup', 'dialog');
launch.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M20.5 11.5a8.5 8.5 0 0 1-8.5 8.5c-1.2 0-2.5-.2-3.5-.7L4 20.5l1.2-4.3a8.5 8.5 0 1 1 15.3-4.7Z"/><path d="M8 10h8M8 13.5h5"/></svg>';
const refresh = () => {
  launch.title = words('Tanya gizi', 'Nutrition chat');
  launch.setAttribute('aria-label', launch.title);
};
refresh();
new MutationObserver(refresh).observe(document.documentElement, {attributes:true, attributeFilter:['lang']});

let activeDialog;
export function setChatAvailable(available) {
  if (available && session()?.access_token) {
    if (!launch.isConnected) document.body.append(launch);
    return;
  }
  launch.remove();
  activeDialog?.remove();
  activeDialog = undefined;
}

// Automatically show floating bottom-right Tanya Gizi ONLY when authenticated (hidden on login page).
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
  log.append(
    bubble(
      'from-bot',
      'VibeFuel',
      words(
        'Halo! Tanyakan apa saja soal gizi, ide menu, kalori, atau olahraga. Kamu bisa chat dalam Bahasa Indonesia maupun English—aku akan otomatis mengikuti bahasamu.',
        'Hi! Ask me anything about nutrition, meal ideas, calories, or workouts. You can chat in English or Bahasa Indonesia—I’ll automatically match your language.'
      )
    )
  );

  const note = el('p', words(
    'Pesan dan konteks percakapan dikirim ke penyedia AI yang dikonfigurasi. Hindari data identitas pribadi.',
    'Your messages and recent conversation are sent to the configured AI provider. Leave out identifying details.'
  ));
  note.className = 'fine';

  const quickBar = el('div');
  quickBar.className = 'chat-chips';
  const prompts = lang === 'en'
    ? ['High-protein lunch ideas', 'Home workout routine', 'How are my macros today?']
    : ['Ide makan siang tinggi protein', 'Latihan olahraga di rumah', 'Gimana progres makro hari ini?'];

  const form = el('form');
  const ctxLabel = el('label');
  ctxLabel.className = 'check';
  const ctxCheck = document.createElement('input');
  ctxCheck.type = 'checkbox';
  ctxCheck.checked = true;
  const ctxSpan = el('span', words(
    'Sertakan kalori, makro, 10 mikronutrisi & aktivitas hari ini',
    'Include today’s calories, macros, 10 micronutrients & workouts'
  ));
  ctxLabel.append(ctxCheck, ctxSpan);

  const label = el('label', words('Pertanyaan Anda', 'Your question'));
  label.className = 'field';
  const input = el('textarea');
  input.maxLength = 800;
  input.required = true;
  input.rows = 2;
  input.placeholder = words(
    'Contoh: Rekomendasi menu makan siang atau gerakan olahraga di rumah?',
    'Example: Lunch ideas or home workout exercises?'
  );
  label.append(input);

  const send = el('button', words('Kirim', 'Send'));
  send.type = 'submit';
  send.className = 'btn';
  form.append(ctxLabel, label, send);

  const status = el('p');
  status.setAttribute('role', 'status');

  async function sendQuestion(question) {
    if (!question || send.disabled) return;
    send.disabled = true;
    input.readOnly = true;
    quickBar.hidden = true;
    status.textContent = words('Menyusun jawaban…', 'Preparing answer…');
    try {
      let activity_summary = null;
      if (ctxCheck.checked) {
        try {
          const allAct = JSON.parse(localStorage.getItem('macromate-activities-v1') || '{}');
          const d = new Date();
          const dayKey = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
          const list = Array.isArray(allAct[dayKey]) ? allAct[dayKey] : [];
          if (list.length) {
            activity_summary = {
              sessions: list.length,
              total_kcal: list.reduce((s, a) => s + (Number(a.kcal) || 0), 0),
              items: list.slice(0, 6).map(a => `${a.type || 'Workout'} ${a.duration_min || 0}m (${a.kcal || 0} kkal)`),
            };
          }
        } catch {}
      }
      const result = await api('/chat', 'POST', {
        question,
        history: history.slice(-6),
        language: lang,
        include_context: ctxCheck.checked,
        activity_summary,
      });
      if (!dialog.isConnected) return;
      log.append(
        bubble('from-user', words('Anda', 'You'), question),
        bubble('from-bot', 'VibeFuel', result.text, result.sources || [])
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
  }

  for (const text of prompts) {
    const chip = el('button', text);
    chip.type = 'button';
    chip.className = 'chat-chip';
    chip.onclick = () => sendQuestion(text);
    quickBar.append(chip);
  }

  dialog.append(note, log, quickBar, form, status);
  document.body.append(dialog);
  dialog.addEventListener('close', () => {
    dialog.remove();
    if (activeDialog === dialog) activeDialog = undefined;
  }, {once:true});
  dialog.showModal();
  input.focus();

  form.onsubmit = async event => {
    event.preventDefault();
    await sendQuestion(input.value.trim());
  };
};
