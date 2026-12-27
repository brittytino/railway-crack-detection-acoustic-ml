// The hero: one number over a full-bleed scene. Two real stretches of track
// swap the number, the details and the light. Data: web/tools/build_signal.py.
import { $, $$, calm, clamp, fitCanvas, onScreen } from './util.js';
import { playClip, stop } from './sound.js';

export function initHero(rides) {
  const hero = $('.hero'), number = $('#hero-number'), bar = $('.hero .score-bar'), play = $('#ride-play');
  const shown = { v: 0 };
  let ride = 'rippled', heard = null;
  let view = null;
  view = fitCanvas($('#ride-wave'), () => draw());

  function draw() {
    if (!view?.w) return;
    const { ctx: c, w, h } = view, bars = rides[ride].wave, slot = w / bars.length, at = heard ? heard() : -1;
    c.clearRect(0, 0, w, h);
    bars.forEach((v, i) => {
      const s = Math.max(2, v * h);
      c.fillStyle = i / bars.length <= at ? '#FFC52E' : 'rgba(255,255,255,.64)';
      c.beginPath(); c.roundRect(i * slot, (h - s) / 2, Math.max(2, slot - 3), s, 2); c.fill();
    });
  }
  function count() {
    number.textContent = Math.round(shown.v * 100);
    bar.style.setProperty('--v', `${shown.v * 100}%`);
  }
  function show(name) {
    ride = name;
    const r = rides[name];
    $$('[data-ride]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.ride === name));
    $('#ride-km').textContent = `km ${r.km.toFixed(1)}`;
    $('#ride-speed').textContent = `${r.speed} km/h`;
    $('#ride-axle').textContent = `${Math.round(r.axle_db)} dB`;
    draw();
    if (calm) { shown.v = r.score; return count(); }
    gsap.to(shown, { v: r.score, duration: 1.1, ease: 'power3.out', overwrite: true, onUpdate: count });
  }
  $$('[data-ride]').forEach((b) => b.addEventListener('click', () => {
    const playing = !!heard;
    if (playing) stop();
    show(b.dataset.ride);
    if (playing) start();
  }));

  // While a stretch plays, the headlights follow its loudness.
  function follow() {
    if (!heard) return;
    const bars = rides[ride].wave;
    hero.style.setProperty('--level', calm ? 0 : clamp(bars[Math.floor(heard() * bars.length)] || 0).toFixed(2));
    draw();
    requestAnimationFrame(follow);
  }
  function start() {
    heard = playClip(`/samples/track_${ride}.ogg`, () => { heard = null; play.textContent = 'Hear this stretch'; hero.style.setProperty('--level', 0); draw(); });
    play.textContent = 'Stop';
    follow();
  }
  play.addEventListener('click', () => (heard ? stop() : start()));
  onScreen(hero, (v) => { if (!v && heard) stop(); });

  // The glow sits on the headlights wherever the picture is cropped.
  const picture = $('#scene-back');
  function place() {
    const tall = picture.currentSrc.includes('tall');
    const [w, h, x, y, ax] = tall ? TALL : WIDE, box = picture.getBoundingClientRect(), base = hero.getBoundingClientRect();
    const k = Math.max(picture.offsetWidth / w, picture.offsetHeight / h);
    hero.style.setProperty('--lamp-x', `${picture.offsetWidth * ax - w * k * ax + x * w * k - 24}px`);
    hero.style.setProperty('--lamp-y', `${picture.offsetHeight - h * k + y * h * k - 24}px`);
  }
  new ResizeObserver(place).observe(hero);
  picture.addEventListener('load', place);

  if (!calm) {
    // Near things move more than far ones, with the pointer and with scroll.
    const layers = [['#scene-back', 6, 8], ['#scene-front', 16, 20]];
    const movers = layers.map(([el, by]) => [gsap.quickTo(el, 'x', { duration: .9, ease: 'power3.out' }), by]);
    if (matchMedia('(hover:hover)').matches) hero.addEventListener('pointermove', (e) => movers.forEach(([to, by]) => to((.5 - e.clientX / innerWidth) * by)), { passive: true });
    gsap.from('#scene-front', { opacity: 0, y: 24, duration: 1, ease: 'power3.out', clearProps: 'opacity' });
    gsap.from('#scene-back', { scale: 1.05, duration: 2.4, ease: 'power2.out' });
    gsap.from('.hero h1, .lede, .actions, .ride', { opacity: 0, y: 24, duration: .8, stagger: .08, delay: .25, ease: 'power3.out', clearProps: 'transform,opacity' });
    layers.forEach(([el, , by]) => gsap.to(el, { yPercent: by / 4, ease: 'none', scrollTrigger: { trigger: hero, start: 'top top', end: 'bottom top', scrub: true } }));
  }
  show('rippled');
}
// Picture size, headlight position as shares of it, and the crop's horizontal anchor.
const WIDE = [2304, 1296, .475, .56, .62], TALL = [1080, 2000, .44, .56, .5];
