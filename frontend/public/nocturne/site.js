'use strict';
// The Nocturne web page: fills in the owner's text, draws the circuit board, shows the owner's Discord.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const LOGO = { vb: '11 10 1040 1040', body: 'M82 535C82 330 420 30 640 30C880 30 980 280 980 530C980 780 880 1030 640 1030C420 1030 82 740 82 535Z', disc: 'M276 535A262 262 0 1 0 800 535A262 262 0 1 0 276 535Z' };
  const logo = (n) => `<svg width="${n}" height="${n}" viewBox="${LOGO.vb}"><path d="${LOGO.body}" fill="#000" stroke="rgba(255,255,255,.32)" stroke-width="26"/><path d="${LOGO.disc}" fill="#FFB400"/></svg>`;
  const ICO = {
    pc: '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M8 20h8M12 16v4"/>',
    phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    iphone: '<rect x="6.5" y="2.5" width="11" height="19" rx="3"/><path d="M10.5 5h3"/>',
    tv: '<rect x="2.5" y="4.5" width="19" height="13" rx="2"/><path d="M8 21h8M12 17.5V21"/>',
    chat: '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/><circle cx="9" cy="11" r=".6" fill="currentColor"/><circle cx="15" cy="11" r=".6" fill="currentColor"/>',
    cloud: '<path d="M17.5 19H8a5 5 0 1 1 1.1-9.9A6 6 0 0 1 20.6 11 4 4 0 0 1 17.5 19z"/>',
    lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5M12 14.5v2.5"/>',
    music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    upload: '<path d="M12 15V3M7 8l5-5 5 5"/><path d="M5 21h14"/>',
    lyrics: '<path d="M4 6h16M4 10h10M4 14h16M4 18h8"/>',
    speed: '<path d="M4 18a8 8 0 1 1 16 0"/><path d="m12 18 4-5"/>',
    film: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 12h18"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18.5 20a6.5 6.5 0 0 0-2.5-5.1"/>',
  };
  const ico = (n, s = 22) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICO[n] || ''}</svg>`;
  const FEATURES = [['music', 'music'], ['upload', 'upload'], ['lyrics', 'lyrics'], ['speed', 'speed'], ['phone', 'phone'], ['friends', 'users'], ['movies', 'film'], ['tv', 'tv'], ['discord', 'chat']];

  // ---------- text ----------
  const grid = $('#featureGrid');
  if (grid) grid.innerHTML = FEATURES.map(([id, ic], i) => `<article class="feat" style="--i:${i}"><div class="feat-ico">${ico(ic)}</div><h3 data-k="feature.${id}.title"></h3><div class="feat-t" data-k="feature.${id}.text" data-long></div><i class="via"></i></article>`).join('');
  $$('[data-logo]').forEach((e) => { e.innerHTML = logo(Number(e.dataset.logo)); });
  $$('[data-ico]').forEach((e) => { e.innerHTML = ico(e.dataset.ico, e.closest('.node') ? 24 : 20); });

  let copy = {};
  const fill = () => {
    $$('[data-k]').forEach((el) => {
      const v = (copy[el.dataset.k] || '').trim();
      el.classList.toggle('slot', !v);
      if (!v) { el.innerHTML = ''; el.setAttribute('data-slot', el.dataset.k); return; }
      el.removeAttribute('data-slot');
      if ('long' in el.dataset) el.innerHTML = v.split(/\n{2,}/).map((p) => `<p>${esc(p).replace(/\n/g, '<br>')}</p>`).join('');
      else el.textContent = v;
    });
    const mail = $('#mail');
    if (mail) { const m = (copy['privacy.contact.email'] || '').trim(); mail.hidden = !m; mail.href = m ? `mailto:${m}` : '#'; mail.textContent = m; }
    const t = [copy['hero.title1'], copy['hero.title2']].filter(Boolean).join(' ');
    if (document.body.classList.contains('doc')) document.title = `Nocturne · ${copy['privacy.title'] || 'Privacy'}`;
    else if (t) document.title = `Nocturne · ${t}`;
  };
  fetch('/nocturne/copy.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).catch(() => ({})).then((c) => { copy = c || {}; fill(); discord(); });
  fill();

  // ---------- circuit traces ----------
  // A seeded random walk, so the background traces look the same on every visit.
  let seed = 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  function trace(x, y, steps, unit) {
    let d = `M${x} ${y}`, dir = rnd() < 0.5 ? 0 : 1;
    for (let i = 0; i < steps; i++) {
      const len = unit * (2 + Math.floor(rnd() * 6));
      if (dir === 0) x += len; else if (dir === 1) y += len; else { x += len * 0.7; y += len * 0.7; }
      d += ` L${x.toFixed(0)} ${y.toFixed(0)}`;
      dir = (dir + 1 + Math.floor(rnd() * 2)) % 3;
    }
    return { d, x, y };
  }
  function background() {
    const svg = $('#bgTraces');
    if (!svg) return;
    const w = window.innerWidth, h = Math.max(document.documentElement.scrollHeight, window.innerHeight);
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.style.height = h + 'px';
    seed = 7;
    let out = '';
    const n = Math.round((w * h) / 90000);
    for (let i = 0; i < n; i++) {
      const sx = rnd() * w, sy = rnd() * h;
      const t = trace(sx, sy, 3 + Math.floor(rnd() * 4), 14);
      const live = rnd() < 0.18;
      out += `<path d="${t.d}" class="bt${live ? ' live' : ''}" style="--d:${(rnd() * 6).toFixed(2)}s;--l:${(4 + rnd() * 5).toFixed(1)}s"/><circle cx="${sx.toFixed(0)}" cy="${sy.toFixed(0)}" r="2.4" class="bv"/><circle cx="${t.x.toFixed(0)}" cy="${t.y.toFixed(0)}" r="3" class="bv end"/>`;
    }
    svg.innerHTML = out;
  }

  // The board: the Nocturne chip in the middle, each device wired to one of its pins.
  const LAYOUT = { windows: [0.135, 0.17], android: [0.135, 0.5], iphone: [0.135, 0.83], tv: [0.865, 0.17], discord: [0.865, 0.5], cloud: [0.865, 0.83] };
  function board() {
    const b = $('#board'), svg = $('#boardSvg'), chip = $('#chipCore');
    if (!b) return;
    const mobile = window.innerWidth < 860;
    b.classList.toggle('stack', mobile);
    const W = b.clientWidth, H = b.clientHeight;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const br = b.getBoundingClientRect(), cr = chip.getBoundingClientRect();
    const cx0 = cr.left - br.left, cy0 = cr.top - br.top, cw = cr.width, ch = cr.height;
    let paths = '', vias = '', pins = '';
    const nodes = $$('.node', b);
    nodes.forEach((n, i) => {
      const key = n.dataset.node;
      if (!mobile) {
        const [px, py] = LAYOUT[key];
        n.style.left = `${px * 100}%`; n.style.top = `${py * 100}%`;
      } else { n.style.left = ''; n.style.top = ''; }
    });
    nodes.forEach((n, i) => {
      const r = n.getBoundingClientRect();
      const nx = r.left - br.left, ny = r.top - br.top, nw = r.width, nh = r.height;
      let d;
      if (!mobile) {
        const left = nx + nw / 2 < W / 2;
        const side = nodes.filter((m) => (m.getBoundingClientRect().left - br.left + m.offsetWidth / 2 < W / 2) === left);
        const k = side.indexOf(n), cnt = side.length;
        const pinY = cy0 + ch * ((k + 1) / (cnt + 1));
        const pinX = left ? cx0 : cx0 + cw;
        const sx = left ? nx + nw : nx, sy = ny + nh / 2;
        const midX = left ? sx + (pinX - sx) * (0.35 + k * 0.12) : sx - (sx - pinX) * (0.35 + k * 0.12);
        const dy = pinY - sy, cham = Math.min(Math.abs(dy), 26) * Math.sign(dy);
        d = `M${sx} ${sy} L${midX - (left ? Math.abs(cham) : -Math.abs(cham))} ${sy} L${midX} ${sy + cham} L${midX} ${pinY - cham} L${midX + (left ? Math.abs(cham) : -Math.abs(cham))} ${pinY} L${pinX} ${pinY}`;
        vias += `<circle cx="${sx}" cy="${sy}" r="4.5" class="via"/><circle cx="${midX}" cy="${(sy + pinY) / 2}" r="3" class="via sm"/>`;
        pins += `<rect x="${left ? pinX - 10 : pinX}" y="${pinY - 3}" width="10" height="6" rx="1" class="pin"/>`;
      } else {
        const sx = nx + 22, sy = ny + nh / 2, spine = 22;
        d = `M${spine} ${cy0 + ch} L${spine} ${sy - 14} L${spine + 14} ${sy} L${nx} ${sy}`;
        vias += `<circle cx="${nx}" cy="${sy}" r="4" class="via"/>`;
      }
      paths += `<path d="${d}" class="tr"/><path d="${d}" class="tr-pulse" style="--d:${(i * 0.55).toFixed(2)}s"/>`;
    });
    // decorative short traces leaving the chip's other pins
    if (!mobile) for (let i = 0; i < 6; i++) {
      const top = i < 3, x = cx0 + cw * ((i % 3) + 1) / 4, y = top ? cy0 : cy0 + ch;
      const len = 28 + (i * 13) % 40, dir = top ? -1 : 1;
      const d = `M${x} ${y} L${x} ${y + dir * len} L${x + 18} ${y + dir * (len + 18)}`;
      paths += `<path d="${d}" class="tr faint"/>`;
      vias += `<circle cx="${x + 18}" cy="${y + dir * (len + 18)}" r="3.2" class="via faint"/>`;
      pins += `<rect x="${x - 3}" y="${top ? y - 8 : y}" width="6" height="8" rx="1" class="pin"/>`;
    }
    svg.innerHTML = `<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>${paths}${vias}${pins}`;
  }
  let rt = null;
  const layout = () => { clearTimeout(rt); rt = setTimeout(() => { board(); background(); }, 60); };
  window.addEventListener('resize', layout);
  window.addEventListener('load', layout);
  layout();
  if (document.fonts) document.fonts.ready.then(layout);

  // Nodes light up when they scroll into view.
  const io = 'IntersectionObserver' in window ? new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) e.target.classList.add('in'); }), { threshold: 0.2 }) : null;
  $$('.node, .feat, .access-card, .sec-head, .chip-core').forEach((e) => (io ? io.observe(e) : e.classList.add('in')));

  // ---------- the owner's Discord (live, through Lanyard) ----------
  const STATUS = { online: 'Online', idle: 'Idle', dnd: 'Do not disturb', offline: 'Offline' };
  function discord() {
    const card = $('#dcard');
    const user = (copy['discord.username'] || '').trim();
    const id = (copy['discord.id'] || '').replace(/\D/g, '');
    const btn = $('#discordBtn');
    if (btn) { btn.href = id ? `https://discord.com/users/${id}` : 'https://discord.com/app'; }
    const set = (d) => {
      const status = d ? d.discord_status : 'offline';
      const u = d && d.discord_user;
      const name = (u && (u.global_name || u.display_name || u.username)) || user;
      const av = u && u.avatar ? `https://cdn.discordapp.com/avatars/${u.id}/${u.avatar}.${u.avatar.startsWith('a_') ? 'gif' : 'png'}?size=160` : `https://cdn.discordapp.com/embed/avatars/${id ? Number(BigInt(id) >> 22n) % 6 : 0}.png`;
      if (card) {
        $('#dcAv').src = av;
        $('#dcName').textContent = name;
        $('#dcUser').textContent = u ? u.username : user;
        $('#dcDot').className = `st-dot big ${status}`;
        $('#dcStatus').innerHTML = `<span class="st-dot ${status}"></span>${STATUS[status] || status}`;
        const act = d && (d.activities || []).find((a) => a.type === 2 || a.type === 0);
        const box = $('#dcAct');
        box.hidden = !act;
        if (act) { $('#dcActT').textContent = act.details || act.name; $('#dcActS').textContent = act.state || act.name; }
        card.classList.toggle('live', status !== 'offline');
      }
      const mini = $('#ownerMini');
      if (mini) { $('#ownerMiniAv').innerHTML = `<img src="${esc(av)}" alt="">`; $('#ownerMiniName').textContent = name; $('#ownerMiniDot').className = `st-dot ${status}`; mini.hidden = !name; }
    };
    set(null);
    if (!id) return;
    const poll = () => fetch(`https://api.lanyard.rest/v1/users/${id}`).then((r) => r.json()).then((j) => { if (j && j.success) set(j.data); }).catch(() => {});
    poll();
    setInterval(poll, 30000);
  }
})();
