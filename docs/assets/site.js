(function () {
  'use strict';
  const { Rig, settle, ease, clamp } = window.SplitDeskDemo;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const NAMES = { L: 'laptop', M: 'monitor' };

  /* ---------- scroll reveal ---------- */
  const revealer = new IntersectionObserver(entries => {
    entries.forEach(en => {
      if (en.isIntersecting) {
        en.target.classList.add('in');
        revealer.unobserve(en.target);
      }
    });
  }, { threshold: 0.12 });
  document.querySelectorAll('.reveal').forEach((el, i) => {
    el.style.transitionDelay = `${(i % 6) * 60}ms`;
    revealer.observe(el);
  });

  /* ---------- interactive demo ---------- */
  const stage = document.querySelector('.stage');
  const seg = document.querySelector('.seg');
  const pill = seg.querySelector('.seg-pill');
  const verdict = document.getElementById('verdict');
  const msg = verdict.querySelector('.msg');
  const nudge = document.querySelector('.nudge');
  let windowsSwitches = 0;

  function say(text, tone) {
    verdict.classList.remove('bad', 'good');
    if (tone) {
      verdict.classList.add(tone);
    }
    msg.classList.add('swap');
    clearTimeout(say.timer);
    say.timer = setTimeout(() => {
      msg.textContent = text;
      msg.classList.remove('swap');
    }, 160);
  }

  const demo = new Rig(document.getElementById('demo-rig'), {
    mode: 'windows',
    onSwitch(id, from, to, mode) {
      const other = id === 'L' ? 'M' : 'L';
      if (mode === 'windows') {
        windowsSwitches += 1;
        say(`You swiped the ${NAMES[id]}, but both screens switched.`, 'bad');
        if (windowsSwitches >= 1) {
          seg.classList.add('pulse');
        }
      } else {
        say(`Only the ${NAMES[id]} switched. The ${NAMES[other]} stayed put.`, 'good');
      }
    },
    onOverview(open, mode) {
      if (!open) {
        return;
      }
      if (mode === 'windows') {
        say('Windows has one set of desktops, shared by both screens.', 'bad');
      } else {
        say('Each screen has its own desktops. Drag them to rearrange.', 'good');
      }
    },
    onReorder(id, mode) {
      if (mode === 'windows') {
        say('Rearranged, on both screens at once.', 'bad');
      } else {
        say(`Rearranged the ${NAMES[id]}'s desktops only.`, 'good');
      }
    },
    onFirstTouch() {
      nudge.classList.add('gone');
    },
  });

  function placePill() {
    const on = seg.querySelector('[aria-selected="true"]');
    pill.style.width = `${on.offsetWidth}px`;
    pill.style.transform = `translateX(${on.offsetLeft - 5}px)`;
  }
  function setMode(mode) {
    seg.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.mode === mode)));
    stage.classList.toggle('is-splitdesk', mode === 'splitdesk');
    placePill();
    demo.setMode(mode);
    if (mode === 'splitdesk') {
      seg.classList.remove('pulse');
      say('SplitDesk is on. Now drag either screen.', null);
    } else {
      say('This is Windows as it works today. Drag either screen.', null);
    }
  }
  seg.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (b) {
      setMode(b.dataset.mode);
    }
  });
  window.addEventListener('resize', placePill);
  document.fonts && document.fonts.ready.then(placePill);
  placePill();
  if (new URLSearchParams(location.search).get('mode') === 'splitdesk') {
    setMode('splitdesk');
  }

  document.querySelector('.controls').addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) {
      return;
    }
    demo.touched();
    if (b.dataset.act === 'ov') {
      demo.setOverview(demo.ovTarget !== 1);
      return;
    }
    const [id, delta] = b.dataset.act.split(',');
    if (demo.ovTarget === 1) {
      demo.setOverview(false);
    }
    demo.switchBy(id, +delta);
  });

  let demoVisible = false;
  new IntersectionObserver(([en]) => {
    demoVisible = en.intersectionRatio > 0.45;
  }, { threshold: [0, 0.45, 1] }).observe(stage);
  window.addEventListener('keydown', e => {
    if (!demoVisible || e.altKey || e.ctrlKey || e.metaKey || /input|textarea|select/i.test(document.activeElement.tagName)) {
      return;
    }
    const target = (demo.hover || demo.screens.L).id;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      demo.touched();
      demo.switchBy(target, e.key === 'ArrowRight' ? 1 : -1);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      demo.touched();
      demo.setOverview(true);
    } else if (e.key === 'ArrowDown' || e.key === 'Escape') {
      if (demo.ovTarget === 1) {
        e.preventDefault();
        demo.setOverview(false);
      }
    }
  });

  /* ---------- scripted side-by-side comparison ---------- */
  const PERIOD = 15;
  const SWIPE_L = 2.2;
  const SWIPE_M = 6.2;
  const OV_OPEN = 9.6;
  const OV_CLOSE = 12.35;
  const rigWin = new Rig(document.getElementById('cmp-win'), { mode: 'windows', manual: true });
  const rigSd = new Rig(document.getElementById('cmp-sd'), { mode: 'splitdesk', manual: true });
  const capWin = document.getElementById('cap-win');
  const capSd = document.getElementById('cap-sd');
  const bar = document.getElementById('cmp-bar');

  const CAPTIONS = [
    [0, ['neutral', 'Laptop: notes · Monitor: a video call'], ['neutral', 'Laptop: notes · Monitor: a video call']],
    [2.15, ['bad', 'Both screens switched. Your call is gone.'], ['good', 'Only the laptop switched. Your call stays.']],
    [6.1, ['bad', 'Swipe the monitor and the laptop moves too.'], ['good', 'Swipe the monitor and only the monitor moves.']],
    [9.45, ['bad', 'One set of desktops shared by every screen.'], ['good', 'Every screen has its own desktops.']],
    [12.7, ['neutral', 'Windows 11, out of the box.'], ['good', 'SplitDesk. Free and open source.']],
  ];
  const MARK = { bad: '✕', good: '✓', neutral: '•' };
  function caption(el, [tone, text]) {
    const html = `<span class="mk">${MARK[tone]}</span><span>${text}</span>`;
    if (el.dataset.text !== text) {
      el.dataset.text = text;
      el.className = `cmp-cap ${tone}`;
      el.innerHTML = html;
    }
  }
  function envelope(t, t0, t1, fade = 0.18) {
    if (t < t0 || t > t1) {
      return 0;
    }
    return Math.min(1, (t - t0) / fade, (t1 - t) / fade);
  }
  function lerpPoint(a, b, u) {
    const k = ease(u);
    return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k };
  }
  function cursorAt(rig, t) {
    const off = { x: rig.root.offsetWidth * 0.98, y: rig.root.offsetHeight * 1.05 };
    const onL = rig.point('L', 0.6, 0.56);
    const onM = rig.point('M', 0.62, 0.5);
    const onM2 = rig.point('M', 0.5, 0.72);
    const onClose = rig.point('M', 0.52, 0.62);
    const legs = [
      [0.8, 1.6, off, onL], [4.6, 5.5, onL, onM], [8.3, 9.0, onM, onM2], [11.4, 12.1, onM2, onClose],
    ];
    let p = off;
    for (const [t0, t1, a, b] of legs) {
      if (t >= t1) {
        p = b;
      } else if (t > t0) {
        p = lerpPoint(a, b, (t - t0) / (t1 - t0));
        break;
      } else {
        break;
      }
    }
    const alpha = clamp((t - 0.6) / 0.3) * (1 - clamp((t - 13.4) / 0.4));
    const press = envelope(t, 12.2, 12.5, 0.08);
    return { p, alpha, press };
  }
  function hudAlpha(t, te) {
    const e = t - te;
    return e < 0 ? 0 : e < 0.14 ? e / 0.14 : e < 1.0 ? 1 : e < 1.35 ? 1 - (e - 1.0) / 0.35 : 0;
  }
  function setTrack(screen, p) {
    screen.track.pos = p;
    screen.track.target = Math.round(p);
  }
  function renderCompare(t) {
    const sL = settle(t - SWIPE_L);
    const sM = settle(t - SWIPE_M);
    const ov = settle(t - OV_OPEN, 10) - settle(t - OV_CLOSE, 10);
    const fadeOut = clamp((t - 13.9) / 0.5);
    const fadeIn = clamp(t / 0.35);
    const vis = (1 - fadeOut) * fadeIn;
    const swL = envelope(t, SWIPE_L - 0.35, SWIPE_L + 0.4);
    const swM = envelope(t, SWIPE_M - 0.35, SWIPE_M + 0.4);
    const swU = envelope(t, OV_OPEN - 0.4, OV_OPEN + 0.3);
    const fxL = 0.66 - 0.32 * ease((t - (SWIPE_L - 0.35)) / 0.7);
    const fxM = 0.68 - 0.32 * ease((t - (SWIPE_M - 0.35)) / 0.7);
    const fyU = 0.72 - 0.34 * ease((t - (OV_OPEN - 0.4)) / 0.7);

    // Windows: one shared track, both screens move on every swipe.
    setTrack(rigWin.screens.L, sL + sM);
    rigWin.ov = ov;
    // SplitDesk: each screen only moves when it is swiped.
    setTrack(rigSd.screens.L, sL);
    setTrack(rigSd.screens.M, sM);
    rigSd.ov = ov;

    [rigWin, rigSd].forEach(rig => {
      rig.root.style.opacity = vis.toFixed(3);
      rig.screens.L.setFingers(swL, fxL, 0.5);
      rig.screens.M.setFingers(Math.max(swM, swU), swU > 0 ? 0.5 : fxM, swU > 0 ? fyU : 0.5);
      const c = cursorAt(rig, t);
      rig.setCursor(c.p.x, c.p.y, c.alpha * vis, c.press);
    });
    const hL = hudAlpha(t, SWIPE_L);
    const hM = hudAlpha(t, SWIPE_M);
    rigWin.screens.L.setHud(hM > 0 ? 'Desktop 3' : 'Desktop 2', Math.max(hL, hM));
    rigWin.screens.M.setHud(hM > 0 ? 'Desktop 3' : 'Desktop 2', Math.max(hL, hM));
    rigSd.screens.L.setHud('Desktop 2', hL);
    rigSd.screens.M.setHud('Desktop 2', hM);
    rigWin.screens.M.setRing('#e5484d', 0.85 * envelope(t, SWIPE_L + 0.15, SWIPE_M - 0.3, 0.3));
    rigSd.screens.M.setRing('#12a150', 0.7 * envelope(t, SWIPE_L + 0.15, SWIPE_M - 0.3, 0.3));
    rigWin.renderAll();
    rigSd.renderAll();

    let row = CAPTIONS[0];
    for (const r of CAPTIONS) {
      if (t >= r[0]) {
        row = r;
      }
    }
    caption(capWin, row[1]);
    caption(capSd, row[2]);
    bar.style.width = `${(t / PERIOD) * 100}%`;
  }

  let cmpVisible = false;
  let cmpHeld = false;
  let cmpStart = null;
  let cmpPausedAt = 0;
  function cmpFrame(now) {
    if (!cmpVisible) {
      return;
    }
    if (cmpStart === null) {
      cmpStart = now - cmpPausedAt * 1000;
    }
    const t = ((now - cmpStart) / 1000) % PERIOD;
    cmpPausedAt = t;
    renderCompare(t);
    requestAnimationFrame(cmpFrame);
  }
  new IntersectionObserver(([en]) => {
    const was = cmpVisible;
    cmpVisible = en.isIntersecting && !cmpHeld;
    if (cmpVisible && !was) {
      cmpStart = null;
      requestAnimationFrame(cmpFrame);
    }
  }, { threshold: 0.15 }).observe(document.querySelector('.cmp-grid'));
  renderCompare(reduceMotion ? 3.5 : 0);
  if (reduceMotion) {
    cmpVisible = false;
  }

  window.__compareSeek = t => {
    cmpHeld = true;
    cmpVisible = false;
    renderCompare(t);
  };
})();
