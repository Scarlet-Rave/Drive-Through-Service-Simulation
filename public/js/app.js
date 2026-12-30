import { ask, replaced } from './api.js';
import { read } from './service.js';
import { Player } from './player.js';
import { Map2D } from './map.js';
import { Street } from './street.js';

const $ = s => document.querySelector(s), main = $('#main'), KEY = 'drive-through-v1', MOST = 6, BASE = { quiet_cars: 18, lunch_cars: 34, order: .9, payment: .6, cooking: 4, handover: .4 };
const FIELDS = { quiet_cars: ['Before and after lunch', 2, 60], lunch_cars: ['From 12:00 to 1:00 pm', 2, 60], order: ['Ordering', .2, 5], payment: ['Paying', .2, 5], cooking: ['Cooking one order', .5, 15], handover: ['Handing over', .2, 5] };
const start = () => ({ base: { ...BASE }, watch: [1, 1], a: [1, 1], b: [3, 3], target: 10, seed: 117 });

/* ---- what the visitor chose, kept in the browser ---- */
const inside = (v, [, low, high]) => typeof v === 'number' && v >= low && v <= high, plan = p => Array.isArray(p) && p.length === 2 && p.every(n => Number.isInteger(n) && n >= 1 && n <= MOST) && p[0] <= p[1];
function load() { const s = start(); try { const o = JSON.parse(localStorage.getItem(KEY)) || {}; for (const k in FIELDS) if (inside(o.base?.[k], FIELDS[k])) s.base[k] = o.base[k]; for (const k of ['watch', 'a', 'b']) if (plan(o[k])) s[k] = o[k]; if (Number.isInteger(o.target) && o.target >= 5 && o.target <= 30) s.target = o.target; } catch { /* the starting values are used */ } return s; }
const S = load(), save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch { /* kept until the page closes */ } }, setup = ([staff, lunch_staff]) => ({ ...S.base, staff, lunch_staff });
let leave = () => {}, time = 60;

/* ---- shared pieces ---- */
const people = ([q, l]) => q === l ? `${q} kitchen staff` : `${q} kitchen staff and ${l} at lunch`, one = v => v.toFixed(1), min = v => `${Math.round(v)} min`;
const problem = (el, again) => { el.innerHTML = '<div class="notice" role="alert"><p>The simulation could not be reached. Please check your connection.</p><button class="main">Try again</button></div>'; el.querySelector('button').onclick = again; };
function steppers(el, key, changed) {
  const draw = focus => { const [q, l] = S[key]; el.innerHTML = [['Kitchen staff', q, q > 1, q < MOST], ['At lunch', l, l > q, l < MOST]].map(([t, n, less, more], i) => `<div class="step" role="group" aria-label="${t}"><span>${t}</span><div><button data-i="${i}" data-d="-1" aria-label="${t}: One less" ${less ? '' : 'disabled'}>−</button><b aria-live="polite">${n}</b><button data-i="${i}" data-d="1" aria-label="${t}: One more" ${more ? '' : 'disabled'}>+</button></div></div>`).join(''); if (focus) { const b = el.querySelector(focus); (b.disabled ? b.parentNode.querySelector('button:enabled') : b)?.focus(); } };
  // "At lunch" follows the kitchen staff as long as both are the same.
  el.onclick = e => { const b = e.target.closest('button'); if (!b) return; const d = +b.dataset.d; let [q, l] = S[key]; if (b.dataset.i === '0') { l = l === q ? l + d : Math.max(l, q + d); q += d; } else l += d; S[key] = [q, l]; save(); draw(`[data-i="${b.dataset.i}"][data-d="${d}"]`); changed(); }; draw();
}

