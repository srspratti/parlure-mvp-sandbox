/* Parlure web client — thin fetch layer over the same JSON API the
   future Flutter apps will use. */
const api = async (path, opts = {}) => {
  const r = await fetch(path, {
    headers: opts.body instanceof FormData ? {} : {'Content-Type': 'application/json'},
    credentials: 'same-origin', ...opts,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `Erreur ${r.status}`);
  return data;
};
const esc = s => (s ?? '').toString().replace(/[&<>"']/g,
  c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const flash = (el, msg, err = false) =>
  el.innerHTML = `<div class="flash${err ? ' err' : ''}">${esc(msg)}</div>`;

/* ---------------------------------------------------------------- auth */
async function doLogin() {
  const m = document.getElementById('msg');
  try {
    await api('/api/auth/login', {method: 'POST', body: JSON.stringify({
      email: document.getElementById('email').value.trim(),
      password: document.getElementById('pw').value})});
    location.href = '/';
  } catch (e) { flash(m, e.message, true); }
}
async function doRegister() {
  const m = document.getElementById('msg');
  try {
    await api('/api/auth/register', {method: 'POST', body: JSON.stringify({
      name: document.getElementById('name').value.trim(),
      email: document.getElementById('email').value.trim(),
      password: document.getElementById('pw').value,
      role: document.getElementById('role').value})});
    location.href = '/';
  } catch (e) { flash(m, e.message, true); }
}
async function logout() { await api('/api/auth/logout', {method: 'POST'}); location.href = '/login'; }

/* -------------------------------------------------------- notifications */
const bell = document.getElementById('bell');
if (bell) bell.onclick = async () => {
  const d = document.getElementById('notif-drawer');
  if (!d.hidden) { d.hidden = true; return; }
  const rows = await api('/api/notifications');
  d.innerHTML = rows.length
    ? rows.map(n => `<div class="n">${n.read ? '' : '<span class="pill a">nouveau</span> '}
        ${esc(n.message)}${n.link ? ` <a href="${esc(n.link)}">ouvrir</a>` : ''}
        <small>${new Date(n.at).toLocaleString('fr-CA')}</small></div>`).join('')
    : '<div class="n">Rien de neuf 🌲</div>';
  d.hidden = false;
  api('/api/notifications/read-all', {method: 'POST'});
  bell.querySelector('i')?.remove();
};

/* ------------------------------------------------------------- learner */
async function enroll(courseId) {
  await api(`/api/courses/${courseId}/enroll`, {method: 'POST'});
  location.reload();
}
async function timeFit() {
  const mins = document.getElementById('mins').value;
  const box = document.getElementById('fit-results');
  const rows = await api(`/api/learning/next?minutes=${mins}`);
  box.innerHTML = rows.length
    ? '<ul style="margin:.6rem 0 0;padding-left:1.1rem">' + rows.map(r =>
        `<li><a href="/app/lesson/${r.lesson_id}">${esc(r.title)}</a>
         <span class="pill mut">${r.est_minutes} min</span>
         <span class="muted small">${esc(r.course)} · ${esc(r.module)}</span></li>`).join('') + '</ul>'
    : '<p class="muted small" style="margin:.6rem 0 0">Rien qui rentre dans ce temps — ou tout est fait. 🎉</p>';
}
async function requestLive(courseId) {
  const topic = prompt('Sujet de la classe en direct ?', 'Pratique de conversation');
  if (!topic) return;
  const times = prompt('Tes disponibilités ?', 'Soirs de semaine après 18 h');
  const f = new FormData();
  f.append('topic', topic); f.append('preferred_times', times || '');
  await api(`/api/courses/${courseId}/live-requests`, {method: 'POST', body: f});
  alert('Demande envoyée ! Ton prof te proposera un créneau.');
}
async function completeLesson(id) {
  await api(`/api/lessons/${id}/complete`, {method: 'POST'});
  location.reload();
}

/* ---------------------------------------------------------------- quiz */
let QUIZ = [];
function renderQuiz(questions) {
  QUIZ = questions;
  document.getElementById('quiz').innerHTML = questions.map((q, i) => `
    <div class="qz" id="qz-${i}"><p>${i + 1}. ${esc(q.q)}</p>
      ${q.options.map((o, j) =>
        `<label><input type="radio" name="q${i}" value="${j}"> ${esc(o)}</label>`).join('')}
    </div>`).join('');
}
async function submitQuiz(lessonId) {
  const answers = QUIZ.map((_, i) =>
    +(document.querySelector(`input[name=q${i}]:checked`)?.value ?? -1));
  if (answers.includes(-1)) { alert('Réponds à toutes les questions 🙂'); return; }
  const res = await api(`/api/lessons/${lessonId}/quiz`,
    {method: 'POST', body: JSON.stringify({answers})});
  res.review.forEach((r, i) => {
    const el = document.getElementById(`qz-${i}`);
    el.classList.add(r.your === r.correct ? 'good' : 'bad');
    el.insertAdjacentHTML('beforeend',
      `<div class="explain">${r.your === r.correct ? '✓' : '✗ Bonne réponse : ' +
        esc(QUIZ[i].options[r.correct]) + ' — '}${esc(r.explain)}</div>`);
  });
  document.getElementById('quiz-result').innerHTML =
    `<div class="flash${res.passed ? '' : ' err'}"><b>${res.score} %</b> — ` +
    (res.passed ? 'réussi ! Le module suivant peut se débloquer. 🎉'
                : 'sous 60 %. Relis la leçon et réessaie — tes meilleures notes comptent.') + '</div>';
  document.getElementById('quiz-submit').disabled = true;
  setTimeout(() => { document.getElementById('quiz-submit').disabled = false; }, 1500);
}

/* --------------------------------------------------------- Q&A dedup */
async function askPreview(courseId) {
  const text = document.getElementById('q-text').value.trim();
  const box = document.getElementById('ask-matches');
  if (text.length < 8) { flash(box, "Écris ta question d'abord (au moins quelques mots).", true); return; }
  const {matches} = await api(`/api/courses/${courseId}/questions/preview`,
    {method: 'POST', body: JSON.stringify({text})});
  const send = (deflect) => `submitQuestion(${courseId}, ${deflect ?? 'null'})`;
  box.innerHTML = matches.length ? `
    <p class="eyebrow" style="margin-top:1rem">Des réponses existent déjà 👇</p>
    ${matches.map(m => `<div class="qz"><p>${esc(m.question)}</p>
      <div class="explain">${esc(m.answer)}</div>
      <button class="btn small spruce" onclick="${send(m.question_id)}">✓ Ça répond à ma question</button>
    </div>`).join('')}
    <p><button class="btn small ghost" onclick="${send(null)}">Non — envoyer quand même au prof</button></p>`
    : `<p class="muted small" style="margin-top:.8rem">Aucune réponse similaire trouvée.</p>
       <button class="btn small" onclick="${send(null)}">Envoyer au prof</button>`;
}
async function submitQuestion(courseId, deflectedBy) {
  const text = document.getElementById('q-text').value.trim();
  await api(`/api/courses/${courseId}/questions`, {method: 'POST',
    body: JSON.stringify({text, deflected_by: deflectedBy})});
  location.reload();
}

/* ---------------------------------------------------------- voice (F3) */
async function createThread(courseId) {
  const f = new FormData();
  f.append('title', document.getElementById('vt-title').value || 'Pratique orale');
  try {
    await api(`/api/courses/${courseId}/voice-threads`, {method: 'POST', body: f});
    location.reload();
  } catch (e) { flash(document.getElementById('vt-msg'), e.message, true); }
}
async function loadThread(id) {
  const box = document.getElementById(`thread-${id}`);
  const msgs = await api(`/api/voice-threads/${id}/messages`);
  box.innerHTML = msgs.map(m => `
    <div class="vmsg${m.mine ? ' mine' : ''}">
      <span class="small"><b>${m.sender === 'teacher' ? '👩‍🏫 Prof' : '🎓 Élève'}</b>
        <span class="muted">${new Date(m.at).toLocaleString('fr-CA')}</span></span>
      ${m.text_note ? `<span>${esc(m.text_note)}</span>` : ''}
      <audio controls preload="none" src="${m.audio_url}"></audio>
      ${m.ai_notes ? `<div class="ai-notes">🤖 <b>Notes IA (visibles par toi seulement)</b><br>${esc(m.ai_notes)}</div>` : ''}
    </div>`).join('') || '<p class="muted small">Enregistre le premier message 👇</p>';
}
const recorders = {};
async function toggleRec(threadId) {
  const btn = document.getElementById(`recbtn-${threadId}`);
  const wrapper = document.getElementById(`rec-${threadId}`);
  const msg = document.getElementById(`rec-msg-${threadId}`);
  if (recorders[threadId]) {                       // stop & send
    recorders[threadId].stop();
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    const rec = new MediaRecorder(stream);
    const chunks = [];
    const started = Date.now();
    rec.ondataavailable = e => chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach(t => t.stop());
      wrapper.classList.remove('on');
      btn.textContent = '● Enregistrer';
      recorders[threadId] = null;
      const blob = new Blob(chunks, {type: 'audio/webm'});
      const f = new FormData();
      f.append('audio', blob, 'note.webm');
      f.append('text_note', document.getElementById(`note-${threadId}`).value);
      f.append('duration_s', Math.round((Date.now() - started) / 1000));
      msg.textContent = 'Envoi…';
      try {
        await api(`/api/voice-threads/${threadId}/messages`, {method: 'POST', body: f});
        msg.textContent = '';
        document.getElementById(`note-${threadId}`).value = '';
        loadThread(threadId);
      } catch (e) { msg.textContent = e.message; }
    };
    rec.start();
    recorders[threadId] = rec;
    wrapper.classList.add('on');
    btn.textContent = '■ Arrêter et envoyer';
    setTimeout(() => rec.state === 'recording' && rec.stop(), 3 * 60 * 1000); // 3 min cap
  } catch { msg.textContent = "Micro refusé — autorise l'accès au micro dans ton navigateur."; }
}

/* --------------------------------------------------------- teacher UI */
async function loadTeacherDashboard() {
  const [ov, qq, live] = await Promise.all([
    api('/api/teach/overview'), api('/api/teach/questions'), api('/api/teach/live-requests')]);
  document.getElementById('courses').innerHTML = ov.courses.map(c => `
    <div class="card">
      <div class="mod-head"><h3 style="margin:0"><a href="/app/course/${c.id}">${esc(c.title)}</a></h3>
        <span class="pill ${c.status === 'published' ? 'g' : 'a'}">${c.status === 'published' ? 'publié' : 'brouillon'}</span></div>
      ${c.status !== 'published' ? `<button class="btn small spruce" onclick="publishCourse(${c.id})">Publier</button>` : ''}
      ${c.students.length ? `<table class="roster"><tr><th>Élève</th><th>Palier</th><th>Modules</th><th>Progression</th></tr>
        ${c.students.map(s => `<tr><td>${esc(s.name)}</td><td>${esc(s.tier)}</td>
          <td>${s.modules_done}/${s.modules_total}</td>
          <td><div class="progressbar" style="width:120px"><div style="width:${s.pct}%"></div></div></td></tr>`).join('')}
      </table>` : '<p class="muted small">Aucun élève inscrit pour l\'instant.</p>'}
    </div>`).join('') || '<p class="muted">Aucun cours — commence avec le bâtisseur IA.</p>';

  document.getElementById('qq').innerHTML = qq.length ? qq.map(q => `
    <div class="qz"><p>${esc(q.text)}</p><span class="muted small">de ${esc(q.learner)}</span>
      ${q.ai_draft ? `<div class="ai-notes">🤖 Brouillon IA (modifie à ta guise) :<br>${esc(q.ai_draft)}</div>` : ''}
      <textarea id="ans-${q.id}" rows="2" style="margin:.5rem 0">${esc(q.ai_draft || '')}</textarea>
      <label style="text-transform:none;letter-spacing:0"><input type="checkbox" id="priv-${q.id}" style="width:auto"> Réponse privée (hors banque Q&amp;R)</label>
      <button class="btn small" onclick="answerQ(${q.id})">Répondre</button>
    </div>`).join('') : '<p class="muted small">File vide — la banque Q&R fait son travail. ✓</p>';

  document.getElementById('live').innerHTML = live.length ? live.map(r => `
    <div class="qz"><p>${esc(r.topic)} <span class="pill ${r.status === 'scheduled' ? 'g' : 'a'}">${esc(r.status)}</span></p>
      <span class="muted small">${esc(r.learner)} · dispo : ${esc(r.preferred_times || '—')}</span>
      ${r.status === 'requested' ? `
        <input id="when-${r.id}" type="datetime-local" style="margin:.4rem 0">
        <button class="btn small" onclick="scheduleLive(${r.id})">Confirmer le créneau</button>`
      : r.meeting_url ? `<br><a href="${esc(r.meeting_url)}" target="_blank">Salle vidéo →</a>` : ''}
    </div>`).join('') : '<p class="muted small">Aucune demande en attente.</p>';
}
async function answerQ(id) {
  const f = {text: document.getElementById(`ans-${id}`).value.trim(),
             is_private: document.getElementById(`priv-${id}`).checked};
  if (!f.text) return;
  await api(`/api/teach/questions/${id}/answer`, {method: 'POST', body: JSON.stringify(f)});
  loadTeacherDashboard();
}
async function scheduleLive(id) {
  const when = document.getElementById(`when-${id}`).value;
  if (!when) { alert('Choisis une date/heure.'); return; }
  const f = new FormData(); f.append('when_iso', when);
  await api(`/api/teach/live-requests/${id}/schedule`, {method: 'POST', body: f});
  loadTeacherDashboard();
}
async function publishCourse(id) {
  const r = await api(`/api/teach/courses/${id}/publish`, {method: 'POST'});
  alert(`Publié ! ${r.notified} élève(s) notifié(s).`);
  location.reload();
}
async function addLesson(courseId) {
  const f = new FormData();
  f.append('title', document.getElementById('al-title').value.trim());
  f.append('type', 'text');
  f.append('est_minutes', document.getElementById('al-min').value || 5);
  f.append('body', document.getElementById('al-body').value);
  const moduleId = document.getElementById('al-module').value;
  const box = document.getElementById('teach-msg');
  try {
    const r = await api(`/api/teach/courses/${courseId}/modules/${moduleId}/lessons`,
      {method: 'POST', body: f});
    flash(box, `Leçon ajoutée — ${r.notified} élève(s) notifié(s) (F1.6). Recharge pour la voir.`);
  } catch (e) { flash(box, e.message, true); }
}

/* --------------------------------------------------------- builder (F1) */
async function builderStart() {
  const file = document.getElementById('b-file').files[0];
  const status = document.getElementById('b-status');
  if (!file) { flash(status, 'Choisis un fichier PDF, .md ou .txt.', true); return; }
  const f = new FormData();
  f.append('file', file);
  f.append('instructions', document.getElementById('b-instr').value);
  document.getElementById('b-go').disabled = true;
  flash(status, 'Analyse du document et génération du plan…');
  try {
    const r = await api('/api/teach/builder/jobs', {method: 'POST', body: f});
    flash(status, r.used_ai ? 'Plan généré par Claude — à toi de jouer 👇'
                            : 'Plan généré en mode démo (aucune clé API) — le flux complet reste identique 👇');
    renderOutline(r);
  } catch (e) { flash(status, e.message, true); }
  document.getElementById('b-go').disabled = false;
}
function renderOutline(r) {
  const o = r.outline;
  const warn = (r.modality_report || []).filter(m => m.missing.length);
  document.getElementById('b-outline').innerHTML = `
    <div class="card">
      <p class="eyebrow">✋ Porte de validation nº 1 — approuve le plan</p>
      <label>Titre du cours</label><input id="o-title" value="${esc(o.title)}">
      <label>Description</label><textarea id="o-desc" rows="2">${esc(o.description || '')}</textarea>
      ${o.modules.map((m, i) => `
        <div class="qz"><label>Module ${i + 1}</label>
          <input id="o-m-${i}" value="${esc(m.title)}">
          <p class="small muted" style="margin:.4rem 0 0">${m.lessons.map(l =>
            `${esc(l.title)} <span class="pill mut">${esc(l.type)}</span>`).join(' · ')}</p>
        </div>`).join('')}
      ${warn.length ? `<div class="flash">🧩 <b>Couverture multimodale</b> (fondé sur les preuves — pas de « styles d'apprentissage ») :
        ${warn.map(w => `« ${esc(w.module)} » manque : ${w.missing.join(', ')}`).join(' · ')}.
        L'IA comblera ces manques à la génération si tu approuves.</div>` : ''}
      <p><button class="btn spruce" onclick="approveOutline(${r.job_id})">Approuver et générer le brouillon</button>
      <span class="small muted">La génération peut prendre ~1 min avec l'IA en direct.</span></p>
      <div id="b-final"></div>
    </div>`;
  window.__outline = o;
}
async function approveOutline(jobId) {
  const o = window.__outline;
  o.title = document.getElementById('o-title').value;
  o.description = document.getElementById('o-desc').value;
  o.modules.forEach((m, i) => m.title = document.getElementById(`o-m-${i}`).value);
  const box = document.getElementById('b-final');
  flash(box, 'Génération du contenu complet…');
  try {
    const r = await api(`/api/teach/builder/jobs/${jobId}/approve-outline`,
      {method: 'POST', body: JSON.stringify({outline: o})});
    box.innerHTML = `<div class="flash">Brouillon prêt !
      <a href="/app/course/${r.course_id}"><b>Réviser le cours</b></a> — porte nº 2 :
      rien n'est visible des élèves avant que tu cliques « Publier ».</div>`;
  } catch (e) { flash(box, e.message, true); }
}
