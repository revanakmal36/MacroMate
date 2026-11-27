const sources = {
  efsa: ["EFSA Journal · Dietary Reference Values for protein (2012)",
    "https://doi.org/10.2903/j.efsa.2012.2557"],
  morton: ["Morton et al. · British Journal of Sports Medicine (2018)",
    "https://doi.org/10.1136/bjsports-2017-097608"],
  reynolds: ["Reynolds et al. · The Lancet (2019)",
    "https://doi.org/10.1016/S0140-6736(18)31809-9"],
  who: ["WHO · Healthy diet",
    "https://www.who.int/news-room/fact-sheets/detail/healthy-diet"],
  hall: ["Hall et al. · The Lancet (2011)",
    "https://doi.org/10.1016/S0140-6736(11)60812-X"],
  photo: ["Advancements in Using AI for Dietary Assessment Based on Food Images (2024)",
    "https://pubmed.ncbi.nlm.nih.gov/39546777/"]
};

const topics = [
  {
    title: ["Kebutuhan protein dan latihan beban", "Protein needs and strength training"],
    match: /protein|otot|muscle|latihan beban|strength training/i,
    answer: [
      "Untuk orang dewasa sehat, angka rujukan populasi EFSA adalah 0,83 g protein per kg berat badan per hari. Contohnya, pada 60 kg, hasilnya sekitar 50 g per hari. Dalam meta-analisis pada orang dewasa sehat yang berlatih beban, tambahan manfaat protein terhadap massa bebas lemak rata-rata mulai mendatar di sekitar 1,6 g/kg/hari. Pada 60 kg, itu sekitar 96 g sehari dari seluruh makanan dan minuman. Jadi, 2 g/kg bukan kewajiban untuk setiap pengguna MacroMate.",
      "EFSA’s population reference intake for healthy adults is 0.83 g of protein per kg of body weight per day, or about 50 g at 60 kg. In a meta-analysis of healthy adults doing resistance training, the average additional benefit for fat-free mass levelled off around 1.6 g/kg/day, about 96 g at 60 kg from all sources. A target of 2 g/kg is not a universal requirement."
    ],
    refs: ["efsa", "morton"]
  },
  {
    title: ["Target serat harian", "Daily fibre intake"],
    match: /serat|fiber|fibre|biji.bijian|whole grain/i,
    answer: [
      "WHO menganjurkan orang dewasa memperoleh setidaknya 25 g serat alami dari makanan per hari. Untuk mencatatnya di MacroMate, periksa porsi makanan yang Anda makan, misalnya oat, kacang-kacangan, buah, atau sayur. Jika serat suatu entri tertulis ‘belum tersedia’, jumlahnya belum diketahui; itu berbeda dari 0 g.",
      "WHO recommends at least 25 g of naturally occurring dietary fibre from food per day for adults. In MacroMate, check the portion you logged for foods such as oats, pulses, fruit and vegetables. A missing fibre value means the amount is unknown."
    ],
    refs: ["who", "reynolds"]
  },
  {
    title: ["Kalori dan perubahan berat badan", "Calories and weight change"],
    match: /kalori|calorie|berat badan|weight|defisit|surplus|bulking|cutting/i,
    answer: [
      "Selisih antara energi yang masuk dan yang digunakan tubuh memengaruhi perubahan berat badan dari waktu ke waktu. Kebutuhan energi juga dapat berubah selama berat badan berubah. Gunakan jurnal untuk melihat pola asupan beberapa hari. Selisih target dan catatan pada satu hari saja belum cukup untuk memprediksi berapa kilogram yang akan naik atau turun.",
      "Energy intake relative to expenditure influences weight over time. Expenditure can also change as body weight changes. Use the journal to review intake patterns across days. One day's gap between your target and your log is insufficient to predict a specific weight change."
    ],
    refs: ["hall"]
  },
  {
    title: ["Ketepatan hasil pindai foto", "Accuracy of photo estimates"],
    match: /foto|photo|kamera|camera|pindai|scan|estimasi porsi/i,
    answer: [
      "Kalori dari foto bergantung pada dua perkiraan: makanan apa yang terlihat dan berapa berat porsinya. Nama bahan yang benar masih bisa menghasilkan total yang meleset jika gramnya salah. Di MacroMate, periksa setiap bahan, koreksi berat dengan hasil timbangan jika ada, dan tambahkan minyak atau saus yang Anda ketahui belum tercakup. Label ‘Estimasi AI’ menandai nilai perkiraan.",
      "Calories estimated from a photo depend on identifying the food and estimating its portion. Even a correctly identified food can have the wrong calorie total if its weight is off. Review each item, enter a measured weight when available, and add known oil or sauce if it has not already been included. ‘AI estimate’ identifies an approximate value."
    ],
    refs: ["photo"]
  }
];

