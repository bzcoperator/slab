(function () {
'use strict';
const $ = (q, el) => (el || document).querySelector(q);
const all = (q, el) => [...(el || document).querySelectorAll(q)];
const body = document.body, now = () => Date.now(), HOUR = 3600e3;
const PAGE = JSON.parse(body.dataset.page), T = PAGE.text;   // address, settings and texts from Home Assistant
const REMEMBER = 6 * HOUR;                       // how long a half-cooked recipe keeps its place
const IDLE = {cooking: Math.max(4, PAGE.idle) * HOUR, other: PAGE.idle * HOUR};   // untouched for this long: hand the screen back to the clock
const icon = d => '<svg viewBox="0 0 24 24"><path d="' + d + '"/></svg>';
const CROSS = icon('M6 6l12 12M18 6L6 18'), BIN = icon('M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13'),
  STAR = icon('M12 3l2.7 5.8 6.3.8-4.6 4.3 1.2 6.2L12 17l-5.6 3.1 1.2-6.2L3 9.6l6.3-.8z');
const store = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
const stored = k => { try { return JSON.parse(localStorage.getItem(k)); } catch (e) {} };

let R;                                           // the recipe on screen
let timers = (stored('recipe-timers') || []).filter(t => t.end > now() - HOUR);   // shared by all recipes
let touched = now(), nextAt = 0, editing = false, sound, receiver;
const has = c => body.classList.contains(c), set = (c, v) => body.classList.toggle(c, v);
const cooking = () => !has('home') && !R.ready && R.cur < R.n;
const mine = t => t.rid === R.id && t.n === R.n;

function save() {
  store('recipe:' + R.id, {at: now(), n: R.n, on: !R.ready, since: R.since, cur: R.cur, scale: R.scale,
    done: R.ings.map(l => l.classList.contains('done'))});
  store('recipe-timers', timers);
}
// The saved place of a recipe that was started but not finished
function place(id) {
  const p = stored('recipe:' + id);
  return p && now() - p.at < REMEMBER && (p.on || p.cur > 0) && p.cur < p.n ? p : null;
}

/* ---- amounts ---- */
const GLYPHS = [[0, ''], [1 / 8, '⅛'], [1 / 4, '¼'], [1 / 3, '⅓'], [3 / 8, '⅜'], [1 / 2, '½'], [5 / 8, '⅝'], [2 / 3, '⅔'], [3 / 4, '¾'], [7 / 8, '⅞']];
function amount(v, metric) {
  if (metric) return '' + (v >= 10 ? Math.round(v) : Math.round(v * 100) / 100);
  const whole = Math.floor(v + .02), g = GLYPHS.find(g => Math.abs(v - whole - g[0]) < .02 && (whole || g[0]));
  return g ? (whole || '') + g[1] : '' + Math.round(v * 100) / 100;
}
function setScale(x) {
  R.scale = x;
  set('scaled', x !== 1);
  all('.scale button').forEach(b => b.classList.toggle('on', +b.dataset.x === x));
  all('.q').forEach(q => {
    q.first = q.first || q.textContent;
    q.textContent = x === 1 ? q.first : q.dataset.v.split('-').map(v => amount(v * x, q.dataset.m)).join('-');
  });
  all('.badge').forEach(b => { b.textContent = x === 1 ? '' : (x === .5 ? '½' : x) + '×'; });
  fit();
  save();
}

/* ---- moving through the recipe ---- */
// Largest text that still shows the whole step
function fit() {
  const l = R.steps[R.cur];
  if (!l || !l.clientHeight) return;
  for (let f = 54; f >= 24; f -= 2) {
    l.style.setProperty('--fs', f + 'px');
    if (l.scrollHeight <= l.clientHeight + 1) break;
  }
}
// The largest rows that fit the screen, and a fade when there is more below
function pack() {
  const list = $('#gather'), box = $('#pick'), fade = () => box.classList.toggle('more', box.scrollHeight - box.clientHeight - box.scrollTop > 20);
  for (const size of ['big', '', 'tight']) {
    list.className = size;
    if (box.scrollHeight <= box.clientHeight) break;
  }
  box.onscroll = fade;
  fade();
}
function go(k) {
  k = Math.max(0, Math.min(R.n, k));
  if (k !== R.cur) R.since = now();
  R.cur = k;
  show();
  save();
}
function setReady(v) { R.ready = v; R.since = now(); set('shut', true); show(); save(); }
function enter(k) { set('home', false); R.cur = k; R.ready ? setReady(false) : (R.since = now(), go(k)); }
function restart() { R.ings.forEach((l, i) => check(i, false)); R.cur = 0; set('home', false); setReady(true); }
function show() {
  const {n, cur, ready, steps} = R, over = cur === n;
  set('ready', ready);
  set('over', !ready && over);
  steps.forEach((l, i) => l.classList.toggle('on', i === cur));
  $('#end').classList.toggle('on', over);
  R.list.forEach((l, i) => { l.classList.toggle('on', i === cur); l.classList.toggle('done', i < cur); });
  const use = over ? [] : steps[cur].dataset.use.split(',');
  R.ings.forEach((l, i) => l.classList.toggle('on', use.includes('' + i)));
  const first = $('#ing .on');
  if (first && !has('shut')) first.scrollIntoView({block: 'nearest'});
  all('#rail .gauge i').forEach((b, i, a) => { const k = Math.floor(i * n / a.length); b.className = k < cur ? 'f' : k === cur ? 'c' : ''; });
  $('#pos').textContent = Math.min(cur + 1, n) + '/' + n;
  $('#label').textContent = ready ? T.start : over ? T.all_recipes : cur === n - 1 ? T.finish : T.next_step;
  $('#peek').style.visibility = cur < n - 1 ? '' : 'hidden';
  $('#peek span').textContent = cur < n - 1 ? $('p', steps[cur + 1]).textContent : '';
  if (ready) pack(); else fit();
  tick();
}
function check(i, v) {
  R.ings[i].classList.toggle('done', v);
  $('#gather [data-i="' + i + '"]').classList.toggle('done', v);
}
// First tap asks, a second within 3 seconds does it
function confirmTap(b, word, act) {
  let wait, before;
  const calm = () => { clearTimeout(wait); wait = 0; b.classList.remove('ask'); b.innerHTML = before; };
  b.onclick = e => {
    e.stopPropagation();
    if (wait) { calm(); return act(); }
    before = b.innerHTML;
    b.classList.add('ask');
    b.textContent = word;
    wait = setTimeout(calm, 3000);
  };
}

/* ---- times ---- */
const two = x => (x < 10 ? '0' : '') + x;
const clock = at => { const d = new Date(at); return two(d.getHours()) + ':' + two(d.getMinutes()); };
function countdown(s) {
  const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return (h ? h + ':' + two(m) : m) + ':' + two(s % 60);
}
// When the meal should be ready: the recipe's total time, shared over the steps by their own times.
// It follows the cook: finish a step early or late and the estimate moves.
function readyAt(k) {
  const total = R.total[k] * 1000, sum = l => l.reduce((a, b) => a + b, 0);
  if (R.ready) return now() + total;
  const own = R.steps.map(l => sum(all('.t', l).map(b => 1000 * b.dataset[k ? 'h' : 's']))), timed = sum(own);
  const share = own.map(x => timed > total ? x * total / timed : x + (total - timed) / R.n);
  const end = Math.max(R.since + share[R.cur], now()) + sum(share.slice(R.cur + 1));
  return Math.max(end, ...timers.filter(mine).map(t => t.end));
}
function eta() {
  if (R.total.length < 2 || R.cur === R.n) return '';
  const at = [0, 1].map(k => Math.round(readyAt(k) / 3e5) * 3e5), today = new Date().toDateString();
  const day = at.map(a => new Date(a)).map(d => d.toDateString() === today ? '' : d.toLocaleDateString(PAGE.lang, {weekday: 'short'}) + ' ');
  return T.ready + ' ~' + day[0] + clock(at[0]) + (at[0] === at[1] ? '' : '-' + (day[1] === day[0] ? '' : day[1]) + clock(at[1]));
}

/* ---- timers ---- */
// Two soft mallet notes, a fifth apart
function chime(ctx, at, level) {
  [[587.33, 0], [880, .22]].forEach(([pitch, wait]) =>
    [[1, 1, 1.5], [2, .18, .7], [4, .1, .22]].forEach(([times, part, fade]) => {
      const o = ctx.createOscillator(), g = ctx.createGain(), t = at + wait;
      o.frequency.value = pitch * times;
      g.gain.setValueAtTime(.0001, t);
      g.gain.exponentialRampToValueAtTime(level * part, t + .012);
      g.gain.exponentialRampToValueAtTime(.0001, t + fade);
      o.connect(g);
      g.connect(ctx.destination);
      o.start(t);
      o.stop(t + fade + .05);
    }));
}
function wake() { try { sound = sound || new AudioContext(); sound.resume(); } catch (e) {} }
// Every 6 seconds while a timer is done, a little louder each time; a newly finished one starts over
const RING = 10 * 60e3;                          // nobody came: stop ringing, the timer stays on screen for an hour
let rings = 0, rungAt = 0, ended = 0;
function ring(count) {
  if (count > ended) rings = rungAt = 0;
  ended = count;
  if (!count || !PAGE.volume || now() - rungAt < 6000) return;
  rungAt = now();
  try { chime(sound, sound.currentTime + .02, PAGE.volume * Math.min(.45, .15 + .06 * rings++)); } catch (e) {}
}
function drawTimers() {
  const box = $('#timers');
  box.innerHTML = '';
  timers.sort((a, b) => a.end - b.end).forEach(t => {
    const d = document.createElement('div');
    d.className = 'pill';
    d.innerHTML = '<div><small class=cut></small><b></b></div><button class=add>+1</button><button class=x>' + CROSS + '</button>';
    $('small', d).textContent = t.rid === R.id ? T.step + ' ' + (t.step + 1) : t.title;
    // The first tap shows the controls, the second goes to the step
    d.onclick = () => {
      if (d.classList.contains('big')) return !t.rid ? d.classList.remove('big') : t.rid === R.id ? enter(t.step) : openRecipe(t.rid, t.step);
      all('.pill').forEach(q => q.classList.remove('big'));
      d.classList.add('big');
      setTimeout(() => { if (!$('.ask', d)) d.classList.remove('big'); }, 8000);
    };
    $('.add', d).onclick = e => { e.stopPropagation(); t.end = Math.max(t.end, now()) + 60000; drawTimers(); save(); };
    const x = $('.x', d), stop = () => { timers = timers.filter(o => o !== t); drawTimers(); save(); };
    confirmTap(x, T.stop, stop);
    const ask = x.onclick;
    x.onclick = e => { if (t.end > now()) return ask(e); e.stopPropagation(); stop(); };
    box.appendChild(d);
  });
  tick();
}
function tick() {
  if (timers.some(t => t.end <= now() - HOUR)) {
    timers = timers.filter(t => t.end > now() - HOUR);
    save();
    return drawTimers();
  }
  const time = clock(now()), ready = eta(), pills = all('.pill'), running = {};
  const write = (el, text) => { if (el.textContent !== text) el.textContent = text; };
  all('.clock').forEach(c => write(c, time));
  all('.eta').forEach(c => write(c, ready));
  timers.forEach((t, i) => {
    const s = Math.max(0, Math.ceil((t.end - now()) / 1000)), text = s ? countdown(s) : T.time_up;
    if (mine(t)) running[t.key] = text;
    write($('b', pills[i]), text);
    pills[i].classList.toggle('end', !s);
  });
  all('.t').forEach((b, k) => { b.classList.toggle('run', k in running); write($('span', b), running[k] || b.dataset.l); });
  ring(timers.filter(t => t.end <= now() && t.end > now() - RING).length);
  if (receiver && !timers.length && now() - touched > IDLE[cooking() ? 'cooking' : 'other']) { save(); receiver.stop(); receiver = null; }
}

/* ---- all recipes ---- */
function tell(change) {
  return fetch(PAGE.base + '/recipes', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(change)})
    .then(a => { if (!a.ok) throw a.status; });
}
function day(at) {
  const d = new Date(at * 1000), ago = Math.ceil((new Date().setHours(0, 0, 0, 0) - d) / 864e5);
  return ago <= 0 ? T.today : ago === 1 ? T.yesterday : d.toLocaleDateString(PAGE.lang, {day: 'numeric', month: 'short'});
}
// The list lives inside a recipe page, so the cast session, sound and timers carry on
function home(fresh, message) {
  editing = false;
  quick(false);
  set('home', true);
  if (fresh !== undefined) $('#leave').classList.toggle('show', !fresh);
  $('#leave span').textContent = T.back_to + ' ' + document.title;
  tiles(message);
}
// The row of minutes for a timer without a recipe
function quick(open) { $('#quick').classList.toggle('show', open); $('#timer').classList.toggle('main', open); }
function leave() { set('home', false); R.cur === R.n ? restart() : show(); }
function tiles(message) {
  const box = $('#tiles'), say = text => { box.innerHTML = '<p></p>'; $('p', box).textContent = text; $('#edit').style.visibility = 'hidden'; };
  if (message) return say(message);
  $('#edit').textContent = editing ? T.done : T.edit;
  fetch(PAGE.base + '/recipes').then(a => a.json()).then(recipes => {
    if (!recipes.length) return say(T.none_yet);
    $('#edit').style.visibility = '';
    box.innerHTML = '';
    recipes.sort((a, b) => b.star - a.star || b.at - a.at).forEach(e => box.appendChild(tile(e)));
  }).catch(() => say(T.list_failed));
}
function tile(e) {
  const l = document.createElement('li'), p = place(e.id);
  l.innerHTML = '<button class=open><span class=cut2></span><small class=cut></small></button>';
  $('span', l).textContent = e.title;
  $('small', l).textContent = p ? (p.cur ? T.step + ' ' + (p.cur + 1) + '/' + p.n : T.started) : [day(e.at), e.time].filter(Boolean).join(' · ');
  l.classList.toggle('mid', !!p && !editing);
  if (!editing) {
    if (e.star) l.insertAdjacentHTML('beforeend', STAR);
    $('.open', l).onclick = () => e.id === R.id ? leave() : openRecipe(e.id);
    return l;
  }
  l.insertAdjacentHTML('beforeend', '<button class="tool star">' + STAR + '</button><button class="tool bin">' + BIN + '</button>');
  const star = $('.star', l), mark = v => { e.star = v; star.classList.toggle('yes', v); };
  mark(e.star);
  star.onclick = () => { mark(!e.star); tell({id: e.id, star: e.star}).catch(() => mark(!e.star)); };
  confirmTap($('.bin', l), T.sure, () => {
    l.style.opacity = .4;
    tell({id: e.id, remove: true}).then(() => {
      try { localStorage.removeItem('recipe:' + e.id); } catch (x) {}
      l.remove();
      if (!$('#tiles li')) tiles();
    }).catch(() => { l.style.opacity = ''; });
  });
  return l;
}

/* ---- opening pages ---- */
const HERE = location.origin + PAGE.base + '/';
const read = url => fetch(url).then(a => { if (!a.ok) throw a.status; return a.text(); }).then(t => new DOMParser().parseFromString(t, 'text/html'));
const leaveFor = url => { save(); location.href = url; };
// Swaps the recipe in place, which keeps the cast session and the sound alive
function swap(page, url, step) {
  if (JSON.parse(page.body.dataset.page).version !== PAGE.version) return leaveFor(url);   // updated since this page was opened
  save();
  ['#left', '#right'].forEach(q => $(q).replaceWith(document.importNode($(q, page), true)));
  document.title = page.title;
  set('home', false);
  start();
  if (step !== undefined) enter(step);
}
function openRecipe(id, step) {
  const url = HERE + 'page?recipe=' + encodeURIComponent(id);
  read(url).then(page => swap(page, url, step)).catch(() => { home(undefined, T.gone); });
}
// Someone shared something while this page is open. It opens at once, unless a step is on screen: then a bar offers it.
function shared(url) {
  if (!/^https?:/.test(url || '')) return;
  touched = now();
  if (!url.startsWith(HERE)) return cooking() ? offer(T.web_page + ' ' + new URL(url).host.replace(/^www\./, ''), () => leaveFor(url)) : leaveFor(url);
  if (url.endsWith('#home')) return has('home') || home(R.cur === R.n);
  read(url).then(page => {
    if (cooking() && $('#left', page).dataset.id !== R.id) offer(page.title, () => swap(page, url));
    else swap(page, url);
  }).catch(() => leaveFor(url));
}
function offer(text, open) {
  const bar = $('#news');
  $('b', bar).textContent = text;
  bar.classList.add('show');
  $('.main', bar).onclick = open;
  $('.no', bar).onclick = () => { bar.classList.remove('show'); fit(); };
  fit();
}

/* ---- wiring for the recipe in the page ---- */
function start() {
  const left = $('#left');
  R = {id: left.dataset.id, total: left.dataset.total.split(',').filter(Boolean).map(Number), steps: all('#steps>li'),
    list: all('#list li'), ings: all('#ing li'), cur: 0, ready: true, scale: 1, since: now()};
  R.n = R.steps.length;
  const p = stored('recipe:' + R.id);
  if (p && p.n === R.n && p.cur < p.n && now() - p.at < REMEMBER) {
    Object.assign(R, {cur: p.cur, since: p.since || R.since, scale: p.scale || 1, ready: !(p.on || p.cur > 0)});
    R.ings.forEach((l, i) => check(i, !!p.done[i]));
  }
  set('shut', true);
  all('#ing li,#gather [data-i]').forEach((l, i) => {
    const k = l.dataset.i ? +l.dataset.i : i;
    l.onclick = () => { check(k, !l.classList.contains('done')); save(); };
  });
  R.list.forEach((l, i) => { l.onclick = () => enter(i); });
  all('.scale button').forEach(b => { b.onclick = () => setScale(+b.dataset.x); });
  all('#tabs button').forEach((b, i) => {
    b.onclick = () => {
      all('#tabs button').forEach((o, k) => o.classList.toggle('on', k === i));
      all('.pane').forEach((o, k) => o.classList.toggle('hide', k !== i));
    };
  });
  all('.t').forEach((b, key) => {
    b.onclick = () => {
      if (timers.some(t => mine(t) && t.key === key)) return;
      timers.push({end: now() + b.dataset.s * 1000, rid: R.id, title: document.title, n: R.n, key: key, step: R.steps.indexOf(b.closest('li'))});
      drawTimers();
      save();
    };
  });
  const panel = open => () => { set('shut', !open); show(); };
  $('#rail').onclick = panel(true);
  $('#shut').onclick = panel(false);
  $('#back').onclick = () => R.cur === 0 ? setReady(true) : go(R.cur - 1);
  // A quick double tap counts once
  $('#next').onclick = () => {
    if (now() - nextAt < 350) return;
    nextAt = now();
    R.ready ? setReady(false) : R.cur === R.n ? home(true) : go(R.cur + 1);
  };
  $('#again').onclick = restart;
  confirmTap($('#reset'), T.again_sure, restart);
  $('#all').onclick = $('#more').onclick = () => home(false);
  $('#leave').onclick = leave;
  $('#edit').onclick = () => { editing = !editing; tiles(); };
  $('#timer').onclick = () => quick(!$('#quick').classList.contains('show'));
  all('#quick button').forEach(b => {
    b.onclick = () => {
      timers.push({end: now() + b.dataset.m * 60000, rid: '', title: b.dataset.m + ' min'});
      quick(false);
      drawTimers();
      save();
    };
  });
  drawTimers();
  setScale(R.scale);
  show();
}

/* ---- the Hub ---- */
// A Nest Hub closes a cast page after some minutes without media. Home Assistant Cast avoids that by
// running a cast receiver and reloading a hidden still image; this does the same. The version in the
// image address tells Home Assistant which build is on screen.
function stayOpen() {
  try {
    const f = cast.framework, c = f.CastReceiverContext.getInstance(), o = new f.CastReceiverOptions(), channel = 'urn:x-cast:com.madmod.dashcast';
    o.disableIdleTimeout = true;
    o.customNamespaces = {[channel]: 'JSON'};    // DashCast sends new pages here; undeclared, Home Assistant gets an error
    c.addCustomMessageListener(channel, e => {
      let d = e.data;
      try { if (typeof d === 'string') d = JSON.parse(d); } catch (x) {}
      shared(d && d.url);
    });
    const ping = () => {
      if (!receiver) return;
      const q = new f.messages.LoadRequestData(), m = new f.messages.MediaInformation();
      m.contentId = location.origin + '/static/icons/favicon-192x192.png?slab=' + PAGE.version;
      m.contentType = 'image/png';
      m.streamType = 'NONE';
      m.metadata = new f.messages.GenericMediaMetadata();
      m.metadata.title = document.title;
      Object.assign(q, {autoplay: true, requestId: 0, media: m});
      c.getPlayerManager().load(q);
    };
    c.addEventListener(f.system.EventType.READY, () => { receiver = c; ping(); setInterval(ping, 240000); });
    c.start(o);
  } catch (e) {}
}
if (/CrKey/.test(navigator.userAgent)) {
  body.appendChild(document.createElement('cast-media-player'));
  const sdk = document.createElement('script');
  sdk.src = 'https://www.gstatic.com/cast/sdk/libs/caf_receiver/v3/cast_receiver_framework.js';
  sdk.onload = stayOpen;
  document.head.appendChild(sdk);
  wake();
}
document.addEventListener('pointerdown', () => { touched = now(); wake(); });
start();
if (location.hash === '#home') home(true);
setInterval(tick, 500);
document.fonts.ready.then(show);
})();
