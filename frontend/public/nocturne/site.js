'use strict';
// Nocturne page: icons, the circuit-trace background, fade-ins, and the live Discord card.

// Your Discord user ID (numbers only) for the live status and profile link.
// Discord: Settings > Advanced > Developer Mode on, then right-click your name > Copy User ID.
// The status comes from Lanyard, so also join their server once: https://discord.gg/lanyard
const DISCORD_ID = '';
const DISCORD_NAME = 'mrbit_100';

(() => {
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const LOGO = { vb: '11 10 1040 1040', body: 'M82 535C82 330 420 30 640 30C880 30 980 280 980 530C980 780 880 1030 640 1030C420 1030 82 740 82 535Z', disc: 'M276 535A262 262 0 1 0 800 535A262 262 0 1 0 276 535Z' };
  const logo = (n) => `<svg width="${n}" height="${n}" viewBox="${LOGO.vb}" aria-hidden="true"><path d="${LOGO.body}" fill="#000" stroke="rgba(255,255,255,.34)" stroke-width="26"/><path d="${LOGO.disc}" fill="#FFB400"/></svg>`;
  const ICO = {
    lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>',
    chat: '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
    windows: '<rect x="3.5" y="3.5" width="7.5" height="7.5" rx="1"/><rect x="13" y="3.5" width="7.5" height="7.5" rx="1"/><rect x="3.5" y="13" width="7.5" height="7.5" rx="1"/><rect x="13" y="13" width="7.5" height="7.5" rx="1"/>',
    android: '<path d="M5 17V11a7 7 0 0 1 14 0v6a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1z"/><path d="M8 5 6.5 2.5M16 5l1.5-2.5"/><circle cx="9.5" cy="11" r=".7" fill="currentColor"/><circle cx="14.5" cy="11" r=".7" fill="currentColor"/>',
    phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="3"/><path d="M10.5 5.2h3"/>',
    spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/>',
    upload: '<path d="M12 15V3M7 8l5-5 5 5"/><path d="M5 21h14"/>',
    lyrics: '<path d="M4 6h16M4 10h10M4 14h16M4 18h8"/>',
    speed: '<path d="M4 18a8 8 0 1 1 16 0"/><path d="m12 18 4-5"/>',
    download: '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 21h14"/>',
    film: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 12h18M3 7.5h4M3 16.5h4M17 7.5h4M17 16.5h4"/>',
    tv: '<rect x="2.5" y="4.5" width="19" height="13" rx="2"/><path d="M8 21h8M12 17.5V21"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18.5 20a6.5 6.5 0 0 0-2.5-5.1"/>',
    cloud: '<path d="M17.5 19H8a5 5 0 1 1 1.1-9.9A6 6 0 0 1 20.6 11 4 4 0 0 1 17.5 19z"/>',
    back: '<path d="m15 18-6-6 6-6"/>',
  };
  const ico = (n, s) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICO[n] || ''}</svg>`;
  $$('[data-logo]').forEach((e) => { e.innerHTML = logo(Number(e.dataset.logo)); });
  $$('[data-ico]').forEach((e) => { e.style.display = 'inline-grid'; e.innerHTML = ico(e.dataset.ico, Number(e.dataset.s) || 22); });

  // ---------- circuit traces behind the page (same pattern on every visit) ----------
  let seed = 11;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  function background() {
    const svg = document.getElementById('bgTraces');
    if (!svg) return;
    const w = window.innerWidth, h = document.documentElement.scrollHeight;
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.style.height = h + 'px';
    seed = 11;
    let out = '';
    const n = Math.round((w * h) / 85000);
    for (let i = 0; i < n; i++) {
      let x = rnd() * w, y = rnd() * h;
      const sx = x, sy = y;
      let d = `M${x.toFixed(0)} ${y.toFixed(0)}`, dir = rnd() < 0.5 ? 0 : 1;
      const steps = 3 + Math.floor(rnd() * 4);
      for (let k = 0; k < steps; k++) {
        const len = 14 * (2 + Math.floor(rnd() * 6));
        if (dir === 0) x += len; else if (dir === 1) y += len; else { x += len * 0.7; y += len * 0.7; }
        d += ` L${x.toFixed(0)} ${y.toFixed(0)}`;
        dir = (dir + 1 + Math.floor(rnd() * 2)) % 3;
      }
      const live = rnd() < 0.16;
      out += `<path d="${d}" class="bt${live ? ' live' : ''}" style="--d:${(rnd() * 6).toFixed(2)}s;--l:${(4 + rnd() * 5).toFixed(1)}s"/><circle cx="${sx.toFixed(0)}" cy="${sy.toFixed(0)}" r="2.4" class="bv"/><circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="3" class="bv end"/>`;
    }
    svg.innerHTML = out;
  }
  let t = null;
  const redraw = () => { clearTimeout(t); t = setTimeout(background, 80); };
  window.addEventListener('resize', redraw);
  window.addEventListener('load', redraw);
  background();

  // ---------- fade in on scroll ----------
  const els = $$('.reveal');
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: 0.12 });
    els.forEach((e) => io.observe(e));
  } else els.forEach((e) => e.classList.add('in'));

  // ---------- Discord (live through Lanyard) ----------
  const STATUS = { online: 'Online', idle: 'Idle', dnd: 'Do not disturb', offline: 'Offline' };
  const id = String(DISCORD_ID).replace(/\D/g, '');
  $$('[data-dc-link]').forEach((a) => { a.href = id ? `https://discord.com/users/${id}` : 'https://discord.com/app'; });
  const fallbackAvatar = `https://cdn.discordapp.com/embed/avatars/${id ? Number(BigInt(id) >> 22n) % 6 : 0}.png`;
  function show(d) {
    const status = d ? d.discord_status : null;
    const u = d && d.discord_user;
    const name = (u && (u.global_name || u.display_name || u.username)) || DISCORD_NAME;
    const av = u && u.avatar ? `https://cdn.discordapp.com/avatars/${u.id}/${u.avatar}.${u.avatar.startsWith('a_') ? 'gif' : 'png'}?size=160` : fallbackAvatar;
    $$('[data-dc-avatar]').forEach((img) => { img.src = av; });
    $$('[data-dc-name]').forEach((e) => { e.textContent = name; });
    $$('[data-dc-user]').forEach((e) => { e.textContent = (u && u.username) || DISCORD_NAME; });
    $$('[data-dc-dot]').forEach((e) => { e.className = `st-dot${e.classList.contains('big') ? ' big' : ''} ${status || ''}`; });
    $$('[data-dc-status]').forEach((e) => { e.textContent = status ? STATUS[status] : 'Discord'; });
    const card = document.getElementById('dcard');
    if (card) card.classList.toggle('live', !!status && status !== 'offline');
    const act = d && (d.activities || []).find((a) => a.type === 2 || a.type === 0);
    const box = document.getElementById('dcAct');
    if (box) {
      box.hidden = !act;
      if (act) { document.getElementById('dcActT').textContent = act.details || act.name; document.getElementById('dcActS').textContent = act.state || act.name; }
    }
  }
  show(null);
  if (id) {
    const poll = () => fetch(`https://api.lanyard.rest/v1/users/${id}`).then((r) => r.json()).then((j) => { if (j && j.success) show(j.data); }).catch(() => {});
    poll();
    setInterval(poll, 30000);
  }
})();
