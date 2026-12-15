'use strict';
// Nocturne page: icons, the circuit-trace background, fade-ins, and the live Discord card.

// Your Discord user ID (numbers only) for the live status and profile link.
// Discord: Settings > Advanced > Developer Mode on, then right-click your name > Copy User ID.
// The status comes from Lanyard, so also join their server once: https://discord.gg/lanyard
const DISCORD_ID = '869329103424192522';
const DISCORD_NAME = 'mrbit_100';
// Shown until Lanyard has your live data (and if it's ever unreachable).
const DISCORD_DISPLAY = 'MrBit';
const DISCORD_AVATAR = '2a5d7fb4ec53f0902e19f18fc8ed8ddb';
const DISCORD_DECORATION = 'a_26bc424aca3f6400c09c4dfa9eff5686'; // avatar decoration (the frame around the picture)
// Banner: without Nitro Discord shows a colour taken from your picture, which is what happens when these are empty.
// Put a hex colour here (like '#1f6f9f') if you picked your own banner colour, or an image URL if you get a Nitro banner.
const DISCORD_BANNER_COLOR = '';
const DISCORD_BANNER_IMAGE = '';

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
  // Official brand logos (Simple Icons, CC0). Samsung is a wordmark, so it gets a wide, cropped box.
  const BRAND = {
    windows: 'M0,0H11.377V11.372H0ZM12.623,0H24V11.372H12.623ZM0,12.623H11.377V24H0Zm12.623,0H24V24H12.623',
    android: 'M18.4395 5.5586c-.675 1.1664-1.352 2.3318-2.0274 3.498-.0366-.0155-.0742-.0286-.1113-.043-1.8249-.6957-3.484-.8-4.42-.787-1.8551.0185-3.3544.4643-4.2597.8203-.084-.1494-1.7526-3.021-2.0215-3.4864a1.1451 1.1451 0 0 0-.1406-.1914c-.3312-.364-.9054-.4859-1.379-.203-.475.282-.7136.9361-.3886 1.5019 1.9466 3.3696-.0966-.2158 1.9473 3.3593.0172.031-.4946.2642-1.3926 1.0177C2.8987 12.176.452 14.772 0 18.9902h24c-.119-1.1108-.3686-2.099-.7461-3.0683-.7438-1.9118-1.8435-3.2928-2.7402-4.1836a12.1048 12.1048 0 0 0-2.1309-1.6875c.6594-1.122 1.312-2.2559 1.9649-3.3848.2077-.3615.1886-.7956-.0079-1.1191a1.1001 1.1001 0 0 0-.8515-.5332c-.5225-.0536-.9392.3128-1.0488.5449zm-.0391 8.461c.3944.5926.324 1.3306-.1563 1.6503-.4799.3197-1.188.0985-1.582-.4941-.3944-.5927-.324-1.3307.1563-1.6504.4727-.315 1.1812-.1086 1.582.4941zM7.207 13.5273c.4803.3197.5506 1.0577.1563 1.6504-.394.5926-1.1038.8138-1.584.4941-.48-.3197-.5503-1.0577-.1563-1.6504.4008-.6021 1.1087-.8106 1.584-.4941z',
    apple: 'M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701',
    samsung: 'M19.8166 10.2808l.0459 2.6934h-.023l-.7793-2.6934h-1.2837v3.3925h.8481l-.0458-2.785h.023l.8366 2.785h1.2264v-3.3925zm-16.149 0l-.6418 3.427h.9284l.4699-3.1175h.0229l.4585 3.1174h.9169l-.6304-3.4269zm5.1805 0l-.424 2.6132h-.023l-.424-2.6132H6.5788l-.0688 3.427h.8596l.023-3.0832h.0114l.573 3.0831h.8711l.5731-3.083h.023l.0228 3.083h.8596l-.0802-3.4269zm-7.2664 2.4527c.0343.0802.0229.1949.0114.2522-.0229.1146-.1031.2292-.3324.2292-.2177 0-.3438-.126-.3438-.3095v-.3323H0v.2636c0 .7679.6074.9971 1.2493.9971.6189 0 1.1346-.2178 1.2149-.7794.0458-.298.0114-.4928 0-.5616-.1605-.722-1.467-.9283-1.5588-1.3295-.0114-.0688-.0114-.1375 0-.1834.023-.1146.1032-.2292.3095-.2292.2063 0 .321.126.321.3095v.2063h.8595v-.2407c0-.745-.6762-.8596-1.1576-.8596-.6074 0-1.1117.2063-1.2034.7564-.023.149-.0344.2866.0114.4585.1376.7106 1.364.9169 1.5358 1.3524m11.152 0c.0343.0803.0228.1834.0114.2522-.023.1146-.1032.2292-.3324.2292-.2178 0-.3438-.126-.3438-.3095v-.3323h-.917v.2636c0 .7564.596.9857 1.2379.9857.6189 0 1.1232-.2063 1.2034-.7794.0459-.298.0115-.4814 0-.5616-.1375-.7106-1.4327-.9284-1.5243-1.318-.0115-.0688-.0115-.1376 0-.1835.0229-.1146.1031-.2292.3094-.2292.1948 0 .321.126.321.3095v.2063h.848v-.2407c0-.745-.6647-.8596-1.146-.8596-.6075 0-1.1004.1948-1.192.7564-.023.149-.023.2866.0114.4585.1376.7106 1.341.9054 1.513 1.3524m2.8882.4585c.2407 0 .3094-.1605.3323-.2522.0115-.0343.0115-.0917.0115-.126v-2.533h.871v2.4642c0 .0688 0 .1948-.0114.2292-.0573.6419-.5616.8482-1.192.8482-.6303 0-1.1346-.2063-1.192-.8482 0-.0344-.0114-.1604-.0114-.2292v-2.4642h.871v2.533c0 .0458 0 .0916.0115.126 0 .0917.0688.2522.3095.2522m7.1518-.0344c.2522 0 .3324-.1605.3553-.2522.0115-.0343.0115-.0917.0115-.126v-.4929h-.3553v-.5043H24v.917c0 .0687 0 .1145-.0115.2292-.0573.6303-.596.8481-1.2034.8481-.6075 0-1.1461-.2178-1.2034-.8481-.0115-.1147-.0115-.1605-.0115-.2293v-1.444c0-.0574.0115-.172.0115-.2293.0802-.6419.596-.8482 1.2034-.8482s1.1347.2063 1.2034.8482c.0115.1031.0115.2292.0115.2292v.1146h-.8596v-.1948s0-.0803-.0115-.1261c-.0114-.0802-.0802-.2521-.3438-.2521-.2521 0-.321.1604-.3438.2521-.0115.0458-.0115.1032-.0115.1605v1.5702c0 .0458 0 .0916.0115.126 0 .0917.0917.2522.3323.2522',
    discord: 'M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 19.7363 19.7363 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.076.076 0 00-.0416-.1057c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923.3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099.246.1981.3728.2924a.077.077 0 01-.0066.1276 12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.698.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286zM8.02 15.3312c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.1569 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z',
  };
  const brand = (n, s) => n === 'samsung'
    ? `<svg width="${s * 3.4}" height="${s * 0.62}" viewBox="0 9.9 24 4.2" fill="currentColor" aria-label="Samsung"><path d="${BRAND.samsung}"/></svg>`
    : `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="${BRAND[n]}"/></svg>`;
  $$('[data-logo]').forEach((e) => { e.innerHTML = logo(Number(e.dataset.logo)); });
  $$('[data-brand]').forEach((e) => { e.classList.add('brand-ico', 'b-' + e.dataset.brand); e.innerHTML = brand(e.dataset.brand, Number(e.dataset.s) || 22); });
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
  const fallbackAvatar = id && DISCORD_AVATAR ? `https://cdn.discordapp.com/avatars/${id}/${DISCORD_AVATAR}.png?size=160` : `https://cdn.discordapp.com/embed/avatars/${id ? Number(BigInt(id) >> 22n) % 6 : 0}.png`;
  // Discord's default banner: the main colour of the profile picture.
  let bannerFrom = '';
  function bannerColor(src) {
    if (DISCORD_BANNER_IMAGE || DISCORD_BANNER_COLOR || !src || src === bannerFrom) return;
    bannerFrom = src;
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const c = document.createElement('canvas'); c.width = c.height = 32;
        const x = c.getContext('2d'); x.drawImage(img, 0, 0, 32, 32);
        const px = x.getImageData(0, 0, 32, 32).data, buckets = new Map();
        for (let i = 0; i < px.length; i += 4) {
          if (px[i + 3] < 200) continue;
          const k = ((px[i] >> 4) << 8) | ((px[i + 1] >> 4) << 4) | (px[i + 2] >> 4);
          const b = buckets.get(k) || [0, 0, 0, 0];
          b[0]++; b[1] += px[i]; b[2] += px[i + 1]; b[3] += px[i + 2];
          buckets.set(k, b);
        }
        const top = [...buckets.values()].sort((a, b) => b[0] - a[0])[0];
        if (top) $$('[data-dc-banner]').forEach((e) => { e.style.background = `rgb(${Math.round(top[1] / top[0])},${Math.round(top[2] / top[0])},${Math.round(top[3] / top[0])})`; });
      } catch { /* keep the default */ }
    };
    img.src = src;
  }
  $$('[data-dc-banner]').forEach((e) => {
    if (DISCORD_BANNER_IMAGE) e.style.background = `center / cover no-repeat url("${DISCORD_BANNER_IMAGE}")`;
    else if (DISCORD_BANNER_COLOR) e.style.background = DISCORD_BANNER_COLOR;
  });
  function show(d) {
    const status = d ? d.discord_status : null;
    const u = d && d.discord_user;
    const name = (u && (u.global_name || u.display_name || u.username)) || DISCORD_DISPLAY || DISCORD_NAME;
    const av = u && u.avatar ? `https://cdn.discordapp.com/avatars/${u.id}/${u.avatar}.${u.avatar.startsWith('a_') ? 'gif' : 'png'}?size=160` : fallbackAvatar;
    $$('[data-dc-avatar]').forEach((img) => { img.src = av; });
    bannerColor(av.replace(/size=\d+/, 'size=64'));
    const deco = (u && u.avatar_decoration_data && u.avatar_decoration_data.asset) || (u ? '' : DISCORD_DECORATION);
    $$('[data-dc-deco]').forEach((img) => {
      img.hidden = !deco;
      if (!deco) return;
      const still = `https://cdn.discordapp.com/avatar-decoration-presets/${deco}.png?size=160&passthrough=false`;
      const moving = `https://cdn.discordapp.com/avatar-decoration-presets/${deco}.png?size=160&passthrough=true`;
      if (img.dataset.asset !== deco) { img.dataset.asset = deco; img.src = still; }
      const card = img.closest('.dcard');
      if (card && !card.dataset.decoHover) { card.dataset.decoHover = '1'; card.addEventListener('mouseenter', () => { img.src = moving; }); card.addEventListener('mouseleave', () => { img.src = still; }); }
    });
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
