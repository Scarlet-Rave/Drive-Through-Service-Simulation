// Reads one simulated service. The backend sends the times of every car, and this finds where each car is at a given moment.
export const END = 180;
export const clock = t => { const m = Math.floor(660 + t); return `${Math.floor(m / 60) % 12 || 12}:${String(m % 60).padStart(2, '0')} ${m < 720 ? 'am' : 'pm'}`; };
const COLORS = ['#e4483d', '#2f6fdd', '#f2b705', '#1d9a6c', '#8a5bd6', '#5b6675', '#e98fb3', '#19a7b8'];
export const read = ({ columns, cars }) => cars.map((c, i) => ({ i, color: COLORS[(i * 5 + (i >> 3)) % 8], ...Object.fromEntries(columns.map((k, j) => [k, c[j]])) }));
export function at(cars, t) {
  const order = [], pay = [], pickup = [], cooking = []; let served = 0, total = 0, tickets = 0;
  for (const c of cars) {
    if (c.cook_start <= t && c.cooked > t) cooking.push(c); if (c.paid <= t && c.cook_start > t) tickets++;
    if (c.arrive > t) continue; if (c.leave <= t) { served++; total += c.leave - c.arrive; } else (t < c.order_left ? order : t < c.pay_left ? pay : pickup).push(c);
  }
  return { order, pay, pickup, line: [...pickup, ...pay, ...order], cooking, tickets, served, visit: served ? total / served : 0 };
}
// Moves cars smoothly towards their places, without passing the car in front.
export class Traffic {
  constructor(stops, gap, end) { Object.assign(this, { stops, gap, end, enter: -gap, place: new Map() }); }
  move(cars, now, t, step, speed, jump) {
    let ahead = Infinity; const out = [], stage = c => now.pickup.includes(c) ? 'pickup' : now.pay.includes(c) ? 'pay' : 'order', rate = this.gap * 5, gone = cars.filter(c => c.leave <= t && c.leave > t - (this.end - this.stops.pickup) / rate).reverse();
    for (const c of [...gone, ...now.line]) {
      const left = c.leave <= t, goal = left ? this.stops.pickup + (t - c.leave) * rate : Math.min(this.stops[stage(c)], ahead - this.gap); let x = this.place.get(c.i);
      if (x === undefined || jump || goal < x - this.gap) x = jump || left ? goal : Math.min(this.enter, goal); else if (left) x = Math.max(x, goal); else x = Math.min(goal, x + Math.max(60, (goal - x) * 2.6) * Math.max(.6, speed) * step);
      if (!left) x = Math.min(x, ahead - this.gap * .9); this.place.set(c.i, x); if (!left || x < this.stops.pickup + this.gap) ahead = x; out.push([c, x, left]);
    }
    const kept = new Set(out.map(o => o[0].i)); for (const i of this.place.keys()) if (!kept.has(i)) this.place.delete(i); return out;
  }
}
// Keeps one drawing for every car and moves it.
export function place(layer, list, draw, where) { const old = new Map([...layer.children].map(e => [+e.dataset.car, e])); for (const item of list) { const c = item[0]; let e = old.get(c.i); if (e) old.delete(c.i); else { e = document.createElementNS('http://www.w3.org/2000/svg', 'g'); e.dataset.car = c.i; e.classList.add('car'); e.innerHTML = draw(c.color); layer.append(e); } e.setAttribute('transform', where(item)); } old.forEach(e => e.remove()); }
export const setHTML = (el, html) => { if (el.dataset.was !== html) { el.dataset.was = html; el.innerHTML = html; } };
export const atWork = (setup, i, t) => i < setup.staff || (t >= 60 && t < 120);
