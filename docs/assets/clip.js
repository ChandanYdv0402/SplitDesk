/* 24-second "Windows vs SplitDesk" clip. Every frame is a pure function of time t,
   so the page can play live or be captured frame by frame (?capture). */
(function () {
  'use strict';
  const { Rig, settle, ease, clamp } = window.SplitDeskDemo;
  const DURATION = 24;
  const $ = id => document.getElementById(id);
  const stage = $('stage');
  const params = new URLSearchParams(location.search);
  const capture = params.has('capture');
  if (capture) {
    document.body.classList.add('capture');
  }

  /* ---------- kinetic text ---------- */
  function splitWords(el) {
    const grad = el.classList.contains('grad');
    el.classList.remove('grad');
    const words = [];
    const out = [];
    el.childNodes.forEach(node => {
      const isGrad = grad || (node.nodeType === 1 && node.classList.contains('grad'));
      node.textContent.split(/\s+/).filter(Boolean).forEach(word => {
        words.push({ word, isGrad });
      });
    });
    words.forEach(({ word, isGrad }, i) => {
      const outer = document.createElement('span');
      outer.className = 'w';
      const inner = document.createElement('span');
      inner.textContent = word;
      if (isGrad) {
        inner.className = 'grad';
      }
      outer.appendChild(inner);
      out.push(outer);
      if (i < words.length - 1) {
        out.push(document.createTextNode(' '));
      }
    });
    el.replaceChildren(...out);
    el._inners = [...el.querySelectorAll('.w > span')];
  }
  document.querySelectorAll('.k').forEach(splitWords);

  const easeOutQuart = u => 1 - Math.pow(1 - clamp(u), 4);
  const easeInCubic = u => Math.pow(clamp(u), 3);
  function kinetic(el, t, tin, tout = null, stagger = 0.06, dur = 0.6) {
    const visible = t >= tin && (tout === null || t < tout + 1.2);
    el.style.visibility = visible ? 'visible' : 'hidden';
    if (!visible) {
      return;
    }
    el._inners.forEach((inner, i) => {
      const p = easeOutQuart((t - tin - i * stagger) / dur);
      const q = tout === null ? 0 : easeInCubic((t - tout - i * 0.035) / 0.38);
      inner.style.transform = `translateY(${((1 - p) * 112 - q * 112).toFixed(2)}%)`;
    });
  }
  function fade(el, t, tin, tout, dur = 0.35, rise = 18) {
    const a = clamp((t - tin) / dur) * (tout === null ? 1 : 1 - clamp((t - tout) / dur));
    el.style.opacity = a.toFixed(3);
    el.style.visibility = a > 0 ? 'visible' : 'hidden';
    return { a, y: (1 - easeOutQuart((t - tin) / dur)) * rise };
  }

  /* ---------- rigs ---------- */
  const rigWin = new Rig($('rig-win'), { mode: 'windows', manual: true });
  const rigSd = new Rig($('rig-sd'), { mode: 'splitdesk', manual: true });

  const W_SWIPE = 4.2;
  const S_SWIPE_L = 10.6;
  const S_SWIPE_M = 14.8;
  const S_OV = 17.5;
  const S_PICK = 19.65;
  const EXIT = 20.4;

  function envelope(t, t0, t1, f = 0.18) {
    if (t < t0 || t > t1) {
      return 0;
    }
    return Math.min(1, (t - t0) / f, (t1 - t) / f);
  }
  function hudAlpha(t, te) {
    const e = t - te;
    return e < 0 ? 0 : e < 0.14 ? e / 0.14 : e < 1.0 ? 1 : e < 1.35 ? 1 - (e - 1.0) / 0.35 : 0;
  }
  function setTrack(screen, p) {
    screen.track.pos = p;
    screen.track.target = Math.round(p);
  }
  function path(t, legs, start) {
    let p = start;
    for (const [t0, t1, a, b] of legs) {
      if (t >= t1) {
        p = b;
      } else if (t > t0) {
        const k = ease((t - t0) / (t1 - t0));
        p = { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k };
        break;
      } else {
        break;
      }
    }
    return p;
  }
  let pickPoint = null;
  function thumbPoint() {
    const thumb = rigSd.screens.L.ovs.querySelectorAll('.thumb')[2];
    if (!thumb) {
      return rigSd.point('L', 0.6, 0.12);
    }
    const scale = stage.getBoundingClientRect().width / 1920;
    const r = thumb.querySelector('.thumb-screen').getBoundingClientRect();
    const base = rigSd.root.getBoundingClientRect();
    return { x: (r.left + r.width * 0.55 - base.left) / scale, y: (r.top + r.height * 0.6 - base.top) / scale };
  }

  function render(t) {
    /* title */
    kinetic($('t1'), t, -0.9, 1.95, 0.08, 0.6);
    kinetic($('t2'), t, 0.35, 2.0, 0.08, 0.6);

    /* rigs enter, then the track pushes from Windows to SplitDesk */
    const enter = easeOutQuart((t - 2.1) / 0.95);
    const push = ease((t - 8.75) / 0.8);
    const exit = ease((t - EXIT) / 0.6);
    const track = $('track');
    const pushBlur = Math.sin(Math.PI * clamp((t - 8.75) / 0.8)) * 7;
    track.style.transform = `translate3d(${(-1920 * push).toFixed(1)}px, ${((1 - enter) * 240 + exit * 60).toFixed(1)}px, 0) scale(${(1 - exit * 0.04).toFixed(4)})`;
    track.style.opacity = (clamp((t - 2.1) / 0.5) * (1 - exit)).toFixed(3);
    track.style.filter = pushBlur > 0.3 ? `blur(${pushBlur.toFixed(2)}px)` : 'none';

    /* chips */
    const cw = fade($('chip-win'), t, 2.45, 8.7);
    $('chip-win').style.transform = `translate(-50%, ${cw.y}px)`;
    const cs = fade($('chip-sd'), t, 9.15, EXIT);
    $('chip-sd').style.transform = `translate(-50%, ${cs.y}px)`;

    /* headlines */
    kinetic($('h1'), t, 2.65, 5.0);
    kinetic($('h2'), t, 5.15, 8.6);
    kinetic($('s2'), t, 5.7, 8.6, 0.045);
    kinetic($('h3'), t, 9.4, 11.6);
    kinetic($('h4'), t, 11.75, 14.2);
    kinetic($('s4'), t, 12.25, 14.2, 0.045);
    kinetic($('h5'), t, 14.55, 16.9);
    kinetic($('h6'), t, 17.25, EXIT - 0.1);

    /* Windows: one shared desktop track */
    const w = settle(t - W_SWIPE);
    setTrack(rigWin.screens.L, w);
    rigWin.ov = 0;
    const wSwipe = envelope(t, W_SWIPE - 0.35, W_SWIPE + 0.4);
    rigWin.screens.L.setFingers(wSwipe, 0.66 - 0.32 * ease((t - (W_SWIPE - 0.35)) / 0.7), 0.5);
    rigWin.screens.M.setFingers(0, 0.5, 0.5);
    const wh = hudAlpha(t, W_SWIPE);
    rigWin.screens.L.setHud('Desktop 2', wh);
    rigWin.screens.M.setHud('Desktop 2', wh);
    rigWin.screens.M.setRing('#e5484d', 0.95 * envelope(t, W_SWIPE + 0.25, 8.7, 0.3));
    const wOff = { x: rigWin.root.offsetWidth * 1.02, y: rigWin.root.offsetHeight * 1.1 };
    const wOnL = rigWin.point('L', 0.62, 0.56);
    const wc = path(t, [[2.7, 3.5, wOff, wOnL]], wOff);
    rigWin.setCursor(wc.x, wc.y, clamp((t - 2.6) / 0.2) * (1 - clamp((t - 9.4) / 0.2)));

    /* SplitDesk: every display on its own */
    const ov = settle(t - S_OV, 10) - settle(t - S_PICK, 10);
    setTrack(rigSd.screens.L, settle(t - S_SWIPE_L) + settle(t - S_PICK));
    setTrack(rigSd.screens.M, settle(t - S_SWIPE_M));
    rigSd.ov = ov;
    const sL = envelope(t, S_SWIPE_L - 0.35, S_SWIPE_L + 0.4);
    const sM = envelope(t, S_SWIPE_M - 0.35, S_SWIPE_M + 0.4);
    const sU = envelope(t, S_OV - 0.4, S_OV + 0.3);
    rigSd.screens.L.setFingers(sL, 0.66 - 0.32 * ease((t - (S_SWIPE_L - 0.35)) / 0.7), 0.5);
    rigSd.screens.M.setFingers(Math.max(sM, sU),
      sU > 0 ? 0.5 : 0.68 - 0.32 * ease((t - (S_SWIPE_M - 0.35)) / 0.7),
      sU > 0 ? 0.75 - 0.37 * ease((t - (S_OV - 0.4)) / 0.7) : 0.5);
    rigSd.screens.L.setHud(t >= S_PICK ? 'Desktop 3' : 'Desktop 2', Math.max(hudAlpha(t, S_SWIPE_L), hudAlpha(t, S_PICK)));
    rigSd.screens.M.setHud('Desktop 2', hudAlpha(t, S_SWIPE_M));
    rigSd.screens.M.setRing('#12a150', 0.8 * envelope(t, S_SWIPE_L + 0.3, 14.2, 0.3));
    rigWin.renderAll();
    rigSd.renderAll();
    if (t >= 18.4 && t < 18.6 + 0.05 || (!pickPoint && t >= 18.4)) {
      pickPoint = thumbPoint();
    }
    if (t < 18.4) {
      pickPoint = null;
    }
    const sOnL = rigSd.point('L', 0.62, 0.56);
    const sOnM = rigSd.point('M', 0.62, 0.5);
    const sLow = rigSd.point('M', 0.5, 0.78);
    const target = pickPoint || sLow;
    const sc = path(t, [[13.5, 14.2, sOnL, sOnM], [16.4, 17.0, sOnM, sLow], [18.6, 19.4, sLow, target]], sOnL);
    const press = envelope(t, S_PICK - 0.15, S_PICK + 0.12, 0.07);
    rigSd.setCursor(sc.x, sc.y, clamp((t - 8.9) / 0.2) * (1 - exit), press);
    rigSd.renderAll();

    /* end card */
    const logoP = clamp((t - 20.85) / 0.7);
    const spring = logoP <= 0 ? 0 : 1 - Math.exp(-6 * logoP) * Math.cos(9 * logoP);
    const logo = $('e-logo');
    logo.style.opacity = clamp((t - 20.85) / 0.2).toFixed(3);
    logo.style.transform = `scale(${(0.4 + 0.6 * spring).toFixed(4)})`;
    kinetic($('e-name'), t, 21.05, null, 0.06, 0.65);
    kinetic($('e-tag'), t, 21.35, null, 0.04, 0.6);
    const u = fade($('e-url'), t, 21.75, null, 0.45, 30);
    $('e-url').style.transform = `translateY(${u.y}px)`;
    const m = fade($('e-meta'), t, 22.0, null, 0.45, 20);
    $('e-meta').style.transform = `translateY(${m.y}px)`;
  }

  function syncCssAnimations(t) {
    document.getAnimations().forEach(a => {
      a.pause();
      a.currentTime = t * 1000;
    });
  }

  function fit() {
    const s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    stage.style.transform = `scale(${s})`;
  }

  window.__seek = t => new Promise(resolve => {
    render(t);
    syncCssAnimations(t);
    requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)));
  });
  window.__duration = DURATION;

  if (capture) {
    rigWin.measure();
    rigSd.measure();
    render(0);
    document.fonts.ready.then(() => {
      window.__ready = true;
    });
  } else {
    fit();
    window.addEventListener('resize', fit);
    const fixed = params.get('t');
    if (fixed !== null) {
      render(parseFloat(fixed));
    } else {
      let start = null;
      const loop = now => {
        if (start === null) {
          start = now;
        }
        render(((now - start) / 1000) % DURATION);
        requestAnimationFrame(loop);
      };
      requestAnimationFrame(loop);
    }
  }
})();
