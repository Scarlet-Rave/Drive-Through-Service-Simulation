// The drive-through from the side, for comparing two restaurants.
import { at, Traffic, place, setHTML, atWork } from './service.js';
const car = c => `<g transform="translate(-30 0)"><path d="M3 24v-7q0-4 5-5l6-1 6-7q2-2 5-2h13q4 0 6 3l5 7 7 1q4 1 4 5v6q0 2-2 2H5q-2 0-2-2z" fill="${c}"/><path d="M18 11l5-6q1-1 3-1h4v7zM33 4h5q2 0 3 1l4 6H33z" fill="#e6f4fb"/><circle cx="16" cy="26" r="5.500" fill="#20262e"/><circle cx="16" cy="26" r="2.200" fill="#cfd6dd"/><circle cx="48" cy="26" r="5.500" fill="#20262e"/><circle cx="48" cy="26" r="2.200" fill="#cfd6dd"/></g>`;
const label = (x, y, t) => `<text x="${x}" y="${y}" font-size="16" font-weight="600" text-anchor="middle" fill="#17251d">${t}</text>`;
export class Street {
  constructor(svg) {
    this.svg = svg; this.traffic = new Traffic({ order: 820, pay: 1010, pickup: 1240 }, 62, 1480); this.watch = new ResizeObserver(() => { this.size(); this.again?.(); }); this.watch.observe(svg); this.size();
    svg.innerHTML = `<path d="M0 158q180-40 380-14t420-8 600 6v16H0z" fill="#c5dac7"/><path d="M806 158V98q0-6 6-6h34q6 0 6 6v60" fill="#fff"/><rect x="814" y="101" width="30" height="22" rx="4" fill="#ffd23f"/>${label(829, 82, 'Order')}<rect x="930" y="36" width="400" height="122" rx="10" fill="#fff"/><path d="M918 24h424v12${'q0 10-10.600 10t-10.600-10'.repeat(20)}z" fill="#17653f"/><rect x="978" y="72" width="64" height="48" rx="7" fill="#cfe7f3"/><rect x="1208" y="72" width="64" height="48" rx="7" fill="#cfe7f3"/>${label(1010, 65, 'Pay')}${label(1240, 65, 'Pick up')}<g class="cooks"></g><rect y="156" width="1400" height="34" fill="#47524c"/><path d="M0 173H1400" stroke="#fff" stroke-opacity=".2" stroke-width="2" stroke-dasharray="16 18"/><g class="cars"></g><g class="more"></g>`; this.q = s => svg.querySelector(s);
  }
  size() { const w = this.svg.clientWidth || 1400; this.left = w < 560 ? 700 : w < 900 ? 480 : 0; this.traffic.enter = this.left - 62; this.svg.setAttribute('viewBox', `${this.left} 14 ${1400 - this.left} 176`); }
  draw(cars, setup, t, step, speed, jump) {
    this.again = () => this.draw(cars, setup, t, 0, 1, true); const now = at(cars, t), list = this.traffic.move(cars, now, t, step, speed, jump); place(this.q('.cars'), list, car, ([, x]) => `translate(${x.toFixed(1)} 137)`);
    const hidden = list.filter(([, x, left]) => !left && x < this.left + 24).length, x = this.left + 16; setHTML(this.q('.more'), hidden ? `<rect x="${x}" y="96" width="${hidden > 9 ? 134 : 124}" height="32" rx="16" fill="#17251d"/><text x="${x + 16}" y="118" font-size="16" font-weight="600" fill="#fff">+${hidden} waiting</text>` : '');
    const n = setup.lunch_staff; setHTML(this.q('.cooks'), Array.from({ length: n }, (_, i) => { const c = now.cooking.find(c => c.cook === i), f = c ? (t - c.cook_start) / (c.cooked - c.cook_start) : 0; return `<g transform="translate(${1125 + (i % 3 - (Math.min(n, 3) - 1) / 2) * 42} ${n > 3 ? 78 + (i > 2) * 40 : 98})" opacity="${c || atWork(setup, i, t) ? 1 : .3}"><circle r="14" fill="${c ? '#e5f2e8' : '#eef2ee'}"/><circle r="14" fill="none" stroke="#d5e0d7" stroke-width="4"/>${c ? `<circle r="14" fill="none" stroke="#17653f" stroke-width="4" pathLength="100" stroke-dasharray="${Math.round(f * 50) * 2} 100" transform="rotate(-90)"/>` : ''}</g>`; }).join('')); return now;
  }
  stop() { this.watch.disconnect(); }
}
