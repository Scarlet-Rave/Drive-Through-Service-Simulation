"""Opens the pages in a real browser and uses every control.

Run: python tests/browser.py. CHANNEL=msedge tests in Edge, BASE tests a live address, ONLY picks tests by name.
"""
import os
import re
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Empty, Queue

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from drive_through.analysis import compare, staffing_plans  # noqa: E402
from drive_through.setup import Setup  # noqa: E402
from drive_through.simulation import make_customers, simulate  # noqa: E402
from main import app  # noqa: E402

CHANNEL, BASE = os.environ.get("CHANNEL", "chrome"), os.environ.get("BASE")
OUT, KEY = ROOT / "test-output" / CHANNEL, "drive-through-v1"
SIZES = [(320, 640), (360, 640), (390, 844), (768, 1024), (844, 390), (1024, 600), (1280, 720), (1440, 900), (1920, 1080), (2560, 1391)]
READY = {"watch": ".car", "compare": ".answer table", "staffing": ".cell"}
TESTS = {}


def test(function):
    TESTS[function.__name__.replace("_", " ")] = function
    return function


class Site:
    def __init__(self, browser, url):
        self.browser, self.url, self.errors, self.contexts = browser, url, [], []

    def open(self, w=1440, h=900, page="watch", init=None, ready=True, block=None, calm=True):
        context = self.browser.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if calm else "no-preference")
        self.contexts.append(context)
        context.set_default_timeout(12000)
        p = context.new_page()
        p.on("pageerror", lambda e: self.errors.append(str(e)))
        p.on("console", lambda m: self.errors.append(m.text) if m.type == "error" else None)
        if init:
            p.add_init_script(init)
        if block:
            p.route(block, lambda route: route.abort())
        p.goto(f"{self.url}#/{page}")
        if ready:
            p.wait_for_selector(READY.get(page, ".car"), state="attached")
        return p


def go(p, name):
    p.click(f"nav a[href='#/{name}']")
    p.wait_for_selector(READY[name], state="attached")


def seek(p, minute):
    p.evaluate("t => { const r = document.querySelector('.time input'); r.value = t; r.dispatchEvent(new Event('input')); }", minute)


def numbers(staff, lunch, minute, seed=117, **base):
    cars = simulate(Setup(staff=staff, lunch_staff=lunch, **base), make_customers(Setup(**base), seed))
    done = [c for c in cars if c.leave <= minute]
    here = [c for c in cars if c.arrive <= minute < c.leave]
    return len(here), round(sum(c.leave - c.arrive for c in done) / len(done)), len(done)


def shown(p):
    return tuple(int(re.sub(r"\D", "", p.inner_text(i)) or -1) for i in ("#nLine", "#nVisit", "#nServed"))


def expect(p, want):
    for _ in range(60):
        if shown(p) == want:
            return
        p.wait_for_timeout(100)
    raise AssertionError(f"shown {shown(p)}, expected {want}")


def until(p, check, what):
    for _ in range(150):
        if check():
            return
        p.wait_for_timeout(50)
    raise AssertionError(what)


@test
def watch_shows_the_python_results(site):
    p = site.open()
    for minute in (30, 100, 179):
        seek(p, minute)
        expect(p, numbers(1, 1, minute))
    step = p.locator(".step button")
    step.nth(1).click()
    expect(p, numbers(2, 2, 179))
    step.nth(3).click()
    expect(p, numbers(2, 3, 179))
    assert p.locator(".cooks > g").count() == 3
    assert p.locator(".cooks > g").nth(2).get_attribute("opacity") == "0.3"
    step.nth(0).click()
    step.nth(2).click()
    expect(p, numbers(1, 2, 179))


@test
def staff_buttons_stay_within_their_limits(site):
    p = site.open()
    step = p.locator(".step button")
    assert step.nth(0).is_disabled() and step.nth(2).is_disabled()
    for _ in range(5):
        step.nth(1).click()
    assert p.locator(".step b").all_inner_texts() == ["6", "6"] and step.nth(1).is_disabled() and step.nth(3).is_disabled()
    step.nth(0).click()
    assert p.locator(".step b").all_inner_texts() == ["5", "5"]
    step.nth(3).click()
    step.nth(0).click()
    assert p.locator(".step b").all_inner_texts() == ["4", "6"]
    until(p, lambda: p.locator(".cooks > g").count() == 6, "six cooks are not shown")


