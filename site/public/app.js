// LedgerProof landing: scroll reveals + hero walkthrough (stageshow-style faux UI, vanilla JS).
(function () {
  'use strict';
  const doc = document.documentElement;
  doc.classList.add('js');
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- reveals ----
  const els = document.querySelectorAll('[data-reveal]');
  if (reduce || !('IntersectionObserver' in window)) {
    els.forEach((el) => el.classList.add('in'));
  } else {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    els.forEach((el) => io.observe(el));
  }

  // ---- stage: scale the fixed design to its box; compact design under 640px ----
  const stage = document.getElementById('stage');
  if (!stage) return;
  const inner = document.getElementById('stInner');
  const app = document.getElementById('app');
  const cursor = document.getElementById('cursor');
  const tabA = document.getElementById('tabA');
  const tabB = document.getElementById('tabB');
  const verdict = document.getElementById('verdict');
  const balance = stage.querySelector('[data-t="balance"]');
  const tryBtn = stage.querySelector('[data-t="try"]');
  let scale = 1;

  function fit() {
    const compact = stage.clientWidth < 640;
    stage.classList.toggle('compact', compact);
    const designW = compact ? 520 : 1040;
    scale = stage.clientWidth / designW;
    inner.style.transform = 'scale(' + scale + ')';
  }
  fit();
  window.addEventListener('resize', fit);

  // poster = the payoff: report open, trace tab, verdict ACCEPT
  function poster() {
    inner.classList.add('st-report', 'st-trace');
    tabA.classList.remove('on'); tabB.classList.add('on');
    verdict.classList.add('ok');
    app.style.transform = 'translateY(' + scrollFor() + 'px)';
  }
  function reset() {
    inner.classList.remove('st-report', 'st-trace');
    tabA.classList.add('on'); tabB.classList.remove('on');
    verdict.classList.remove('ok');
    balance.classList.remove('focus');
    tryBtn.classList.remove('busy', 'press');
    app.style.transform = '';
  }
  function scrollFor() { return stage.classList.contains('compact') ? -150 : -70; }

  if (reduce) { poster(); cursor.style.display = 'none'; return; }

  // cursor targets are measured, never hard-coded
  function pointOf(el, fx, fy) {
    const s = inner.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    return [((r.left - s.left) + r.width * (fx == null ? 0.5 : fx)) / scale, ((r.top - s.top) + r.height * (fy == null ? 0.55 : fy)) / scale];
  }
  function move(xy, ms) {
    cursor.style.transitionDuration = (ms || 1000) + 'ms, 120ms';
    cursor.style.transform = 'translate(' + xy[0] + 'px,' + xy[1] + 'px)';
    return wait(ms || 1000);
  }
  async function click() { cursor.classList.add('down'); await wait(140); cursor.classList.remove('down'); await wait(80); }

  let token = 0;
  let visible = false;
  const wait = (ms) => new Promise((res) => setTimeout(res, ms));

  async function run(my) {
    const alive = () => my === token && visible;
    const restW = stage.classList.contains('compact') ? 470 : 960;
    reset();
    cursor.style.transitionDuration = '0ms';
    cursor.style.transform = 'translate(' + restW + 'px, 530px)';
    await wait(900); if (!alive()) return;
    // 1. Try the November sample
    await move(pointOf(tryBtn), 1100); if (!alive()) return;
    tryBtn.classList.add('press'); await click(); tryBtn.classList.remove('press');
    tryBtn.classList.add('busy');
    await wait(900); if (!alive()) return;
    inner.classList.add('st-report');
    await move([restW - 120, 300], 900); if (!alive()) return;
    await wait(700); if (!alive()) return;
    // 2. inspect the balance card
    await move(pointOf(balance, 0.4, 0.5), 1000); if (!alive()) return;
    balance.classList.add('focus');
    await wait(2000); if (!alive()) return;
    balance.classList.remove('focus');
    // 3. Verification trace tab
    await move(pointOf(tabB), 1000); if (!alive()) return;
    await click();
    tabA.classList.remove('on'); tabB.classList.add('on');
    inner.classList.add('st-trace');
    app.style.transform = 'translateY(' + scrollFor() + 'px)';
    await move([restW - 60, 520], 1100); if (!alive()) return;
    await wait(700); if (!alive()) return;
    // 4. ACCEPT, the payoff holds
    verdict.classList.add('ok');
    await wait(3400); if (!alive()) return;
    // reset with a cause: the cursor clicks the logo (home)
    await move(pointOf(stage.querySelector('.app-brand'), 0.3, 0.5), 1100); if (!alive()) return;
    await click();
    reset();
    await wait(600);
    if (alive()) run(my);
  }

  poster(); // shown until the stage is on screen
  new IntersectionObserver((entries) => {
    const v = entries[0].isIntersecting;
    if (v && !visible) { visible = true; token++; run(token); }
    else if (!v && visible) { visible = false; token++; poster(); }
  }, { threshold: 0.35 }).observe(stage);
})();