/* ---- pages ---- */
function watch() {
  main.innerHTML = `<h1 class="sr">Watch the drive-through</h1><svg id="map" role="img" aria-label="The restaurant from above, with cars in the lane"></svg><section class="dock card" aria-label="Controls"><div class="staff"></div><div class="time"></div><div class="nums"><div><b id="nLine">–</b><span>cars in line</span></div><div><b id="nVisit">–</b><span>average visit</span></div><div><b id="nServed">–</b><span>served</span></div></div></section>`;
  const map = new Map2D($('#map')), put = (id, v) => { if ($(id).textContent !== String(v)) $(id).textContent = v; }; let cars, used;
  const player = new Player($('.time'), (...a) => { const n = map.draw(cars, used, ...a); put('#nLine', n.line.length); put('#nVisit', n.served ? min(n.visit) : '–'); put('#nServed', n.served); }, time, t => { time = t; });
  const get = async () => { const s = setup(S.watch); try { const r = await ask('run', { setup: s, seed: S.seed }); cars = read(r); used = s; player.start(); } catch (e) { if (!replaced(e) && player.alive) problem(main, show); } };
  steppers($('.staff'), 'watch', get); get(); return () => { player.stop(); map.stop(); };
}
function compare() {
  const lane = k => `<section class="lane" aria-label="Restaurant ${k.toUpperCase()}"><div class="info"><div class="who"><h2>${k.toUpperCase()}</h2><div class="staff" data-k="${k}"></div></div><div class="big"><b id="v${k}">–</b><span id="s${k}">average visit so far</span></div></div><svg class="road" data-k="${k}" role="img" aria-label="Cars at restaurant ${k.toUpperCase()}"></svg></section>`;
  main.innerHTML = `<h1 class="sr">Compare two restaurants</h1>${lane('a')}${lane('b')}<div class="under"><div class="time"></div><div class="answer" aria-live="polite"><p>Comparing 200 lunches…</p></div></div>`;
  const streets = { a: new Street($('.road[data-k=a]')), b: new Street($('.road[data-k=b]')) }, cars = {}, used = {};
  const player = new Player($('.time'), (...x) => { for (const k of ['a', 'b']) { const n = streets[k].draw(cars[k], used[k], ...x), v = n.served ? min(n.visit) : '–', s = `average visit so far, ${n.served} served`; if ($('#v' + k).textContent !== v) $('#v' + k).textContent = v; if ($('#s' + k).textContent !== s) $('#s' + k).textContent = s; } }, time, t => { time = t; });
  const fail = e => { if (!replaced(e) && player.alive) problem(main, show); };
  const run = async k => { const s = setup(S[k]); const r = await ask('run:' + k, { setup: s, seed: S.seed }); cars[k] = read(r); used[k] = s; if (cars.a && cars.b) player.start(); };
  const answer = async () => { const r = await ask('compare', { a: setup(S.a), b: setup(S.b), services: 200 }); if (!player.alive) return; const d = r.difference, same = r.low <= 0 && r.high >= 0, w = d < 0 ? 'B' : 'A', [lo, hi] = [Math.abs(r.low), Math.abs(r.high)].sort((x, y) => x - y), text = JSON.stringify(S.a) === JSON.stringify(S.b) ? 'Both restaurants have the same staff.' : same ? 'There is no clear difference between A and B.' : Math.abs(d) < 1 ? `${w} is less than a minute faster.` : `${w} is ${Math.round(Math.abs(d))} minute${Math.round(Math.abs(d)) === 1 ? '' : 's'} faster per visit.`;
    const line = (t, k, f) => `<tr><th scope="row">${t}</th><td>${f(r.a[k])}</td><td>${f(r.b[k])}</td></tr>`; $('.answer').innerHTML = `<div><h2>${text}</h2><p>This is the average of ${r.services} simulated lunches with the same customers for A and B.${same ? '' : ` The average difference is between ${one(lo)} and ${one(hi)} minutes, with 95% confidence.`}</p></div><table><thead><tr><th><span class="sr">Result</span></th><th scope="col">A</th><th scope="col">B</th></tr></thead><tbody>${line('Average visit', 'visit', v => one(v) + ' min')}${line('Served by 2:00 pm', 'served', v => Math.round(v))}${line('Kitchen busy', 'busy', v => Math.round(v * 100) + '%')}${line('Staff hours', 'staff_hours', v => +v.toFixed(1))}</tbody></table>`; };
  for (const k of ['a', 'b']) steppers($(`.staff[data-k=${k}]`), k, () => { run(k).catch(fail); answer().catch(fail); });
  Promise.all([run('a'), run('b'), answer()]).catch(fail); return () => { player.stop(); streets.a.stop(); streets.b.stop(); };
}
function staffing() {
  main.innerHTML = '<h1 class="sr">Best staffing</h1><div class="notice" role="status">Trying 21 staffing plans over 100 lunches…</div>'; let alive = true;
  ask('staffing', { setup: setup([1, 1]), services: 100 }).then(({ plans, services }) => {
    if (!alive) return; const at = (q, l) => plans.find(p => p.staff === q && p.lunch_staff === l), all = [1, 2, 3, 4, 5, 6];
    main.innerHTML = `<div class="best"><div><h1 aria-live="polite"></h1><p id="why"></p><div class="target"><label for="target">A visit may take <output></output></label><input type="range" id="target" min="5" max="30"></div><div class="row"><button class="main" id="use">Watch this plan</button></div></div><div class="grid card"><h2>Average minutes per visit</h2><table><thead><tr><th scope="col">Staff</th>${all.map(l => `<th scope="col"><span class="sr">At lunch: </span>${l}</th>`).join('')}</tr></thead><tbody>${all.map(q => `<tr><th scope="row">${q}</th>${all.map(l => l < q ? '<td></td>' : `<td><button class="cell" data-q="${q}" data-l="${l}"></button></td>`).join('')}</tr>`).join('')}</tbody></table><p class="key"><span>Down: Kitchen staff</span><span>Across: Staff at lunch</span></p><p class="key"><span><i class="pick"></i>Fewest staff hours</span><span><i class="ok"></i>Fast enough</span><span><i></i>Too slow</span></p></div></div>`;
    const range = $('#target'); let best; range.value = S.target;
    const draw = () => { S.target = +range.value; range.style.setProperty('--p', `${(S.target - 5) / 25 * 100}%`); $('.target output').textContent = `${S.target} minutes`; range.setAttribute('aria-valuetext', `${S.target} minutes`);
      const ok = plans.filter(p => p.visit <= S.target); best = ok.sort((a, b) => a.staff_hours - b.staff_hours || a.visit - b.visit)[0]; const all3 = best && at(best.lunch_staff, best.lunch_staff), fastest = Math.min(...plans.map(p => p.visit));
      $('.best h1').textContent = best ? `You need ${people([best.staff, best.lunch_staff])}.` : 'No plan is fast enough.';
      $('#why').textContent = !best ? `Even the fastest plan takes ${one(fastest)} minutes. Allow more time, or change the settings.` : `A visit takes ${one(best.visit)} minutes on average, and the plan uses ${best.staff_hours} staff hours.` + (best.staff < best.lunch_staff ? ` With ${best.lunch_staff} staff all day, it would take ${one(all3.visit)} minutes and use ${all3.staff_hours} staff hours.` : ''); $('#use').hidden = !best;
      document.querySelectorAll('.cell').forEach(b => { const p = at(+b.dataset.q, +b.dataset.l), pick = p === best, fine = p.visit <= S.target; b.className = `cell${pick ? ' pick' : fine ? ' ok' : ''}`; b.textContent = p.visit < 99.95 ? one(p.visit) : Math.round(p.visit); b.setAttribute('aria-label', `${p.staff} staff and ${p.lunch_staff} at lunch: ${one(p.visit)} minutes, ${pick ? 'best plan' : fine ? 'fast enough' : 'too slow'}. Watch this plan`); }); save(); };
    const go = (q, l) => { S.watch = [q, l]; save(); location.hash = '#/watch'; }; range.oninput = draw; $('#use').onclick = () => go(best.staff, best.lunch_staff); $('.grid').onclick = e => { const b = e.target.closest('.cell'); if (b) go(+b.dataset.q, +b.dataset.l); }; draw(); if (!services) return;
  }).catch(e => { if (alive && !replaced(e)) problem(main, show); }); return () => { alive = false; };
}

