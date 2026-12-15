const SL = {
    colors: (() => {
        const cs = getComputedStyle(document.documentElement), v = (n, d) => (cs.getPropertyValue(n).trim() || d);
        return { peach: v('--peach', '#FFD8C0'), mint: v('--mint', '#CDEFE0'), cream: v('--paper', '#FFF9F0'), blue: v('--blue', '#BFE3F7'), lavD: v('--lav-d', '#A99BE0'), lav: v('--lav', '#E3DAF7'), ink: v('--ink', '#2E2A5C'), pink: v('--pink', '#F9C6D8') };
    })(),
    csrf: document.querySelector('meta[name="csrf-token"]')?.content || '',
};
SL.palette = [SL.colors.lavD, SL.colors.blue, SL.colors.peach, SL.colors.mint, SL.colors.pink, SL.colors.lav];

SL.confetti = function () {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const cols = [SL.colors.lavD, SL.colors.blue, SL.colors.peach, SL.colors.mint, SL.colors.pink];
    for (let i = 0; i < 46; i++) {
        const c = document.createElement('i');
        c.className = 'confetti';
        c.style.left = Math.random() * 100 + 'vw';
        c.style.background = cols[i % cols.length];
        c.style.animationDelay = Math.random() * 0.6 + 's';
        c.style.animationDuration = 1.8 + Math.random() * 1.6 + 's';
        document.body.appendChild(c);
        setTimeout(() => c.remove(), 4500);
    }
};

SL.esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

