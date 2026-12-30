// The clock with its play button, slider and speed.
import { END, clock } from './service.js';
const PLAY = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 2.500v15l12-7.500z"/></svg>', PAUSE = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3h4v14H5zM11 3h4v14h-4z"/></svg>', calm = matchMedia('(prefers-reduced-motion: reduce)');
export class Player {
  constructor(el, draw, start, onMove) {
    Object.assign(this, { draw, t: start, on: !calm.matches, speed: 1, last: 0, alive: true, ready: false, onMove });
    el.innerHTML = `<button class="play"></button><input type="range" min="0" max="${END}" step="1" aria-label="Time of day"><output></output><button class="speed"></button>`; [this.button, this.range, this.out, this.fast] = el.children;
    this.button.onclick = () => { if (this.t >= END) this.t = 0; this.on = !this.on; this.show(); }; this.range.oninput = () => { this.t = +this.range.value; this.show(); if (this.ready) draw(this.t, 0, 1, true); };
    this.fast.onclick = () => { this.speed = { 1: 3, 3: 8, 8: 1 }[this.speed]; this.show(); }; this.show(); requestAnimationFrame(n => this.tick(n));
  }
  show() { const p = this.on ? PAUSE : PLAY; if (this.was !== p) { this.was = p; this.button.innerHTML = p; this.button.setAttribute('aria-label', this.on ? 'Pause' : 'Play'); } if (+this.range.value !== Math.round(this.t)) this.range.value = this.t; this.range.style.setProperty('--p', `${this.t / END * 100}%`); const c = clock(this.t); if (this.out.textContent !== c) { this.out.textContent = c; this.range.setAttribute('aria-valuetext', c); } const f = `${this.speed}×`; if (this.fast.textContent !== f) { this.fast.textContent = f; this.fast.setAttribute('aria-label', `Speed: ${this.speed} times`); } this.onMove?.(this.t); }
  tick(n) { if (!this.alive) return; const step = Math.min(.1, (n - this.last) / 1000); this.last = n; if (this.on && this.ready) { this.t = Math.min(END, this.t + step * this.speed); if (this.t >= END) this.on = false; this.show(); this.draw(this.t, step, this.speed, false); } requestAnimationFrame(m => this.tick(m)); }
  start() { this.ready = true; this.draw(this.t, 0, 1, true); } stop() { this.alive = false; }
}
