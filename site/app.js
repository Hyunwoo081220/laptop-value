'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids.filter(k => k != null)); return e; };
const svg = (tag, at, text) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in at) e.setAttribute(k, at[k]); if (text != null) e.textContent = text; return e; };
const nf = n => n.toLocaleString('ko-KR'), won = n => nf(n) + '원', cap = n => n >= 1024 ? n / 1024 + 'TB' : n + 'GB';
const flat = s => String(s ?? '').toLowerCase().replace(/\s/g, '');
// 모델 번호가 하이픈에서 줄바꿈되지 않게 묶는다
const model = s => s.split(' ').flatMap((w, i) => [i ? ' ' : '', w.includes('-') ? el('span', 'nw', w) : w]);
const median = v => { const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const when = t => t ? new Date(t).toLocaleString('ko-KR', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Seoul' }) : '없음';

let ROWS = [], WEIGHTS = {}, use = '기본', sel = null, opener = null;
const lead = () => use === '기본' ? '' : use + ' 비중 ', rankText = r => `${lead()}${r.rank}위 · 가성비 ${r.value_pct.toFixed(1)}%`;
const weightText = w => ['CPU', '그래픽', '램', 'SSD'].map((t, i) => `${t} ${w[i]}`).join(' · ');
const gpuName = r => r.gpu + (r.gpu_est ? ' (점수 추정)' : '');
const isNew = r => !!r.first_seen && Date.now() - Date.parse(r.first_seen + 'T00:00+09:00') < 7 * 864e5;
const fam = c => (/^(Ultra) X?(\d)|^(Core) (\d)|^(i\d)|^(Ryzen AI Max)|^(Ryzen AI) (\d)|^(Ryzen) (\d)|^(Snapdragon X)|^(N1)|^([MA]\d+)/.exec(c || '') || []).slice(1).filter(Boolean).join(' ');

// 필터 정의. many: 여러 개 고르기, one: 하나만 고르기(이상/이하)
const ge = (k, list, f) => ({ one: list.map(v => [String(v), f(v) + ' 이상']), test: (r, v) => r[k] != null && r[k] >= +v });
const le = (k, list, f) => ({ one: list.map(v => [String(v), f(v) + ' 이하']), test: (r, v) => r[k] != null && r[k] <= +v });
const many = (f, names = {}, order) => ({ many: f, names, order, test: (r, v) => v.includes(f(r)) });
const F = {
  brand: { t: '제조사', ...many(r => r.brand) },
  price: { t: '가격 (만 원)', range: 1 },
  flag: { t: '빠른 조건', flags: { new: ['최근 7일 신상품', isNew], ranked: ['순위 있는 것만', r => r.rank != null], touch: ['터치 화면', r => !!r.touch], noset: ['묶음상품 제외', r => !r.bundle], x86: ['ARM 제외', r => !r.arm] } },
  inch: { t: '화면 크기', ...many(r => r.inch && String(Math.floor(r.inch)), { 13: '13인치', 14: '14인치', 15: '15인치', 16: '16인치', 17: '17인치', 18: '18인치' }, 'az') },
  kg: { t: '무게', ...le('kg', [1.2, 1.4, 1.7, 2], v => v + 'kg') },
  cpub: { t: 'CPU 제조사', ...many(r => r.cpu_brand, { Intel: '인텔', Apple: '애플', Qualcomm: '퀄컴', NVIDIA: '엔비디아' }) },
  fam: { t: 'CPU 등급', ...many(r => fam(r.cpu), {}, 'az') },
  cpu: { t: 'CPU 점수', ...ge('cpu_score', [15000, 20000, 30000, 40000], nf) },
  gput: { t: '그래픽 종류', ...many(r => r.gpu_type) },
  gpu: { t: '그래픽 점수', ...ge('gpu_score', [5000, 8000, 15000, 20000], nf) },
  ram: { t: '램', ...ge('ram', [16, 24, 32, 64], cap) },
  ssd: { t: 'SSD', ...ge('ssd', [512, 1024, 2048], cap) },
  panel: { t: '패널', ...many(r => r.panel) },
  hz: { t: '주사율', ...ge('hz', [120, 165, 240], v => v + 'Hz') },
  wh: { t: '배터리', ...ge('wh', [60, 70, 80, 90], v => v + 'Wh') },
  os: { t: '운영체제', ...many(r => r.os, { 미포함: '없음' }) },
};
const SORT = { value: ['가성비 순', r => r.rank, 1], price: ['가격 낮은 순', r => r.price, 1], perf: ['성능 높은 순', r => r.perf, -1], cpu: ['CPU 점수 순', r => r.cpu_score, -1], gpu: ['그래픽 점수 순', r => r.gpu_score, -1], kg: ['가벼운 순', r => r.kg, 1], wh: ['배터리 큰 순', r => r.wh, -1], inch: ['화면 큰 순', r => r.inch, -1], new: ['새로 등록된 순', r => r.first_seen && Date.parse(r.first_seen), -1] };
// [탭, 필터, 비중 = '기본', 정렬 = 'value']. 비중 값은 scripts/build.py의 WEIGHTS
const VIEWS = [['전체', {}], ['사무·학업', {}, '사무·학업'], ['들고 다니기', { kg: '1.4', ram: '16', wh: '60' }, '사무·학업'], ['게임', { gput: ['외장'], hz: '165' }, '게임'], ['영상 편집', { ram: '32', cpu: '30000', ssd: '1024' }, '영상 편집'], ['200만 원 이하', { pmax: '200' }], ['맥북', { brand: ['애플'] }], ['신상품', { flag: ['new'] }, '기본', 'new']];
const COLS = [['순위', 'value', 'rank'], ['상품', null, 'name'], ['램 / SSD', null, 'c-mem'], ['화면', 'inch', 'c-inch'], ['무게', 'kg', 'c-kg r'], ['배터리', 'wh', 'c-wh r'], ['성능', 'perf', 'c-perf r'], ['가격', 'price', 'c-price r'], ['가성비', 'value', 'c-val r']];

let st = {}, sort = 'value';
const passOne = (k, r) => { const f = F[k], v = st[k]; return !v || !v.length || (f.flags ? v.every(x => f.flags[x][1](r)) : f.test(r, v)); };
const passBase = r => (!st.pmin || r.price >= st.pmin * 1e4) && (!st.pmax || r.price <= st.pmax * 1e4) && (!st.q || flat([r.name, r.cpu, r.gpu, r.brand].join('|')).includes(flat(st.q)));
const pass = (r, skip) => passBase(r) && Object.keys(F).every(k => k === skip || F[k].range || passOne(k, r));
const shown = () => { const [, g, d] = SORT[sort]; return ROWS.filter(r => pass(r)).sort((a, b) => { const x = g(a), y = g(b); if (x == null || x === '' || y == null || y === '') return (x == null || x === '') - (y == null || y === '') || a.price - b.price; return (x - y) * d || (a.rank ?? 1e9) - (b.rank ?? 1e9); }); };

function toHash() { const p = new URLSearchParams(); for (const k in st) if (st[k]?.length) p.set(k, [].concat(st[k]).join(',')); if (use !== '기본') p.set('use', use); if (sort !== 'value') p.set('sort', sort); history.replaceState(null, '', p.size ? '#' + p : location.pathname + location.search); }
function fromHash() { if (!location.hash.includes('=')) return; const p = new URLSearchParams(location.hash.slice(1)); st = {}; use = Object.hasOwn(WEIGHTS, p.get('use')) ? p.get('use') : '기본'; for (const [k, v] of p) { if (k === 'sort') sort = SORT[v] ? v : 'value'; else if (F[k]) { const a = v.split(',').filter(x => F[k].flags ? F[k].flags[x] : F[k].one ? F[k].one.some(o => o[0] === x) : true); if (a.length) st[k] = F[k].one ? a[0] : a; } else if (k === 'q' || ((k === 'pmin' || k === 'pmax') && +v > 0)) st[k] = v; } }
// 고른 비중으로 매긴 성능, 순위, 가성비를 각 상품에 옮긴다
function score() {
  for (const r of ROWS) [r.perf, r.rank, r.value_pct] = r.scores[use] ?? [];
  ROWS.sort((a, b) => (a.rank ?? 1e9) - (b.rank ?? 1e9)); paintPicks();
  if (sel) { const f = document.activeElement; peek(ROWS.find(r => r.id === sel), opener); f.focus({ preventScroll: true }); }
}
const put = (k, v) => { if (v == null || !v.length) delete st[k]; else st[k] = v; render(); };

const optsOf = (k, f) => f.flags ? Object.entries(f.flags).map(([v, [t]]) => [v, t]) : f.one ? f.one : [...new Map(ROWS.map(f.many).filter(Boolean).map(v => [v, f.names[v] || v]))].sort((a, b) => f.order ? a[0].localeCompare(b[0], 'ko', { numeric: true }) : ROWS.filter(r => f.many(r) === b[0]).length - ROWS.filter(r => f.many(r) === a[0]).length);
function buildSide() {
  for (const [k, f] of Object.entries(F)) {
    const fs = el('fieldset', '', el('legend', '', f.t));
    if (f.range) {
      const mk = (key, ph, label) => { const i = el('input'); i.type = 'number'; i.min = 0; i.step = 10; i.placeholder = ph; i.dataset.r = key; i.setAttribute('aria-label', label); i.oninput = () => put(key, i.value); return i; };
      const p = ROWS.map(r => r.price / 1e4);
      fs.append(el('div', 'range', mk('pmin', nf(Math.floor(Math.min(...p))), '최저 가격, 만 원'), '~', mk('pmax', nf(Math.ceil(Math.max(...p))), '최고 가격, 만 원')));
    } else {
      const box = el('div', 'chips'); 
      for (const [v, t] of optsOf(k, f)) {
        const b = el('button', 'chip', t, el('small')); b.type = 'button'; b.dataset.k = k; b.dataset.v = v;
        b.onclick = () => { const cur = st[k]; put(k, f.one ? (cur === v ? null : v) : cur?.includes(v) ? cur.filter(x => x !== v) : [...(cur || []), v]); };
        box.append(b);
      }
      fs.append(box);
    }
    $('#side').append(fs);
  }
}
function paintSide() {
  for (const b of $$('.chip')) {
    const { k, v } = b.dataset, f = F[k], on = f.one ? st[k] === v : !!st[k]?.includes(v);
    const n = f.flags ? ROWS.filter(r => pass(r) && f.flags[v][1](r)).length : ROWS.filter(r => pass(r, k) && f.test(r, f.one ? v : [v])).length;
    b.setAttribute('aria-pressed', on); b.lastChild.textContent = n; b.disabled = !n && !on;
  }
  for (const i of $$('[data-r]')) if (document.activeElement !== i) i.value = st[i.dataset.r] || '';
  if (document.activeElement !== $('#q')) $('#q').value = st.q || '';
}
function paintActive(n) {
  const box = $('#active'); box.replaceChildren(el('b', '', nf(n) + '개'));
  const tag = (t, off) => { const b = el('button', 'tag', t); b.type = 'button'; b.setAttribute('aria-label', t + ' 조건 빼기'); b.onclick = off; box.append(b); };
  for (const k in F) if (st[k]) { const o = new Map(optsOf(k, F[k])), pre = F[k].one ? F[k].t.replace(' 점수', '') + ' ' : ''; for (const v of [].concat(st[k])) tag(pre + (o.get(v) || v), () => put(k, F[k].one ? null : st[k].filter(x => x !== v))); }
  if (st.pmin) tag(nf(+st.pmin) + '만 원 이상', () => put('pmin')); if (st.pmax) tag(nf(+st.pmax) + '만 원 이하', () => put('pmax')); if (st.q) tag('“' + st.q + '”', () => { $('#q').value = ''; put('q'); });
  if (box.children.length > 1) { const c = el('button', 'clear', '모두 지우기'); c.type = 'button'; c.onclick = () => go({}); box.append(c); }
  $('#fdone').textContent = nf(n) + '개 보기'; $('#fbtn').textContent = box.children.length > 2 ? `필터 ${box.children.length - 2}` : '필터';
  box.append(el('span', 'weights', `${use} 비중: ${weightText(WEIGHTS[use])}`));
}
function paintHead() {
  $('#head').replaceChildren(...COLS.map(([t, s, c], i) => { const th = el('th', c); th.scope = 'col'; if (!s || !i) { th.textContent = t; return th; } const b = el('button', '', t + (sort === s ? (SORT[s][2] > 0 && s !== 'value' ? ' ↑' : ' ↓') : '')); b.type = 'button'; b.onclick = () => { sort = s; render(); }; if (sort === s) th.setAttribute('aria-sort', SORT[s][2] > 0 && s !== 'value' ? 'ascending' : 'descending'); th.append(b); return th; }));
}
const dash = x => x || el('span', 'none', '–');
function paintRows(list) {
  if (!list.length) { const td = el('td', 'empty', st.flag?.includes('new') && !ROWS.some(isNew) ? '최근 7일 동안 새로 등록된 노트북이 없습니다.' : '조건에 맞는 노트북이 없습니다. 위의 조건을 하나씩 빼 보세요.'); td.colSpan = COLS.length; $('#rows').replaceChildren(el('tr', '', td)); return; }
  $('#rows').replaceChildren(...list.map(r => {
    const b = el('button', '', ...model(r.name)); b.type = 'button';
    const name = el('td', 'name', b, el('div', '', [r.cpu || 'CPU 표시 없음', r.gpu].filter(Boolean).join(' · '), r.gpu_est ? el('span', 'badge', '추정') : null, isNew(r) ? el('span', 'badge new', '신상품') : null, r.bundle ? el('span', 'badge set', '묶음') : null), el('div', 'spec', [r.ram && cap(r.ram), r.ssd && cap(r.ssd), r.inch && r.inch + '″', r.kg && r.kg + 'kg', r.bundle].filter(Boolean).join(' · ')));
    let val; if (r.rank) { const i = el('i'); i.style.width = r.value_pct + '%'; val = el('td', 'c-val r', el('span', 'meter', i), r.value_pct.toFixed(1) + '%'); } else val = el('td', 'c-val r none', r.why);
    const tr = el('tr', r.id === sel ? 'on' : '', el('td', 'rank', r.rank ?? '–'), name, el('td', 'c-mem', dash([r.ram && cap(r.ram), r.ssd && cap(r.ssd)].filter(Boolean).join(' / '))), el('td', 'c-inch', dash([r.inch && r.inch + '″', r.panel, r.hz && r.hz + 'Hz'].filter(Boolean).join(' '))), el('td', 'c-kg r', dash(r.kg && r.kg + 'kg')), el('td', 'c-wh r', dash(r.wh && r.wh + 'Wh')), el('td', 'c-perf r', dash(r.perf && r.perf.toFixed(0))), el('td', 'c-price r price', won(r.price)), val);
    tr.dataset.id = r.id; tr.onclick = () => peek(r, b); return tr;
  }));
}
function paintPicks() {
  const best = [[(lead() || '전체 ') + '1위', () => true], ['외장 그래픽 1위', r => r.gpu_type === '외장'], ['1.2kg 이하 1위', r => r.kg && r.kg <= 1.2], ['램 32GB 이상 1위', r => r.ram >= 32], ['OLED 1위', r => r.panel === 'OLED']];
  const list = ROWS.filter(r => r.rank);
  $('#picks').replaceChildren(...best.map(([t, f]) => [t, list.find(f)]).filter(x => x[1]).map(([t, r]) => { const b = el('button', 'pick', el('span', '', t), el('b', '', ...model(r.name)), el('span', '', `${r.cpu} · ${gpuName(r)}`), el('strong', '', won(r.price))); b.type = 'button'; b.onclick = () => peek(r, b); return b; }));
}
function peek(r, from) {
  sel = r.id; opener = from; const P = $('#peek'); const x = el('button', 'btn', '닫기'); x.type = 'button'; x.onclick = closePeek;
  const h = el('h2', '', ...model(r.name)); h.id = 'pk-name';
  const a = el('a', 'btn pri', r.channel + '에서 보기'); if (/^https:\/\//.test(r.link)) a.href = r.link; a.target = '_blank'; a.rel = 'noopener';
  const bars = el('div', 'bars');
  for (const [t, k, f] of [['CPU', 'cpu_score', nf], ['그래픽', 'gpu_score', nf], ['램', 'ram', cap], ['SSD', 'ssd', cap], ['배터리', 'wh', v => v + 'Wh'], ['무게', 'kg', v => v + 'kg']]) {
    const v = ROWS.map(q => q[k]).filter(q => q != null), hi = Math.max(...v), w = q => Math.max(1.5, q / hi * 100) + '%', tr = el('div', 'track'), u = el('u'); if (r[k] != null) { const i = el('i'); i.style.width = w(r[k]); tr.append(i); } u.style.left = w(median(v)); tr.append(u);
    bars.append(el('span', 'mut', t), tr, el('span', '', r[k] == null ? '표시 없음' : f(r[k]) + (k === 'gpu_score' && r.gpu_est ? ' 추정' : '')));
  }
  const dl = el('dl'); for (const [t, v] of [['CPU', r.cpu], ['그래픽', r.gpu && `${r.gpu} (${r.gpu_type})`], ['화면', [r.inch && r.inch + '인치', r.screen || r.panel, r.touch].filter(Boolean).join(' · ')], ['운영체제', r.os === '미포함' ? '없음 (윈도우 별도)' : r.os], ['성능 점수', r.perf && r.perf.toFixed(1)], ['구성', r.bundle && '사은품이 포함된 묶음상품'], ['등록일', r.first_seen], ['가격 확인', r.kept_since && when(r.kept_since) + ' (이후 수집 실패)'], ['순위 없음', r.why]]) if (v) dl.append(el('dt', '', t), el('dd', '', v));
  P.replaceChildren(el('div', 'pk-top', el('span', '', r.rank ? rankText(r) : '순위 없음'), x), h, el('div', 'pk-price', won(r.price)), a, bars, el('p', 'mut', '세로선은 전체 노트북의 중간값입니다.'), dl);
  P.hidden = false; P.scrollTop = 0; x.focus({ preventScroll: true }); mark(); plot();
}
const mark = () => $$('#rows tr').forEach(t => t.classList.toggle('on', t.dataset.id === sel));
function closePeek() { if ($('#peek').hidden) return; $('#peek').hidden = true; sel = null; mark(); plot(); (opener?.isConnected ? opener : $('#q')).focus({ preventScroll: true }); }

const ticks = (hi, n) => { const raw = hi / n, p = 10 ** Math.floor(Math.log10(raw)), s = [1, 2, 5, 10].map(m => m * p).find(q => q >= raw); const o = []; for (let v = 0; v <= hi; v += s) o.push(v); return o; };
function plot() {
  const box = $('#plot'), W = box.clientWidth, small = W < 560, H = small ? 340 : 460, m = { t: 26, r: 12, b: 42, l: 38 }, R = ROWS.filter(r => r.perf);
  if (!W || !R.length) return;
  const xm = Math.max(...R.map(r => r.price)) * 1.04, ym = Math.max(...R.map(r => r.perf)) * 1.06, x = v => m.l + v / xm * (W - m.l - m.r), y = v => H - m.b - v / ym * (H - m.b - m.t);
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': '노트북 가격과 성능 점수 산점도. 같은 값이 위 표에 있음.' }), tip = el('div', 'tip'); tip.hidden = true;
  for (const v of ticks(ym, 5)) s.append(svg('line', { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }), svg('text', { x: m.l - 8, y: y(v) + 4, 'text-anchor': 'end' }, v));
  for (const v of ticks(xm, small ? 4 : 8)) s.append(svg('text', { x: x(v), y: H - m.b + 20, 'text-anchor': 'middle' }, v ? nf(v / 1e4) + '만' : '0'));
  s.append(svg('text', { x: W - m.r, y: H - 4, 'text-anchor': 'end' }, '가격 (원)'), svg('text', { x: 0, y: 10 }, lead() + '성능 점수'));
  const show = r => { tip.replaceChildren(el('b', '', r.name), `${r.cpu} · ${gpuName(r)}`, el('br'), el('em', '', `${won(r.price)} · 성능 ${r.perf.toFixed(0)}`), el('br'), rankText(r)); tip.hidden = false; const tx = x(r.price) + 14; tip.style.left = Math.max(0, tx + 230 > W ? tx - 258 : tx) + 'px'; tip.style.top = Math.max(0, Math.min(H - 110, y(r.perf) - 40)) + 'px'; };
  for (const [r, on] of R.map(r => [r, pass(r)]).sort((a, b) => a[1] - b[1] || (a[0].id === sel) - (b[0].id === sel))) {
    const me = r.id === sel; s.append(svg('circle', { cx: x(r.price), cy: y(r.perf), r: me ? 8 : 5, fill: r.gpu_type === '외장' ? 'var(--c2)' : 'var(--c1)', 'fill-opacity': on ? .9 : .13, stroke: me ? 'var(--fg)' : 'var(--bg)', 'stroke-width': me ? 2 : 1.5 }));
    if (on) { const hit = svg('circle', { cx: x(r.price), cy: y(r.perf), r: 11, fill: 'transparent' }); hit.onpointerenter = e => e.pointerType !== 'touch' && show(r); hit.onpointerleave = () => tip.hidden = true; hit.onclick = () => peek(r, null); s.append(hit); }
  }
  box.replaceChildren(s, tip);
}
function render() {
  const list = shown(); paintSide(); paintActive(list.length); paintHead(); paintRows(list); plot(); $('#sort').value = sort; toHash();
  const now = JSON.stringify(st), cur = VIEWS.findIndex(([, f, w = '기본']) => w === use && JSON.stringify(f) === now);
  $$('#views button').forEach((b, i) => b.setAttribute('aria-pressed', i === cur));
}
const go = (f, w = '기본', s = 'value') => { st = structuredClone(f); use = w; sort = s; $('#q').value = ''; score(); render(); };
function start(d) {
  ROWS = d.rows; WEIGHTS = d.weights; $('#n').textContent = nf(ROWS.length); $('#stamp').textContent = when(d.updated_at) + ' 갱신'; $('#pm').textContent = d.scores_checked;
  $('#stores').replaceChildren(...d.stores.map(s => el('li', '', `${s.name} ${s.count}개`, el('span', '', when(s.checked_at) + (!s.ok ? ' · 최근 수집 실패' : s.kept ? ` · ${s.kept}개는 이전 가격` : '')))));
  $('#weights').append(...Object.entries(WEIGHTS).map(([t, w]) => el('li', '', t, el('span', '', weightText(w)))));
  $('#sort').append(...Object.entries(SORT).map(([k, [t]]) => new Option(t, k))); $('#sort').onchange = e => { sort = e.target.value; render(); };
  $('#views').append(...VIEWS.map(([t, ...v]) => { const b = el('button', '', t); b.type = 'button'; b.onclick = () => go(...v); return b; }));
  $('#q').oninput = e => put('q', e.target.value.trim());
  const done = el('button', 'btn pri only-s', ''); done.id = 'fdone'; done.type = 'button';
  const flip = () => $('#fbtn').setAttribute('aria-expanded', $('#side').classList.toggle('open'));
  $('#fbtn').onclick = flip; done.onclick = () => { flip(); $('#list').scrollIntoView(); };
  addEventListener('keydown', e => { if (e.key === 'Escape') closePeek(); else if (e.key === '/' && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); $('#q').focus(); } });
  addEventListener('hashchange', () => { if (location.hash.includes('=')) { fromHash(); score(); render(); } });
  let w = innerWidth; addEventListener('resize', () => { if (innerWidth !== w) { w = innerWidth; plot(); } });
  fromHash(); buildSide(); $('#side').append(done); score(); render();
}
(window.LAPTOPS ? Promise.resolve(window.LAPTOPS) : fetch('data/laptops.json', { cache: 'no-cache' }).then(r => { if (!r.ok) throw Error(r.status); return r.json(); })).then(start).catch(e => { console.error(e); const td = el('td', 'empty', '순위 자료를 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요.'); $('#rows').replaceChildren(el('tr', '', td)); });