/* ---- settings and about ---- */
const dialog = $('#settings'), form = dialog.querySelector('form'), group = (title, keys) => `<h3>${title}</h3>${keys.map(k => `<label>${FIELDS[k][0]}<input name="${k}" type="number" inputmode="decimal" step="any" min="${FIELDS[k][1]}" max="${FIELDS[k][2]}" aria-describedby="sError"></label>`).join('')}`;
$('#fields').innerHTML = group('Cars an hour', ['quiet_cars', 'lunch_cars']) + group('Average minutes', ['order', 'payment', 'cooking', 'handover']);
const fill = v => { for (const k in FIELDS) { form.elements[k].value = v[k]; form.elements[k].removeAttribute('aria-invalid'); } $('#sError').textContent = ''; };
$('#openSettings').onclick = () => { fill(S.base); dialog.showModal(); }; $('#reset').onclick = () => fill(BASE);
form.onsubmit = e => { const v = {}; let bad; for (const k in FIELDS) { const f = form.elements[k]; v[k] = f.value.trim() === '' ? NaN : +f.value; const ok = inside(v[k], FIELDS[k]); f.toggleAttribute('aria-invalid', false); if (!ok) { f.setAttribute('aria-invalid', 'true'); bad ||= k; } } if (bad) { e.preventDefault(); const [t, low, high] = FIELDS[bad]; $('#sError').textContent = `${t}: Enter a number from ${low} to ${high}.`; form.elements[bad].focus(); return; } S.base = v; save(); show(); };
$('#openAbout').onclick = () => $('#about').showModal(); $('#closeAbout').onclick = () => $('#about').close(); for (const d of document.querySelectorAll('dialog')) d.onclick = e => { if (e.target === d) d.close(); }; $('.skip').onclick = e => { e.preventDefault(); main.focus(); };

/* ---- pages ---- */
const PAGES = { watch: [watch, 'Watch'], compare: [compare, 'Compare'], staffing: [staffing, 'Best staffing'] };
function show(e) { leave(); const k = location.hash.replace(/^#\/?/, ''), page = Object.hasOwn(PAGES, k) ? k : 'watch'; document.body.dataset.page = page; document.title = `${PAGES[page][1]} | Drive-Through Service Simulation`; document.querySelectorAll('nav a').forEach(a => a.hash === '#/' + page ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')); leave = PAGES[page][0](); if (e?.type === 'hashchange') { scrollTo(0, 0); main.focus({ preventScroll: true }); } }
addEventListener('hashchange', show); show();