SL.md = function (src) {
    const inline = (s) =>
        SL.esc(s)
            .replace(/`([^`]+)`/g, '<code>$1</code>')
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/(^|[^*\w])\*(?!\s)([^*]+?)\*(?![*\w])/g, '$1<em>$2</em>');
    const lines = String(src || '').replace(/\r/g, '').split('\n');
    const out = [];
    let list = null, para = [], code = null, table = null;
    const flushPara = () => { if (para.length) { out.push('<p>' + para.map(inline).join('<br>') + '</p>'); para = []; } };
    const flushList = () => { if (list) { out.push(`</${list}>`); list = null; } };
    const flushTable = () => { if (table) { out.push('<div class="table-responsive"><table class="table table-sm">' + table.join('') + '</table></div>'); table = null; } };
    for (const raw of lines) {
        const line = raw.trimEnd();
        if (/^```/.test(line.trim())) {
            if (code === null) { flushPara(); flushList(); flushTable(); code = []; }
            else { out.push('<pre><code>' + SL.esc(code.join('\n')) + '</code></pre>'); code = null; }
            continue;
        }
        if (code !== null) { code.push(raw); continue; }
        if (/^\s*\|.*\|\s*$/.test(line)) {
            flushPara(); flushList();
            if (/^\s*\|[\s:|-]+\|\s*$/.test(line)) continue;
            const cells = line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
            const tag = table === null ? 'th' : 'td';
            if (table === null) table = [];
            table.push('<tr>' + cells.map((c) => `<${tag}>${inline(c)}</${tag}>`).join('') + '</tr>');
            continue;
        }
        flushTable();
        let m;
        if (!line.trim()) { flushPara(); flushList(); continue; }
        if ((m = line.match(/^(#{1,6})\s+(.*)/))) { flushPara(); flushList(); const n = Math.min(m[1].length, 4); out.push(`<h${n}>${inline(m[2])}</h${n}>`); continue; }
        if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) { flushPara(); flushList(); out.push('<hr>'); continue; }
        if ((m = line.match(/^>\s?(.*)/))) { flushPara(); flushList(); out.push(`<blockquote>${inline(m[1])}</blockquote>`); continue; }
        if ((m = line.match(/^\s*[-*+]\s+(.*)/))) { flushPara(); if (list !== 'ul') { flushList(); out.push('<ul>'); list = 'ul'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
        if ((m = line.match(/^\s*\d+[.)]\s+(.*)/))) { flushPara(); if (list !== 'ol') { flushList(); out.push('<ol>'); list = 'ol'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
        flushList();
        para.push(line);
    }
    if (code !== null) out.push('<pre><code>' + SL.esc(code.join('\n')) + '</code></pre>');
    flushPara(); flushList(); flushTable();
    return out.join('\n');
};

SL.api = async function (url, { method = 'POST', body } = {}) {
    const opts = { method, headers: { 'X-CSRF-Token': SL.csrf } };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(url, opts); } catch (e) { throw new Error('Could not reach the server. Is the app still running?'); }
    let data;
    try { data = await res.json(); } catch (e) { throw new Error('The server sent an unexpected response.'); }
    if (!res.ok || data.ok === false) throw new Error(data.error || 'Request failed.');
    return data;
};

SL.toast = function (message, type = 'info', ms = 6000) {
    const zone = document.getElementById('toastZone');
    if (!zone) return;
    const el = document.createElement('div');
    el.className = 'toast-item ' + type;
    const icon = type === 'danger' ? 'fa-circle-exclamation' : type === 'reminder' ? 'fa-bell' : 'fa-circle-check';
    el.innerHTML = `<i class="fa-solid ${icon} mt-1"></i><div class="flex-grow-1">${SL.esc(message)}</div><button class="btn-close btn-sm" aria-label="Close"></button>`;
    el.querySelector('button').onclick = () => el.remove();
    zone.appendChild(el);
    if (ms) setTimeout(() => el.remove(), ms);
};

SL.busy = function (btn, on, label) {
    if (!btn) return;
    if (on) { btn.dataset.html = btn.innerHTML; btn.disabled = true; btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>${label || 'Working...'}`; }
    else { btn.disabled = false; if (btn.dataset.html) btn.innerHTML = btn.dataset.html; }
};

SL.chartDefaults = function () {
    if (!window.Chart) return;
    Chart.defaults.font.family = "'Nunito', sans-serif";
    Chart.defaults.color = SL.colors.ink;
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
};

SL.list = (items) => '<ul class="mb-0">' + items.map((i) => `<li>${SL.esc(i)}</li>`).join('') + '</ul>';

document.addEventListener('DOMContentLoaded', () => {
    SL.chartDefaults();


    document.querySelectorAll('form[data-confirm]').forEach((f) =>
        f.addEventListener('submit', (e) => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-edit]');
        if (!btn) return;
        const modalEl = document.querySelector(btn.dataset.edit);
        const form = modalEl.querySelector('form');
        form.action = btn.dataset.action;
        const values = JSON.parse(btn.dataset.values || '{}');
        Object.keys(values).forEach((k) => { if (form.elements[k]) form.elements[k].value = values[k] ?? ''; });
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    });

    document.querySelectorAll('[data-width]').forEach((bar) => {
        setTimeout(() => { bar.style.width = Math.min(100, Math.max(0, +bar.dataset.width || 0)) + '%'; }, 120);
    });
    if (document.querySelector('.flash[data-cheer]')) setTimeout(SL.confetti, 300);

    if (document.getElementById('bellCount')) pollReminders();
    if (document.getElementById('assistantPanel')) initAssistant();
});

async function pollReminders() {
    const badge = document.getElementById('bellCount');
    const check = async () => {
        try {
            const data = await SL.api('/api/reminders/due', { method: 'GET' });
            badge.textContent = data.count;
            badge.style.display = data.count ? 'grid' : 'none';
            const seen = JSON.parse(sessionStorage.getItem('seenReminders') || '[]');
            data.reminders.forEach((r) => {
                if (!seen.includes(r.id)) {
                    seen.push(r.id);
                    SL.toast(`Reminder: ${r.title} (${r.remind_at})`, 'reminder', 12000);
                }
            });
            sessionStorage.setItem('seenReminders', JSON.stringify(seen));
        } catch (e) { /* session ended or offline: stay silent */ }
    };
    check();
    setInterval(check, 30000);
}

function initAssistant() {
    const panel = document.getElementById('assistantPanel');
    const log = document.getElementById('assistantLog');
    const form = document.getElementById('assistantForm');
    const input = document.getElementById('assistantInput');
    let loaded = false;

    const add = (role, text, action) => {
        const div = document.createElement('div');
        div.className = 'bubble ' + role;
        div.innerHTML = `<div class="md">${role === 'user' ? SL.esc(text) : SL.md(text)}</div>` + (action ? `<a class="btn btn-secondary btn-sm mt-2" href="${SL.esc(action.url)}">${SL.esc(action.label)}</a>` : '');
        log.appendChild(div);
        log.scrollTop = log.scrollHeight;
        return div;
    };
    const intro = () => {
        add('assistant', "Hi, I'm Pip! I can see your tasks, attendance, expenses and study data. Ask me anything.");
        const chips = document.createElement('div');
        chips.className = 'd-flex flex-wrap gap-2';
        ['What should I complete today?', 'How is my attendance?', 'Am I exceeding my monthly budget?', 'What topics should I revise?', 'Create a study plan for this week'].forEach((q) => {
            const b = document.createElement('button');
            b.type = 'button'; b.className = 'suggest-chip'; b.textContent = q;
            b.onclick = () => { input.value = q; form.requestSubmit(); chips.remove(); };
            chips.appendChild(b);
        });
        log.appendChild(chips);
    };
    const open = async (show) => {
        panel.classList.toggle('open', show);
        if (show && !loaded) {
            loaded = true;
            try {
                const data = await SL.api('/api/assistant/history', { method: 'GET' });
                if (data.messages.length) data.messages.forEach((m) => add(m.role, m.content)); else intro();
            } catch (e) { intro(); }
        }
        if (show) input.focus();
    };
    document.getElementById('assistantFab').onclick = () => open(!panel.classList.contains('open'));
    document.getElementById('assistantClose').onclick = () => open(false);
    document.getElementById('assistantClear').onclick = async () => {
        if (!confirm('Clear this conversation?')) return;
        try { await SL.api('/api/assistant/clear'); log.innerHTML = ''; intro(); } catch (e) { SL.toast(e.message, 'danger'); }
    };
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const text = input.value.trim();
        if (!text) return;
        input.value = '';
        add('user', text);
        const typing = document.createElement('div');
        typing.className = 'bubble assistant typing';
        typing.innerHTML = '<span></span><span></span><span></span>';
        log.appendChild(typing); log.scrollTop = log.scrollHeight;
        const send = form.querySelector('button[type=submit]');
        send.disabled = true;
        try {
            const data = await SL.api('/api/assistant', { body: { message: text } });
            typing.remove();
            add('assistant', data.reply, data.action);
        } catch (err) {
            typing.remove();
            add('assistant', '**Could not get an answer.** ' + err.message);
        } finally { send.disabled = false; }
    });
}

SL.renderResults = function (results) {
    const letters = ['A', 'B', 'C', 'D'];
    return results.map((r, i) => `
        <div class="result-card ${r.is_correct ? 'right' : 'wrong'}">
            <div class="d-flex justify-content-between gap-2"><strong>Q${i + 1}. ${SL.esc(r.question)}</strong>
                <span class="pill ${r.is_correct ? 'pill-blue' : 'pill-high'}">${r.is_correct ? '<i class="fa-solid fa-check"></i> Correct' : '<i class="fa-solid fa-xmark"></i> Not quite'}</span></div>
            <div class="item-meta mb-2">Topic: ${SL.esc(r.topic)}</div>
            ${r.options.map((o, k) => {
                const mark = k === r.correct_index ? ' <i class="fa-solid fa-circle-check"></i> <strong>Correct answer</strong>' : (k === r.chosen ? ' <i class="fa-solid fa-circle-xmark"></i> Your answer' : '');
                return `<div class="py-1">${letters[k]}. ${SL.esc(o)}${mark}</div>`;
            }).join('')}
            ${r.chosen === null ? '<div class="item-meta">Not answered.</div>' : ''}
            <div class="mt-2"><i class="fa-regular fa-lightbulb"></i> ${SL.esc(r.explanation)}</div>
        </div>`).join('');
};


SL.themes = [
    ['lavender', 'Lavender', ['#E3DAF7', '#A99BE0', '#BFE3F7', '#FFD8C0']],
    ['ocean', 'Ocean', ['#D3EEF5', '#35A7BD', '#BBD7FF', '#FFE3B8']],
    ['sunset', 'Sunset', ['#FFE0C2', '#FF8A5B', '#FFE9A8', '#FFB3C6']],
    ['forest', 'Forest', ['#DCEBCB', '#5FA86B', '#CBE8E0', '#F6DFC0']],
    ['berry', 'Berry', ['#F6D3E8', '#C45AA0', '#D9D3F7', '#FFB8D9']],
    ['sunny', 'Sunny', ['#FFF0A8', '#F5B301', '#BDE6FF', '#FFC9D9']],
    ['midnight', 'Midnight', ['#34325F', '#8E7CFF', '#2D4A7A', '#7A3B66']],
];
SL.setTheme = function (name) {
    document.documentElement.setAttribute('data-theme', name);
    try { localStorage.setItem('slTheme', name); } catch (e) { /* storage blocked */ }
    document.querySelectorAll('.th').forEach((b) => b.classList.toggle('on', b.dataset.theme === name));
    SL.colors = (() => { const cs = getComputedStyle(document.documentElement); return { ...SL.colors, peach: cs.getPropertyValue('--peach').trim(), mint: cs.getPropertyValue('--mint').trim(), cream: cs.getPropertyValue('--paper').trim(), blue: cs.getPropertyValue('--blue').trim(), lavD: cs.getPropertyValue('--lav-d').trim(), lav: cs.getPropertyValue('--lav').trim(), ink: cs.getPropertyValue('--ink').trim(), pink: cs.getPropertyValue('--pink').trim() }; })();
};
document.addEventListener('DOMContentLoaded', () => {
    const btn = document.getElementById('themeBtn'), pop = document.getElementById('themePop'), list = document.getElementById('themeList');
    if (!btn || !pop) return;
    let current = document.documentElement.getAttribute('data-theme') || 'lavender';
    list.innerHTML = SL.themes.map(([id, label, cols]) =>
        `<button type="button" class="th ${id === current ? 'on' : ''}" data-theme="${id}"><span class="sw">${cols.map((c) => `<i style="background:${c}"></i>`).join('')}</span>${label}</button>`).join('');
    list.querySelectorAll('.th').forEach((b) => b.onclick = () => { SL.setTheme(b.dataset.theme); SL.toast('Palette changed to ' + b.textContent.trim() + '. Charts update on the next page load.'); });
    btn.onclick = (e) => { e.stopPropagation(); const open = pop.classList.toggle('open'); btn.setAttribute('aria-expanded', open); };
    document.addEventListener('click', (e) => { if (!pop.contains(e.target) && e.target !== btn) pop.classList.remove('open'); });
    document.getElementById('themeShuffle').onclick = () => {
        const others = SL.themes.filter(([id]) => id !== (document.documentElement.getAttribute('data-theme') || 'lavender'));
        SL.setTheme(others[Math.floor(Math.random() * others.length)][0]);
    };
    const auto = document.getElementById('themeAuto');
    try { auto.checked = localStorage.getItem('slShuffle') === '1'; } catch (e) { /* ignore */ }
    auto.onchange = () => { try { localStorage.setItem('slShuffle', auto.checked ? '1' : '0'); } catch (e) { /* ignore */ } };
});