function mountNutritionChat() {
  if (document.getElementById("nutrition-chat")) return;
  const lang = () => document.documentElement.lang.toLowerCase().startsWith("en") ? 1 : 0;
  const label = (id, en) => [id, en][lang()];
  const el = (tag, text) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };

  const launcher = el("button");
  launcher.type = "button";
  launcher.className = "btn";
  launcher.style.cssText = "position:fixed;right:1rem;bottom:calc(1rem + env(safe-area-inset-bottom));z-index:8";
  const dialog = el("dialog");
  dialog.id = "nutrition-chat";
  dialog.setAttribute("aria-labelledby", "nutrition-chat-title");
  dialog.style.cssText = "width:min(32rem,94vw);max-height:85vh;overflow:auto;border:1px solid #c9d3c5;border-radius:18px;padding:1.2rem;color:#233e30;background:#fffef8";
  const title = el("h2");
  title.id = "nutrition-chat-title";
  const close = el("button");
  close.type = "button";
  close.className = "ghost";
  close.onclick = () => dialog.close();
  const help = el("p");
  const history = el("section");
  history.setAttribute("role", "log");
  history.setAttribute("aria-live", "polite");
  const choices = el("div");
  choices.className = "actions";
  const form = el("form");
  const prompt = el("label");
  const input = el("input");
  input.id = "nutrition-question";
  input.maxLength = 300;
  input.required = true;
  prompt.htmlFor = input.id;
  const send = el("button");
  send.type = "submit";
  send.className = "btn";
  form.append(prompt, input, send);
  dialog.append(close, title, help, history, choices, form);
  document.body.append(launcher, dialog);

  function answer(topic) {
    const entry = el("article");
    entry.append(el("h3", topic.title[lang()]), el("p", topic.answer[lang()]));
    const refs = el("ul");
    for (const key of topic.refs) {
      const [name, url] = sources[key];
      const link = el("a", name);
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      const li = el("li");
      li.append(link);
      refs.append(li);
    }
    entry.append(refs);
    history.append(entry);
    entry.scrollIntoView({ block: "nearest" });
  }

  function showChoices(items) {
    choices.replaceChildren();
    for (const topic of items) {
      const b = el("button", topic.title[lang()]);
      b.type = "button";
      b.className = "ghost";
      b.onclick = () => { answer(topic); showChoices(topics); };
      choices.append(b);
    }
  }

  form.onsubmit = event => {
    event.preventDefault();
    const q = input.value.trim();
    if (!q) return;
    history.append(el("p", label("Anda · ", "You · ") + q));
    input.value = "";
    const matches = topics.filter(topic => topic.match.test(q));

    // Free text selects possible articles. Only an explicit topic choice
    // displays the article, so a keyword match cannot become medical advice.
    if (matches.length) {
      history.append(el("p", label(
        "Topik yang berkaitan dengan pertanyaan Anda. Pilih penjelasan yang ingin dibaca.",
        "These topics relate to your question. Choose the explanation you want to read."
      )));
      showChoices(matches);
    } else {
      history.append(el("p", label(
        "Saya belum punya jawaban terverifikasi untuk pertanyaan itu. Anda bisa memilih topik di bawah. Untuk gejala, obat, atau diet terkait penyakit, tanyakan kepada tenaga kesehatan.",
        "I do not have a verified answer to that question. You can choose a topic below. For symptoms, medicines or a condition-specific diet, consult a healthcare professional."
      )));
      showChoices(topics);
    }
    choices.scrollIntoView({ block: "nearest" });
  };

  const refreshLabel = () => {
    launcher.textContent = label("Tanya gizi", "Nutrition chat");
  };
  refreshLabel();
  new MutationObserver(refreshLabel).observe(document.documentElement, {
    attributes: true, attributeFilter: ["lang"]
  });
  launcher.onclick = () => {
    title.textContent = launcher.textContent;
    close.textContent = label("Tutup", "Close");
    help.textContent = label(
      "Informasi umum untuk orang dewasa sehat. Pilih topik atau ketik pertanyaan Anda.",
      "General information for healthy adults. Choose a topic or enter your question."
    );
    prompt.textContent = label("Pertanyaan Anda", "Your question");
    send.textContent = label("Kirim", "Send");
    showChoices(topics);
    dialog.showModal();
  };
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", mountNutritionChat, { once: true });
} else {
  mountNutritionChat();
}