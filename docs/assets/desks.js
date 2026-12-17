/* SplitDesk demo engine: two simulated displays, each with a strip of desktops.
   mode "windows"   -> both displays share one desktop track (how Windows behaves)
   mode "splitdesk" -> every display has its own track (how SplitDesk behaves)          */
(function (global) {
  'use strict';

  /* ---------- helpers ---------- */
  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const clampi = (x, a, b) => Math.min(b, Math.max(a, x));
  const ln = (w, cls = '') => `<p class="ln ${cls}" style="width:${Math.round(w)}%"></p>`;
  function lines(r, n, min, max, cls = '') {
    let s = '';
    for (let i = 0; i < n; i++) {
      s += ln(min + r() * (max - min), cls);
    }
    return s;
  }

  /* ---------- app window bodies ---------- */
  const BODIES = {
    notes(r) {
      const side = ['Inbox', 'Launch plan', 'Ideas', 'Archive']
        .map((x, i) => `<span class="${i === 1 ? 'on' : ''}">${x}</span>`).join('');
      return `<div class="notes"><div class="side">${side}</div><div class="doc"><h5>Launch plan</h5>${lines(r, 2, 70, 96)}
        <div class="chk done"><i></i>${ln(52)}</div><div class="chk done"><i></i>${ln(66)}</div>
        <div class="chk"><i></i>${ln(44)}</div><div class="chk"><i></i>${ln(58)}</div>${lines(r, 3, 45, 92)}</div></div>`;
    },
    sticky() {
      return `<div class="sticky-in"><h6>Today</h6>${ln(82, 'dk')}${ln(60, 'dk')}${ln(72, 'dk')}</div>`;
    },
    code(r) {
      const cols = ['c1', 'c2', 'c3', 'c4', 'c5'];
      let s = '<div class="code">';
      for (let i = 0; i < 20; i++) {
        const indent = [0, 1, 1, 2, 2, 3][Math.floor(r() * 6)];
        let row = `<div class="cl"><em>${i + 1}</em><span style="width:${indent * 3}%"></span>`;
        const tokens = 1 + Math.floor(r() * 4);
        for (let j = 0; j < tokens; j++) {
          row += `<span class="tk ${cols[Math.floor(r() * 5)]}" style="width:${4 + Math.round(r() * 13)}%"></span>`;
        }
        s += row + '</div>';
      }
      return s + '</div>';
    },
    term() {
      return `<div class="term"><p><b>PS&gt;</b> .\\build-release.ps1</p><p class="dim">Building SplitDesk 1.0.0…</p>
        <p class="ok">✓ 50 / 50 checks passed</p><p class="ok">✓ SplitDesk-1.0.0-Setup.exe</p><p><b>PS&gt;</b> <span class="caret"></span></p></div>`;
    },
    mail(r) {
      const names = ['Priya', 'Arjun', 'Design team', 'GitHub', 'Neha', 'Rahul'];
      const list = names.map((n, i) => `<div class="mrow ${i === 0 ? 'on' : ''}"><i style="background:hsl(${(i * 57 + 200) % 360} 70% 62%)"></i>
        <div><span>${n}</span>${ln(55 + r() * 40)}</div></div>`).join('');
      return `<div class="mail"><div class="mlist">${list}</div><div class="mread"><h5>Release day 🎉</h5>
        <div class="from"><i></i><span>Priya · 9:12</span></div>${lines(r, 7, 55, 98)}
        <div class="btnrow"><span class="pill">Reply</span><span class="pill ghost">Forward</span></div></div></div>`;
    },
    music() {
      const eq = Array.from({ length: 16 }, (_, i) => `<b style="--d:${((i * 0.37) % 1).toFixed(2)}s"></b>`).join('');
      return `<div class="music"><div class="art"></div><div class="meta"><h5>Night Drive</h5><span>Synthwave mix</span>
        <div class="prog"><i></i></div><div class="ctrls"><i></i><i class="play"></i><i></i></div></div><div class="eq">${eq}</div></div>`;
    },
    chat(r) {
      let s = '<div class="chat">';
      for (let i = 0; i < 7; i++) {
        s += `<div class="bub ${i % 2 ? 'me' : ''}" style="width:${Math.round(45 + r() * 42)}%"></div>`;
      }
      return s + '<div class="cbar"></div></div>';
    },
    call() {
      const people = [
        ['Priya', 'PK', '#ff7a59', '#ffb36b'],
        ['Arjun', 'AS', '#5b7cff', '#8fb0ff'],
        ['Neha', 'NR', '#18b58f', '#7be3c0'],
        ['You', 'CY', '#a45bff', '#ff7ad9'],
      ];
      const tiles = people.map((p, i) => `<div class="tile ${i === 0 ? 'speak' : ''}" style="--a:${p[2]};--b:${p[3]}">
        <div class="av">${p[1]}</div><span class="nm">${p[0]}</span></div>`).join('');
      return `<div class="call"><div class="tiles">${tiles}</div><div class="cctl"><i></i><i></i><i></i><i class="end"></i></div>
        <span class="live">● LIVE 24:18</span></div>`;
    },
    photos(r) {
      let s = '<div class="photos">';
      for (let i = 0; i < 12; i++) {
        s += `<div class="ph" style="--h:${Math.round((i * 41 + r() * 50) % 360)}"></div>`;
      }
      return s + '</div>';
    },
    palette(r) {
      const sw = ['#ff6b6b', '#ffb547', '#ffe066', '#4ade80', '#38bdf8', '#7b5cff']
        .map(c => `<i style="background:${c}"></i>`).join('');
      return `<div class="pal"><div class="sws">${sw}</div>${lines(r, 4, 50, 95)}</div>`;
    },
    browser(r) {
      const cards = [0, 1, 2].map(() => `<div class="cd"><i></i>${ln(72)}${ln(48)}</div>`).join('');
      return `<div class="browser"><div class="addr"><i></i><span>chandanydv0402.github.io/SplitDesk</span></div>
        <div class="page"><div class="hero-b"><h5>Every display. Its own desktops.</h5>${ln(62)}${ln(44)}<span class="pill">Download</span></div>
        <div class="cards">${cards}</div>${lines(r, 4, 60, 98)}</div></div>`;
    },
    dash(r) {
      const kpis = [['Active users', '12.4k', '+18%'], ['Sessions', '48.1k', '+9%'], ['Avg. time', '6m 12s', '+4%'], ['Bounce', '21%', '−3%']]
        .map(k => `<div class="kpi"><span>${k[0]}</span><strong>${k[1]}</strong><em>${k[2]}</em></div>`).join('');
      let bars = '';
      for (let i = 0; i < 14; i++) {
        bars += `<b style="height:${Math.round(25 + r() * 70)}%"></b>`;
      }
      const path = 'M0,40 C10,35 15,38 25,30 S40,20 50,24 S65,10 75,14 S90,6 100,8';
      return `<div class="dash"><div class="kpis">${kpis}</div><div class="charts"><div class="chart bars">${bars}</div>
        <div class="chart line"><svg viewBox="0 0 100 50" preserveAspectRatio="none"><path d="${path} L100,50 L0,50Z" fill="rgba(91,124,255,.16)"/>
        <path d="${path}" fill="none" stroke="#5b7cff" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg><div class="donut"></div></div></div></div>`;
    },
  };
  const APP_COLOR = {
    notes: '#f2b01e', code: '#0a84ff', term: '#3a3a44', mail: '#0a6cff', music: '#ff4f8b', chat: '#7b5cff',
    call: '#5b5fc7', photos: '#00a2ad', palette: '#ff7a59', browser: '#20a4f3', dash: '#16a34a',
  };

  /* ---------- desktops on each display ---------- */
  const DESKS = {
    L: [
      { wp: 'wp-blue', name: 'Notes', wins: [
        { k: 'notes', t: 'Launch plan — Notes', x: 7, y: 7, w: 58, h: 72 },
        { k: 'sticky', x: 69, y: 12, w: 24, h: 34 } ] },
      { wp: 'wp-night', name: 'Code', wins: [
        { k: 'code', t: 'Overview.cs — SplitDesk', x: 5, y: 5, w: 66, h: 76, dark: 1 },
        { k: 'term', t: 'Terminal', x: 50, y: 45, w: 45, h: 38, dark: 1 } ] },
      { wp: 'wp-teal', name: 'Mail', wins: [
        { k: 'mail', t: 'Inbox — Mail', x: 6, y: 6, w: 86, h: 77 } ] },
      { wp: 'wp-sunset', name: 'Music', wins: [
        { k: 'music', t: 'Music', x: 9, y: 9, w: 44, h: 74, dark: 1 },
        { k: 'chat', t: 'Chat', x: 58, y: 16, w: 34, h: 62 } ] },
    ],
    M: [
      { wp: 'wp-rose', name: 'Call', wins: [
        { k: 'call', t: 'Weekly sync — Meeting', x: 6, y: 6, w: 62, h: 79, dark: 1 },
        { k: 'chat', t: 'Meeting chat', x: 71, y: 12, w: 24, h: 66 } ] },
      { wp: 'wp-aurora', name: 'Design', wins: [
        { k: 'photos', t: 'Brand shoot — Photos', x: 5, y: 6, w: 60, h: 79 },
        { k: 'palette', t: 'Colours', x: 68, y: 20, w: 26, h: 50 } ] },
      { wp: 'wp-dune', name: 'Docs', wins: [
        { k: 'browser', t: 'SplitDesk — Browser', x: 9, y: 5, w: 82, h: 81 } ] },
      { wp: 'wp-mint', name: 'Stats', wins: [
        { k: 'dash', t: 'Analytics', x: 5, y: 6, w: 90, h: 80 } ] },
    ],
  };
  const EXTRA_WALLS = ['wp-plain', 'wp-lilac', 'wp-ocean'];

  function winHTML(w, r) {
    const style = `left:${w.x}%;top:${w.y}%;width:${w.w}%;height:${w.h}%`;
    const body = BODIES[w.k](r);
    if (w.k === 'sticky') {
      return `<div class="win sticky" style="${style}">${body}</div>`;
    }
    return `<div class="win k-${w.k} ${w.dark ? 'dark' : ''}" style="${style}"><div class="tb"><span class="ic" style="background:${APP_COLOR[w.k]}"></span>
      <span class="ttl">${w.t}</span><span class="ctl"><i class="mn"></i><i class="mx"></i><i class="cx"></i></span></div><div class="bd">${body}</div></div>`;
  }

  const TASKBAR = `<div class="taskbar"><div class="tb-mid"><i class="start"></i><i class="search"></i>
    <i style="--c:#f2b01e"></i><i style="--c:#0a84ff"></i><i style="--c:#7b5cff"></i><i style="--c:#16a34a"></i><i style="--c:#ff4f8b"></i></div>
    <div class="tb-right"><i class="sd"></i><span>9:41</span></div></div>`;
  const SCREEN = `<div class="ov-bg"></div><div class="viewport"><div class="strip"></div></div><div class="ov-strip"></div>
    ${TASKBAR}<div class="hud"></div><div class="ring"></div><div class="fingers"><i></i><i></i><i></i></div>`;
  const RIG = `<div class="device laptop"><div class="lid"><div class="screen" data-id="L">${SCREEN}</div></div><div class="base"><i></i></div></div>
    <div class="device monitor"><div class="bezel"><div class="screen" data-id="M">${SCREEN}</div></div><div class="neck"></div><div class="foot"></div></div>
    <div class="fake-cursor"></div>`;

  /* ---------- animation engine ---------- */
  const SWITCH_K = 240;
  const SWITCH_C = 2 * Math.sqrt(SWITCH_K) * 0.9;
  const OV_K = 300;
  const OV_C = 2 * Math.sqrt(OV_K);
  const STEP = 1.02;            // a desktop plus the 2% gap between desktops
  const MAX_DESKS = 6;

  const engine = { rigs: new Set(), running: false, last: 0 };
  function frame(now) {
    const dt = Math.min(0.034, Math.max(0.001, (now - engine.last) / 1000));
    engine.last = now;
    let busy = false;
    engine.rigs.forEach(rig => {
      if (rig.step(dt, now)) {
        busy = true;
      }
    });
    if (busy) {
      requestAnimationFrame(frame);
    } else {
      engine.running = false;
    }
  }
  function kick() {
    if (!engine.running) {
      engine.running = true;
      engine.last = performance.now();
      requestAnimationFrame(frame);
    }
  }
  function springStep(o, p, v, target, k, c, dt) {
    const n = 4;
    const h = dt / n;
    for (let i = 0; i < n; i++) {
      const a = -k * (o[p] - target) - c * o[v];
      o[v] += a * h;
      o[p] += o[v] * h;
    }
  }
  function rubber(x, max) {
    if (x < 0) {
      return -0.32 * (-x) / (1 + (-x));
    }
    if (x > max) {
      const e = x - max;
      return max + 0.32 * e / (1 + e);
    }
    return x;
  }
  function velocity(samples) {
    if (samples.length < 2) {
      return { x: 0, y: 0 };
    }
    const last = samples[samples.length - 1];
    let first = samples[0];
    for (const s of samples) {
      if (last[0] - s[0] <= 100) {
        first = s;
        break;
      }
    }
    const dt = Math.max(1, last[0] - first[0]) / 1000;
    return { x: (last[1] - first[1]) / dt, y: (last[2] - first[2]) / dt };
  }
  const newTrack = () => ({ pos: 0, vel: 0, target: 0, order: [0, 1, 2, 3], dragging: false });

  /* ---------- one display ---------- */
  class Screen {
    constructor(rig, id, el) {
      this.rig = rig;
      this.id = id;
      this.el = el;
      this.vp = el.querySelector('.viewport');
      this.strip = el.querySelector('.strip');
      this.ovs = el.querySelector('.ov-strip');
      this.ovbg = el.querySelector('.ov-bg');
      this.hud = el.querySelector('.hud');
      this.ring = el.querySelector('.ring');
      this.fingers = el.querySelector('.fingers');
      this.desks = {};
      this.w = 1;
      this.h = 1;
      this.scale = 1;
      this.hudStart = -1e9;
      this.hudManual = null;
      this.thumbsBuilt = false;
      this.g = null;
      if (!rig.manual) {
        this.bindInput();
      }
    }
    get n() {
      return this.track.order.length;
    }
    get index() {
      return clampi(Math.round(this.track.target), 0, this.n - 1);
    }
    desk(id) {
      if (!this.desks[id]) {
        const base = DESKS[this.id][id];
        const def = base || { wp: EXTRA_WALLS[(id - 4) % EXTRA_WALLS.length], wins: [] };
        const d = document.createElement('div');
        d.className = 'desk ' + def.wp;
        d.dataset.wp = def.wp;
        d.innerHTML = def.wins.map(w => winHTML(w, rng(id * 31 + (this.id === 'L' ? 7 : 13)))).join('');
        this.desks[id] = d;
      }
      return this.desks[id];
    }
    rebuild() {
      this.strip.replaceChildren(...this.track.order.map(id => this.desk(id)));
      this.thumbsBuilt = false;
    }
    measure() {
      this.w = this.vp.offsetWidth || 1;
      this.h = this.vp.offsetHeight || 1;
      const r = this.el.getBoundingClientRect();
      this.scale = r.width / (this.el.offsetWidth || 1) || 1;
    }
    buildThumbs() {
      const frag = document.createDocumentFragment();
      this.track.order.forEach((id, i) => {
        const t = document.createElement('div');
        t.className = 'thumb';
        t.dataset.i = i;
        const sc = document.createElement('div');
        sc.className = 'thumb-screen';
        sc.appendChild(this.desk(id).cloneNode(true));
        const label = document.createElement('span');
        label.textContent = `Desktop ${i + 1}`;
        t.append(sc, label);
        frag.appendChild(t);
      });
      if (!this.rig.manual && this.n < MAX_DESKS) {
        const add = document.createElement('div');
        add.className = 'thumb-add';
        add.title = 'New desktop';
        add.textContent = '+';
        frag.appendChild(add);
      }
      this.ovs.replaceChildren(frag);
      this.thumbsBuilt = true;
      this.thumbOn = -1;
    }
    flashHud(i) {
      this.hud.textContent = `Desktop ${i + 1}`;
      this.hudStart = performance.now();
    }
    setHud(text, a) {
      if (text != null) {
        this.hud.textContent = text;
      }
      this.hudManual = a;
    }
    setRing(color, a) {
      this.ring.style.setProperty('--ring', color);
      this.ring.style.opacity = a;
    }
    setFingers(a, x, y) {
      this.fingers.style.opacity = a;
      this.fingers.style.left = `${x * 100}%`;
      this.fingers.style.top = `${y * 100}%`;
    }
    render(now) {
      const tr = this.track;
      const ov = this.rig.ov;
      const step = this.w * STEP;
      this.strip.style.transform = `translate3d(${(-tr.pos * step).toFixed(2)}px,0,0)`;
      if (ov > 0.0005) {
        this.vp.style.transform = `scale(${(1 - 0.3 * ov).toFixed(4)})`;
        this.vp.style.borderRadius = `${(ov * 1.4).toFixed(3)}cqw`;
        this.vp.style.boxShadow = `0 ${(2 * ov).toFixed(2)}cqw ${(5 * ov).toFixed(2)}cqw rgba(0,0,0,${(0.45 * ov).toFixed(3)})`;
      } else {
        this.vp.style.transform = 'none';
        this.vp.style.borderRadius = '0';
        this.vp.style.boxShadow = 'none';
      }
      this.ovs.style.opacity = ov.toFixed(3);
      this.ovs.style.transform = `translateY(${(-(1 - ov) * 35).toFixed(2)}%)`;
      this.ovs.style.pointerEvents = ov > 0.6 ? 'auto' : 'none';
      this.ovbg.style.opacity = ov.toFixed(3);
      const cur = tr.order[clampi(Math.round(tr.pos), 0, this.n - 1)];
      if (cur !== this.bgFor) {
        this.bgFor = cur;
        this.ovbg.className = 'ov-bg ' + this.desk(cur).dataset.wp;
      }
      if (ov > 0.001 && !this.thumbsBuilt) {
        this.buildThumbs();
      }
      if (this.thumbsBuilt) {
        const on = this.index;
        if (on !== this.thumbOn) {
          this.thumbOn = on;
          this.ovs.querySelectorAll('.thumb').forEach((t, i) => t.classList.toggle('on', i === on));
        }
      }
      let a;
      if (this.hudManual != null) {
        a = this.hudManual;
      } else {
        const e = (now - this.hudStart) / 1000;
        a = e < 0 ? 0 : e < 0.14 ? e / 0.14 : e < 1.0 ? 1 : e < 1.35 ? 1 - (e - 1.0) / 0.35 : 0;
      }
      this.hud.style.opacity = a.toFixed(3);
      this.hud.style.transform = `translate(-50%, ${(-(1 - a) * 40).toFixed(1)}%) scale(${(0.94 + 0.06 * a).toFixed(3)})`;
      return this.hudManual == null && a > 0;
    }

    /* ----- input ----- */
    bindInput() {
      const el = this.el;
      el.addEventListener('pointerdown', e => this.down(e));
      el.addEventListener('pointermove', e => this.move(e));
      el.addEventListener('pointerup', e => this.up(e));
      el.addEventListener('pointercancel', e => this.up(e));
      el.addEventListener('wheel', e => this.wheel(e), { passive: false });
      el.addEventListener('pointerenter', () => {
        this.rig.hover = this;
      });
      el.addEventListener('dragstart', e => e.preventDefault());
    }
    down(e) {
      if (e.button !== 0 || this.g) {
        return;
      }
      this.measure();
      this.rig.touched();
      const rig = this.rig;
      if (rig.ov > 0.5 || rig.ovTarget === 1) {
        const add = e.target.closest('.thumb-add');
        if (add) {
          this.addDesk();
          return;
        }
        const thumb = e.target.closest('.thumb');
        this.el.setPointerCapture(e.pointerId);
        if (thumb) {
          this.thumbDown(e, thumb);
        } else {
          this.g = { kind: 'ovclick', x0: e.clientX, y0: e.clientY, samples: [[e.timeStamp, e.clientX, e.clientY]] };
        }
        return;
      }
      this.el.setPointerCapture(e.pointerId);
      this.g = {
        kind: '?', x0: e.clientX, y0: e.clientY, pos0: this.track.pos, idx0: this.index,
        samples: [[e.timeStamp, e.clientX, e.clientY]],
      };
    }
    move(e) {
      const g = this.g;
      if (!g) {
        return;
      }
      if (g.kind === 'thumb') {
        this.thumbMove(e);
        return;
      }
      g.samples.push([e.timeStamp, e.clientX, e.clientY]);
      if (g.samples.length > 8) {
        g.samples.shift();
      }
      const dx = e.clientX - g.x0;
      const dy = e.clientY - g.y0;
      if (g.kind === 'ovclick') {
        if (dy > 12 && Math.abs(dy) > Math.abs(dx)) {
          g.kind = 'v';
          g.ov0 = this.rig.ov;
          g.y0 = e.clientY;
          this.rig.ovDrag = true;
        }
        return;
      }
      if (g.kind === '?') {
        if (Math.hypot(dx, dy) < 6) {
          return;
        }
        g.kind = Math.abs(dx) >= Math.abs(dy) ? 'h' : 'v';
        if (g.kind === 'h') {
          this.track.dragging = true;
          g.pos0 = this.track.pos;
          g.x0 = e.clientX;
        } else {
          this.rig.ovDrag = true;
          g.ov0 = this.rig.ov;
          g.y0 = e.clientY;
        }
        this.el.classList.add('grabbing');
      }
      if (g.kind === 'h') {
        const raw = g.pos0 - (e.clientX - g.x0) / (this.w * STEP * this.scale);
        this.track.pos = rubber(raw, this.n - 1);
        this.rig.dragNote(this);
      } else if (g.kind === 'v') {
        this.rig.ov = clamp(g.ov0 - (e.clientY - g.y0) / (this.h * this.scale * 0.45));
      }
      kick();
    }
    up(e) {
      const g = this.g;
      if (!g) {
        return;
      }
      this.g = null;
      this.el.classList.remove('grabbing');
      if (g.kind === 'thumb') {
        this.thumbUp(g);
        kick();
        return;
      }
      if (g.kind === 'ovclick') {
        if (Math.hypot(e.clientX - g.x0, e.clientY - g.y0) < 8) {
          this.rig.setOverview(false);
        }
        return;
      }
      const v = velocity(g.samples);
      if (g.kind === 'h') {
        const tr = this.track;
        tr.dragging = false;
        const vel = -v.x / (this.w * STEP * this.scale);
        let t = Math.round(tr.pos + vel * 0.14);
        t = clampi(t, g.idx0 - 1, g.idx0 + 1);
        t = clampi(t, 0, this.n - 1);
        tr.vel = clamp(vel, -6, 6) * 0.7;
        this.goTo(t);
      } else if (g.kind === 'v') {
        const rig = this.rig;
        rig.ovDrag = false;
        const vy = -v.y / (this.h * this.scale * 0.45);
        rig.ovVel = clamp(vy, -8, 8);
        rig.setOverview(rig.ov + vy * 0.15 > 0.4);
      }
      kick();
    }
    wheel(e) {
      if (this.rig.ov > 0.5 || Math.abs(e.deltaX) <= Math.abs(e.deltaY)) {
        return;
      }
      e.preventDefault();
      this.rig.touched();
      if (!this.wg) {
        this.measure();
        this.wg = { pos0: this.track.pos, acc: 0, idx0: this.index, samples: [] };
        this.track.dragging = true;
      }
      const unit = this.w * STEP * this.scale;
      this.wg.acc += e.deltaX * (e.deltaMode === 1 ? 18 : 1);
      this.track.pos = rubber(this.wg.pos0 + this.wg.acc / unit, this.n - 1);
      this.wg.samples.push([e.timeStamp, -this.wg.acc, 0]);
      if (this.wg.samples.length > 8) {
        this.wg.samples.shift();
      }
      this.rig.dragNote(this);
      clearTimeout(this.wheelTimer);
      this.wheelTimer = setTimeout(() => this.wheelEnd(), 110);
      kick();
    }
    wheelEnd() {
      const g = this.wg;
      this.wg = null;
      if (!g) {
        return;
      }
      const tr = this.track;
      tr.dragging = false;
      const vel = -velocity(g.samples).x / (this.w * STEP * this.scale);
      let t = Math.round(tr.pos + vel * 0.1);
      t = clampi(clampi(t, g.idx0 - 1, g.idx0 + 1), 0, this.n - 1);
      this.goTo(t);
    }
    goTo(t) {
      const tr = this.track;
      const from = clampi(Math.round(tr.target), 0, this.n - 1);
      t = clampi(t, 0, this.n - 1);
      tr.target = t;
      if (t !== from) {
        this.rig.screensOf(tr).forEach(s => s.flashHud(t));
        if (this.rig.onSwitch) {
          this.rig.onSwitch(this.id, from, t, this.rig.mode);
        }
      }
      kick();
    }

    /* ----- overview thumbnails ----- */
    thumbDown(e, th) {
      const thumbs = [...this.ovs.querySelectorAll('.thumb')];
      const r0 = thumbs[0].getBoundingClientRect();
      const slot = thumbs.length > 1 ? thumbs[1].getBoundingClientRect().left - r0.left : r0.width;
      this.g = { kind: 'thumb', i: +th.dataset.i, th, thumbs, slot, x0: e.clientX, y0: e.clientY, moved: false, to: +th.dataset.i };
    }
    thumbMove(e) {
      const g = this.g;
      const dx = e.clientX - g.x0;
      const dy = e.clientY - g.y0;
      if (!g.moved) {
        if (Math.hypot(dx, dy) < 5) {
          return;
        }
        g.moved = true;
        g.th.classList.add('lift');
      }
      g.th.style.transform = `translate(${dx}px, ${dy * 0.3}px) scale(1.08)`;
      const to = clampi(Math.round(g.i + dx / g.slot), 0, g.thumbs.length - 1);
      if (to !== g.to) {
        g.to = to;
        g.thumbs.forEach((t, j) => {
          if (j === g.i) {
            return;
          }
          let s = 0;
          if (g.i < to && j > g.i && j <= to) {
            s = -1;
          }
          if (g.i > to && j < g.i && j >= to) {
            s = 1;
          }
          t.style.transform = s ? `translateX(${s * g.slot}px)` : '';
        });
      }
    }
    thumbUp(g) {
      if (!g.moved) {
        this.goTo(g.i);
        this.rig.setOverview(false);
        return;
      }
      const tr = this.track;
      const activeId = tr.order[this.index];
      const [id] = tr.order.splice(g.i, 1);
      tr.order.splice(g.to, 0, id);
      const ni = tr.order.indexOf(activeId);
      tr.pos += ni - Math.round(tr.target);
      tr.target = ni;
      this.rig.rebuildTrack(tr);
      if (this.rig.onReorder && g.to !== g.i) {
        this.rig.onReorder(this.id, this.rig.mode);
      }
    }
    addDesk() {
      const tr = this.track;
      if (tr.order.length >= MAX_DESKS) {
        return;
      }
      tr.order.push(Math.max(...tr.order) + 1);
      this.rig.rebuildTrack(tr);
      kick();
    }
  }

  /* ---------- a laptop + monitor ---------- */
  class Rig {
    constructor(root, opts = {}) {
      this.root = root;
      this.mode = opts.mode || 'splitdesk';
      this.manual = !!opts.manual;
      this.onSwitch = opts.onSwitch || null;
      this.onReorder = opts.onReorder || null;
      this.onOverview = opts.onOverview || null;
      this.onFirstTouch = opts.onFirstTouch || null;
      this.ov = 0;
      this.ovVel = 0;
      this.ovTarget = 0;
      this.ovDrag = false;
      root.classList.add('rig');
      root.innerHTML = RIG;
      this.cursor = root.querySelector('.fake-cursor');
      this.screens = {
        L: new Screen(this, 'L', root.querySelector('[data-id="L"]')),
        M: new Screen(this, 'M', root.querySelector('[data-id="M"]')),
      };
      this.hover = this.screens.L;
      this.applyMode();
      engine.rigs.add(this);
      new ResizeObserver(() => {
        this.measure();
        this.renderAll();
      }).observe(root);
      this.measure();
      this.renderAll();
    }
    get list() {
      return [this.screens.L, this.screens.M];
    }
    screensOf(track) {
      return this.list.filter(s => s.track === track);
    }
    applyMode() {
      if (this.mode === 'windows') {
        const shared = newTrack();
        this.screens.L.track = shared;
        this.screens.M.track = shared;
      } else {
        this.screens.L.track = newTrack();
        this.screens.M.track = newTrack();
      }
      this.ov = 0;
      this.ovTarget = 0;
      this.ovVel = 0;
      this.list.forEach(s => s.rebuild());
      this.root.classList.toggle('mode-windows', this.mode === 'windows');
      this.root.classList.toggle('mode-splitdesk', this.mode === 'splitdesk');
    }
    setMode(mode) {
      if (mode === this.mode) {
        return;
      }
      this.mode = mode;
      this.applyMode();
      this.renderAll();
    }
    rebuildTrack(track) {
      this.screensOf(track).forEach(s => {
        s.rebuild();
        if (this.ov > 0.001) {
          s.buildThumbs();
        }
      });
      this.renderAll();
    }
    setOverview(open) {
      const was = this.ovTarget;
      this.ovTarget = open ? 1 : 0;
      if (open) {
        this.list.forEach(s => {
          if (!s.thumbsBuilt) {
            s.buildThumbs();
          }
        });
      }
      if (this.onOverview && was !== this.ovTarget) {
        this.onOverview(open, this.mode);
      }
      kick();
    }
    switchBy(screenId, delta) {
      const s = this.screens[screenId];
      this.touched();
      s.goTo(s.index + delta);
    }
    touched() {
      if (!this.wasTouched) {
        this.wasTouched = true;
        if (this.onFirstTouch) {
          this.onFirstTouch();
        }
      }
    }
    dragNote() {}
    measure() {
      this.list.forEach(s => s.measure());
    }
    renderAll(now = performance.now()) {
      this.list.forEach(s => s.render(now));
    }
    step(dt, now) {
      if (this.manual) {
        return false;
      }
      let busy = false;
      const tracks = new Set(this.list.map(s => s.track));
      tracks.forEach(tr => {
        if (tr.dragging) {
          busy = true;
          return;
        }
        if (Math.abs(tr.pos - tr.target) > 2e-4 || Math.abs(tr.vel) > 2e-3) {
          springStep(tr, 'pos', 'vel', tr.target, SWITCH_K, SWITCH_C, dt);
          busy = true;
        } else {
          tr.pos = tr.target;
          tr.vel = 0;
        }
      });
      if (this.ovDrag) {
        busy = true;
      } else if (Math.abs(this.ov - this.ovTarget) > 2e-4 || Math.abs(this.ovVel) > 2e-3) {
        springStep(this, 'ov', 'ovVel', this.ovTarget, OV_K, OV_C, dt);
        this.ov = clamp(this.ov, -0.05, 1.05);
        busy = true;
      } else {
        this.ov = this.ovTarget;
        this.ovVel = 0;
      }
      this.list.forEach(s => {
        if (s.render(now)) {
          busy = true;
        }
        if (s.g || s.wg) {
          busy = true;
        }
      });
      return busy;
    }
    /* position of a point on a screen, in rig pixels (for the scripted cursor) */
    point(screenId, fx, fy) {
      const s = this.screens[screenId].el;
      let x = 0;
      let y = 0;
      let node = s;
      while (node && node !== this.root) {
        x += node.offsetLeft;
        y += node.offsetTop;
        node = node.offsetParent;
      }
      return { x: x + fx * s.offsetWidth, y: y + fy * s.offsetHeight };
    }
    setCursor(x, y, a, press = 0) {
      this.cursor.style.opacity = a;
      this.cursor.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${(1 - 0.12 * press).toFixed(3)})`;
    }
  }

  /* ---------- timeline helpers (scripted demos and the video) ---------- */
  function settle(tau, omega = 11) {
    if (tau <= 0) {
      return 0;
    }
    return 1 - (1 + omega * tau) * Math.exp(-omega * tau);
  }
  function ease(u) {
    u = clamp(u);
    return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
  }

  global.SplitDeskDemo = { Rig, kick, settle, ease, clamp, DESKS };
})(window);