@test
def cars_never_overlap_in_the_line(site):
    p = site.open()
    for minute in (60, 100, 150):
        seek(p, minute)
        spots = p.evaluate("[...document.querySelectorAll('.car')].map(e => e.getAttribute('transform').match(/-?[\\d.]+/g).map(Number))")
        for i, a in enumerate(spots):
            for b in spots[i + 1:]:
                assert (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 > 50 ** 2, (minute, a, b)


@test
def playing_pausing_and_speed(site):
    p = site.open(calm=False)
    clock = p.locator(".time output")
    until(p, lambda: clock.inner_text() != "12:00 pm", "the clock does not run")
    p.click(".play")
    a = clock.inner_text()
    p.wait_for_timeout(1300)
    assert clock.inner_text() == a and p.get_attribute(".play", "aria-label") == "Play"
    p.click(".speed")
    p.click(".speed")
    assert p.inner_text(".speed") == "8×"
    seek(p, 176)
    p.click(".play")
    until(p, lambda: clock.inner_text() == "2:00 pm", "the service does not end")
    p.wait_for_selector(".play[aria-label=Play]")
    p.click(".play")
    until(p, lambda: clock.inner_text().startswith("11:"), "the service does not start again")


@test
def moving_cars_stay_on_the_road_and_apart(site):
    p = site.open(calm=False)
    p.click(".speed")
    seek(p, 85)
    for _ in range(12):
        p.wait_for_timeout(250)
        spots = p.evaluate("[...document.querySelectorAll('.car')].map(e => e.getAttribute('transform').match(/-?[\\d.]+/g).map(Number))")
        for i, a in enumerate(spots):
            for b in spots[i + 1:]:
                assert (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 > 40 ** 2, (a, b)


@test
def reduced_motion_waits_for_play(site):
    p = site.open()
    assert p.get_attribute(".play", "aria-label") == "Play"
    p.wait_for_timeout(1300)
    assert p.inner_text(".time output") == "12:00 pm"


@test
def compare_shows_the_python_results(site):
    p = site.open(page="compare")
    r = compare(Setup(), Setup(staff=3, lunch_staff=3), 200)
    cells = p.locator(".answer td").all_inner_texts()
    assert cells[:4] == [f"{r['a']['visit']:.1f} min", f"{r['b']['visit']:.1f} min", str(round(r["a"]["served"])), str(round(r["b"]["served"]))], cells
    assert p.inner_text(".answer h2") == f"B is {round(-r['difference'])} minutes faster per visit."
    assert f"between {-r['high']:.1f} and {-r['low']:.1f} minutes" in p.inner_text(".answer p")
    seek(p, 100)
    for k, plan in (("a", (1, 1)), ("b", (3, 3))):
        _, visit, served = numbers(*plan, 100)
        assert p.inner_text(f"#v{k}") == f"{visit} min" and f"{served} served" in p.inner_text(f"#s{k}")


@test
def compare_says_when_there_is_no_difference(site):
    p = site.open(page="compare")
    b = p.locator(".staff[data-k=b] .step button")
    b.nth(0).click()
    b.nth(0).click()
    p.wait_for_selector("text=Both restaurants have the same staff.")
    a = p.locator(".staff[data-k=a] .step button")
    for _ in range(4):
        a.nth(1).click()
    for _ in range(5):
        b.nth(1).click()
    p.wait_for_selector("text=/less than a minute faster|no clear difference/")


@test
def best_staffing_picks_the_cheapest_plan(site):
    p = site.open(page="staffing")
    plans = staffing_plans(Setup(), 100)
    for target in (10, 13, 30, 7):
        p.evaluate("t => { const r = document.querySelector('#target'); r.value = t; r.dispatchEvent(new Event('input')); }", target)
        best = min((q for q in plans if q["visit"] <= target), key=lambda q: (q["staff_hours"], q["visit"]))
        want = f"{best['staff']} kitchen staff" + ("" if best["staff"] == best["lunch_staff"] else f" and {best['lunch_staff']} at lunch")
        assert p.inner_text(".best h1") == f"You need {want}.", (target, p.inner_text(".best h1"), want)
        assert p.locator(".cell.pick").count() == 1 and p.locator(".cell.ok").count() == sum(q["visit"] <= target for q in plans) - 1
    p.evaluate("(() => { const r = document.querySelector('#target'); r.value = 5; r.dispatchEvent(new Event('input')); })()")
    assert p.inner_text(".best h1") == "No plan is fast enough." and p.is_hidden("#use")
    p.evaluate("(() => { const r = document.querySelector('#target'); r.value = 10; r.dispatchEvent(new Event('input')); })()")
    p.click("#use")
    p.wait_for_selector(".car", state="attached")
    assert p.locator(".step b").all_inner_texts() == ["2", "3"]


@test
def settings_change_every_page(site):
    p = site.open()
    p.click("#openSettings")
    p.fill("[name=cooking]", "2")
    p.fill("[name=lunch_cars]", "50")
    p.click("#settings .main")
    seek(p, 100)
    expect(p, numbers(1, 1, 100, cooking=2, lunch_cars=50))
    p.reload()
    p.wait_for_selector(".car", state="attached")
    p.click("#openSettings")
    assert p.input_value("[name=cooking]") == "2"
    p.click("#reset")
    assert p.input_value("[name=cooking]") == "4"
    p.click("#settings .main")
    seek(p, 100)
    expect(p, numbers(1, 1, 100))


@test
def wrong_settings_are_explained(site):
    p = site.open()
    p.click("#openSettings")
    for name, value, text in (("cooking", "", "Cooking one order: Enter a number from 0.5 to 15."), ("quiet_cars", "500", "Before and after lunch: Enter a number from 2 to 60."), ("order", "-1", "Ordering: Enter a number from 0.2 to 5.")):
        p.click("#reset")
        p.fill(f"[name={name}]", value)
        p.click("#settings .main")
        assert p.inner_text("#sError") == text and p.is_visible("#settings")
        assert p.evaluate("document.activeElement.name") == name
    p.keyboard.press("Escape")
    assert p.is_hidden("#settings")


@test
def backend_problem_gives_a_message_and_can_be_retried(site):
    for page in READY:
        p = site.open(page=page, ready=False, block="**/api/**")
        p.wait_for_selector("text=The simulation could not be reached")
        p.unroute("**/api/**")
        p.click("text=Try again")
        p.wait_for_selector(READY[page], state="attached")
    assert site.errors and all("Failed to load" in e for e in site.errors), site.errors
    site.errors.clear()


@test
def damaged_or_blocked_storage(site):
    for init in (f"localStorage.setItem('{KEY}', '{{bad')", f"localStorage.setItem('{KEY}', JSON.stringify({{ watch: [9, 1], a: 'x', base: {{ cooking: 'a', order: 1e9 }}, target: 0 }}))", f"localStorage.setItem('{KEY}', 'null')",
                 "Object.defineProperty(window, 'localStorage', { get() { throw new Error('no'); } })"):
        p = site.open(init=init)
        assert p.locator(".step b").all_inner_texts() == ["1", "1"]
        seek(p, 100)
        expect(p, numbers(1, 1, 100))


@test
def keyboard_only_with_a_visible_focus(site):
    p = site.open()
    seen = []
    for _ in range(12):
        p.keyboard.press("Tab")
        seen.append(p.evaluate("(() => { const a = document.activeElement, s = getComputedStyle(a); return [a.id || a.className || a.textContent.trim() || a.getAttribute('aria-label') || a.type, s.outlineStyle]; })()"))
    assert [s[0] for s in seen[:7]] == ["skip", "logo", "Watch", "Compare", "Best staffing", "openSettings", "openAbout"], seen
    assert all(s[1] != "none" for s in seen), seen
    p.focus(".step button[data-i='0'][data-d='1']")
    p.keyboard.press("Enter")
    assert p.locator(".step b").all_inner_texts() == ["2", "2"]
    assert p.evaluate("document.activeElement.getAttribute('aria-label')") == "Kitchen staff: One more"


@test
def about_window_and_unknown_page(site):
    p = site.open(page="nothing")
    assert p.locator("nav [aria-current]").inner_text() == "Watch"
    p.click("#openAbout")
    text = p.inner_text("#about")
    assert "are invented" in text and "Based on an Undergraduate group project completed in April 2026." in text and "no longer available" not in text
    p.click("#closeAbout")
    go(p, "compare")
    go(p, "staffing")
    p.go_back()
    p.wait_for_selector(".answer table")


@test
def quick_changes_end_with_the_last_choice(site):
    p = site.open()
    seek(p, 120)
    for _ in range(4):
        p.locator(".step button").nth(1).click()
    for _ in range(3):
        p.locator(".step button").nth(0).click()
    expect(p, numbers(2, 2, 120))
    go(p, "compare")
    go(p, "watch")
    go(p, "staffing")
    go(p, "watch")


def fits(w, h):
    def check(site):
        p = site.open(w, h)
        p.evaluate(f"localStorage.setItem('{KEY}', JSON.stringify({{ watch: [4, 6], a: [1, 1], b: [2, 6] }}))")
        p.reload()
        for name in READY:
            p.wait_for_selector(READY["watch"], state="attached") if name == "watch" else go(p, name)
            if name != "staffing":
                seek(p, 100)
            p.wait_for_timeout(150)
            p.screenshot(path=OUT / f"{w}-{name}.png", full_page=True)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} scrolls sideways"
            cut = p.evaluate("""[...document.querySelectorAll('header a, header button, main b, main span:not(.sr), main p, main h2, main td, main th, main button, main output')].filter(e => { const r = e.getBoundingClientRect(); return r.width && !e.closest('.sr') && (r.left < -1 || r.right > innerWidth + 1 || e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline'); }).map(e => e.className + ' ' + e.textContent.slice(0, 40))""")
            assert not cut, f"{name}: {cut}"
            assert p.locator(".logo").bounding_box()["height"] < 40, "the name wraps"
            small = p.evaluate("[...document.querySelectorAll('button, nav a')].filter(x => x.offsetParent && (x.getBoundingClientRect().height < 24 || x.getBoundingClientRect().width < 24)).map(x => x.textContent)")
            assert not small, small
            if name == "watch":
                m, d = p.locator("#map").bounding_box(), p.locator(".dock").bounding_box()
                assert m["y"] + m["height"] <= d["y"] + 1
                if h >= 600 and w >= 360:
                    assert p.evaluate("document.documentElement.scrollHeight <= innerHeight + 1"), "the map does not fit"
        for button, dialog in (("#openSettings", "#settings"), ("#openAbout", "#about")):
            p.click(button)
            b = p.locator(dialog).bounding_box()
            assert b["x"] >= 0 and b["y"] >= 0 and b["y"] + b["height"] <= h + 1
            p.keyboard.press("Escape")
    return check


for size in SIZES:
    TESTS["fits {}x{}".format(*size)] = fits(*size)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    url, server = BASE, None
    if not url:
        server = uvicorn.Server(uvicorn.Config(app, port=int(os.environ.get("PORT", 4820)), log_level="error"))
        threading.Thread(target=server.run, daemon=True).start()
        while not server.started:
            time.sleep(0.05)
        url = f"http://127.0.0.1:{server.config.port}/"
    only, queue, passed, start = os.environ.get("ONLY", ""), Queue(), [], time.perf_counter()
    chosen = [n for n in TESTS if only in n]
    for name in chosen:
        queue.put(name)

    def work(_):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=CHANNEL)
            while True:
                try:
                    name = queue.get_nowait()
                except Empty:
                    break
                site = Site(browser, url)
                try:
                    TESTS[name](site)
                    assert not site.errors, site.errors
                    passed.append(name)
                    print("ok  ", name, flush=True)
                except Exception:
                    print("FAIL", name, "\n", "".join(traceback.format_exc().splitlines(True)[-9:]), flush=True)
                for context in site.contexts:
                    context.close()
            browser.close()

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(work, range(4)))
    if server:
        server.should_exit = True
    print(f"\n{len(passed)}/{len(chosen)} passed in {CHANNEL}, {time.perf_counter() - start:.0f} s")
    sys.exit(len(passed) != len(chosen))


if __name__ == "__main__":
    main()
