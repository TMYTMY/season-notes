#!/usr/bin/env python3
"""Behaviour harness: one seeded career run, driven by clicking.

Loads career.html with a fixed seed, plays every screen through its real
buttons, and asserts what a player can observe: at least 26 decisions, the
20-year-old chapter report, no page errors, a v5 save that reloads to the
same card, and a 390 px layout without horizontal overflow or tap targets
under 44 px.

Also locks three Career Notes quirks on the same page load, before the run:

- With no save, and with a finished-run save, #btnResume stays hidden.
  Computed display is none, the box is 0×0 with no client rects, and the
  control is not clickable. An author `display:none !important` rule must
  match it so `.btn { display }` cannot show it. An unfinished save must
  still show a clickable resume button.
- At 390 px, end-game #toast must not cover the sticky HUD, including
  「← 主頁」 and the stats row, at scroll 0 and after scrolling.
- Allocation +/− steppers are `button type="button"` with computed
  `touch-action: manipulation`. The viewport meta must not set
  `user-scalable=no`. visualViewport.scale is not a signal: this Chromium
  build stays at scale 1 even for a control with `touch-action: auto`, so
  that reading cannot prove the iOS double-tap zoom bug is fixed.

Usage:
  python3 tools/play_test.py --door f4 --seed 11
  python3 tools/play_test.py --door street --seed 11 --shots /tmp/shots
  python3 tools/play_test.py --door rally --seed 11 --twice

Requires: playwright (pip install playwright; playwright install chromium),
or PLAYWRIGHT_CHROME_PATH pointing at a Chromium binary.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DOORS = ("f4", "rally", "street")
MIN_DECISIONS = 26

IDLE_JS = r"""() => {
  const on = id => {
    const el = document.querySelector(id);
    return !!(el && el.classList.contains('on'));
  };
  if (on('#scIntro')) return 'intro';
  if (on('#scEnd')) return 'end';
  if (on('#scAlloc')) {
    const btn = document.querySelector('#btnAlloc');
    const left = document.querySelector('#leftPts');
    if (!btn || !left) return '';
    return (!btn.disabled || left.textContent === '10') ? 'alloc' : '';
  }
  if (on('#scDoor')) {
    const b = document.querySelector('#doorOpts button.opt');
    return b && !b.disabled ? 'door' : '';
  }
  if (on('#scCard')) {
    const box = document.querySelector('#cardOpts');
    const b = box && box.querySelector('button.opt');
    return b && !b.disabled && box.dataset.locked !== '1' ? 'card' : '';
  }
  return '';
}"""

UI_JS = r"""() => {
  const on = [...document.querySelectorAll('section')].filter(s => s.classList.contains('on'))[0];
  const snap = window.__snapshot();
  const beat = snap.beats && snap.beats[snap.bi];
  return {
    section: on ? on.id : null,
    year: snap.year,
    bi: snap.bi,
    card: beat && beat.card ? {id: beat.card.id, t: beat.card.t} : null,
    kicker: (document.querySelector('#cardKicker') || {}).textContent || '',
    title: (document.querySelector('#cardTitle') || {}).textContent || '',
    options: [...document.querySelectorAll('#cardOpts button.opt')].map(b => b.textContent.trim())
  };
}"""

STATS_JS = r"""() => {
  const s = window.__snapshot();
  return {
    decisions: s.stat.decisions,
    checks: s.stat.checks,
    wins: s.stat.wins,
    fails: s.stat.fails,
    crashes: s.stat.crashes,
    inj: s.inj,
    log: s.log.length,
    over: !!s.over,
    endKind: s.endKind,
    report: s.report || null,
    attributes: s.a,
    route: s.door || s.forced || null,
    used: s.used || []
  };
}"""

MOBILE_JS = r"""() => {
  const vw = window.innerWidth;
  const sw = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
  const bad = [];
  document.querySelectorAll('button, a[href], [role="button"]').forEach(el => {
    if (el.offsetParent === null) return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (r.width < 44 || r.height < 44) {
      bad.push({
        el: el.id || String(el.className) || el.tagName,
        w: Math.round(r.width),
        h: Math.round(r.height)
      });
    }
  });
  return {vw: vw, sw: sw, bad: bad};
}"""

POOL_JS = r"""() => {
  const ids = new Set();
  const add = c => { if (c && c.id) ids.add(c.id); };
  CARDS.forEach(add);
  ['f4', 'rally', 'street'].forEach(r => {
    add(ENTRY[r]);
    (ROUTE19[r] || []).forEach(add);
    const t = ROUTE20[r];
    (Array.isArray(t) ? t : [t]).forEach(add);
    (ROUTE20B[r] || []).forEach(add);
  });
  EXAM.forEach(add);
  return {total: ids.size, ids: [...ids]};
}"""

SAVE_JS = r"""() => {
  const raw = localStorage.getItem('career.save.v5');
  if (!raw) return {present: false};
  try {
    const o = JSON.parse(raw);
    return {present: true, v: o.v, year: o.year, decisions: o.stat && o.stat.decisions, endKind: o.endKind};
  } catch (e) {
    return {present: true, bad: String(e)};
  }
}"""


def launch(p):
    return p.chromium.launch(
        args=["--no-sandbox"],
        executable_path=os.environ.get("PLAYWRIGHT_CHROME_PATH") or None,
    )


def open_page(browser, url, width=390, height=844):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        reduced_motion="reduce",
    )
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_function("() => typeof window.__snapshot === 'function'", timeout=20000)
    return context, page, errors


def career_url(seed, door, path=None):
    target = Path(path).resolve() if path else ROOT / "career.html"
    return "%s?seed=%d&door=%s" % (target.as_uri(), seed, door)


def wait_idle(page, timeout=60000):
    page.wait_for_function(IDLE_JS, timeout=timeout)
    return page.evaluate(IDLE_JS)


def click_js(page, selector, index=None):
    if index is None:
        page.evaluate("sel => document.querySelector(sel).click()", selector)
    else:
        page.evaluate(
            "args => document.querySelectorAll(args[0])[args[1]].click()",
            [selector, index],
        )


def ui(page):
    return page.evaluate(UI_JS)


def stats(page):
    return page.evaluate(STATS_JS)


def snapshot(page):
    return page.evaluate("() => window.__snapshot()")


def audit_mobile(page):
    return page.evaluate(MOBILE_JS)


def card_pool(page):
    return page.evaluate(POOL_JS)


def save_state(page):
    return page.evaluate(SAVE_JS)


def assign_points(page):
    rows = [3, 2, 2, 1, 1, 1]
    page.evaluate(
        """rows => {
          document.querySelectorAll('#allocList .arow').forEach((row, i) => {
            const plus = row.querySelector('[data-d="1"]');
            for (let n = 0; n < rows[i]; n++) plus.click();
          });
        }""",
        rows,
    )


def door_index(page, door):
    labels = page.evaluate("() => [...document.querySelectorAll('#doorOpts button.opt')].map(b => b.textContent)")
    names = {"f4": "F4", "rally": "Rally", "street": "街頭"}
    for i, label in enumerate(labels):
        if names[door] in label:
            return i
    return 0


def choose(title, count, step, seed, retries):
    if title == "肥佬":
        return 0 if retries < 3 else 1
    if title == "波箱":
        return 1
    if count <= 1:
        return 0
    return (step + seed) % count


def record_view(page, audit):
    view = audit_mobile(page)
    audit["views"] += 1
    audit["max_scroll"] = max(audit["max_scroll"], view["sw"])
    for bad in view["bad"]:
        key = "%s %dx%d" % (bad["el"], bad["w"], bad["h"])
        if key not in audit["violations"]:
            audit["violations"].append(key)


def take_shot(page, shots, door, seed, name):
    if not shots:
        return
    folder = Path(shots)
    folder.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(folder / ("%s-%d-%s.png" % (door, seed, name))))


def resume_probe(page):
    before_state = snapshot(page)
    before_ui = ui(page)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("() => typeof window.__snapshot === 'function'", timeout=20000)
    visible = page.is_visible("#btnResume")
    click_js(page, "#btnResume")
    wait_idle(page)
    after_state = snapshot(page)
    after_ui = ui(page)
    same_state = before_state == after_state
    same_screen = (
        before_ui["section"] == after_ui["section"]
        and before_ui["kicker"] == after_ui["kicker"]
        and before_ui["title"] == after_ui["title"]
        and before_ui["options"] == after_ui["options"]
    )
    return {
        "resume_button": visible,
        "year": before_state["year"],
        "card": before_ui["card"]["id"] if before_ui["card"] else None,
        "title": before_ui["title"],
        "same_screen": same_screen,
        "same_state": same_state,
        "after_year": after_state["year"],
        "after_card": after_ui["card"]["id"] if after_ui["card"] else None,
    }


def drive(page, door, seed, shots=None, check_resume=False, max_steps=400):
    audit = {"max_scroll": 0, "violations": [], "views": 0}
    trace = []
    resume = None
    retries = 0
    steps = 0
    saved_shot = set()
    while steps < max_steps:
        state = wait_idle(page)
        view = ui(page)
        record_view(page, audit)
        if state == "end":
            break
        if state == "intro":
            take_shot(page, shots, door, seed, "intro")
            click_js(page, "#btnStart")
        elif state == "alloc":
            take_shot(page, shots, door, seed, "alloc-%d" % view["year"])
            assign_points(page)
            click_js(page, "#btnAlloc")
        elif state == "door":
            take_shot(page, shots, door, seed, "doors")
            click_js(page, "#doorOpts button.opt", door_index(page, door))
        elif state == "card":
            if check_resume and resume is None and view["year"] == 16 and view["bi"] == 2:
                resume = resume_probe(page)
            if "card" not in saved_shot:
                take_shot(page, shots, door, seed, "card")
                saved_shot.add("card")
            if view["title"] == "肥佬":
                retries += 1
            pick = choose(view["title"], len(view["options"]), steps, seed, retries)
            before = stats(page)
            entry = {
                "year": view["year"],
                "card": view["card"]["id"] if view["card"] else None,
                "title": view["title"],
                "option": pick,
                "option_text": view["options"][pick] if view["options"] else "",
            }
            trace.append(entry)
            click_js(page, "#cardOpts button.opt", pick)
            wait_idle(page)
            after = stats(page)
            entry["check"] = after["checks"] > before["checks"]
            entry["win"] = after["wins"] > before["wins"]
            entry["decisions"] = after["decisions"]
        else:
            page.wait_for_function(IDLE_JS, timeout=60000)
            continue
        steps += 1
        wait_idle(page)
    final = stats(page)
    pool = card_pool(page)
    save = save_state(page)
    take_shot(page, shots, door, seed, "report")
    return {
        "door": door,
        "seed": seed,
        "steps": steps,
        "trace": trace,
        "final": final,
        "save": save,
        "resume": resume,
        "audit": audit,
        "pool": pool,
        "cards_seen": sorted({t["card"] for t in trace if t["card"]}),
        "options_seen": sorted({(t["card"], t["option"]) for t in trace if t["card"]}),
    }


def failures(result):
    out = []
    final = result["final"]
    if final["decisions"] < MIN_DECISIONS:
        out.append("decisions %d < %d" % (final["decisions"], MIN_DECISIONS))
    if final["endKind"] != "settle":
        out.append("chapter report not reached (endKind %r)" % final["endKind"])
    if not final["report"] or not final["report"].get("band"):
        out.append("chapter report has no band")
    if result["save"].get("present") is not True:
        out.append("save key career.save.v5 missing")
    elif result["save"].get("v") != 5:
        out.append("save version %r != 5" % result["save"].get("v"))
    resume = result["resume"]
    if not resume:
        out.append("resume probe never reached year 16")
    else:
        if not resume["resume_button"]:
            out.append("resume button hidden after reload")
        if not resume["same_screen"]:
            out.append("reload resumed on a different screen")
        if not resume["same_state"]:
            out.append("reload resumed with a different state")
    if result["audit"]["max_scroll"] > 390:
        out.append("horizontal overflow: scrollWidth %d" % result["audit"]["max_scroll"])
    if result["audit"]["violations"]:
        out.append("tap targets under 44 px: " + ", ".join(result["audit"]["violations"]))
    return out


def report(result, errors):
    final = result["final"]
    rep = final["report"] or {}
    resume = result["resume"] or {}
    print("door          %s · seed %d" % (result["door"], result["seed"]))
    print("decisions     %d (floor %d)" % (final["decisions"], MIN_DECISIONS))
    print("chapter       band %s · %s · score %s · route %s"
          % (rep.get("band", "—"), rep.get("bandName", "—"), rep.get("score", "—"), rep.get("route", "—")))
    print("page errors   %d" % len(errors))
    print("save          career.save.v5 · v%s · %s decisions"
          % (result["save"].get("v", "—"), result["save"].get("decisions", "—")))
    if resume:
        print("resume        y%s card %s · %s after reload"
              % (resume["year"], resume["card"], "identical" if resume["same_state"] and resume["same_screen"] else "different"))
    print("mobile 390    %s · %d target(s) under 44 px over %d screens"
          % ("no horizontal overflow" if result["audit"]["max_scroll"] <= 390 else "overflow %d px" % result["audit"]["max_scroll"],
             len(result["audit"]["violations"]),
             result["audit"]["views"]))


def clean_run(browser, seed, door, path):
    context, page, errors = open_page(browser, career_url(seed, door, path))
    result = drive(page, door, seed, check_resume=False)
    context.close()
    return result, errors


# iOS double-tap zoom is not reproduced here. A button with touch-action:auto
# can also stay at visualViewport.scale === 1, so scale is never a pass/fail
# signal. The stepper lock is the DOM/CSS that fails when the fix is removed.
RESUME_JS = r"""() => {
  const el = document.querySelector('#btnResume');
  if (!el) return {missing: true};
  if (!el.hidden) el.scrollIntoView({block: 'center', inline: 'nearest'});
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  const probe = document.createElement('button');
  probe.className = 'btn ghost';
  probe.type = 'button';
  probe.textContent = 'probe';
  el.parentElement.appendChild(probe);
  const probeDisplay = getComputedStyle(probe).display;
  probe.remove();
  function walk(rules, out) {
    if (!rules) return;
    for (let i = 0; i < rules.length; i++) {
      const rule = rules[i];
      if (rule.cssRules) walk(rule.cssRules, out);
      if (!rule.selectorText || !rule.style) continue;
      const disp = rule.style.getPropertyValue('display');
      const pri = rule.style.getPropertyPriority('display');
      if (disp === 'none' && pri === 'important') out.push(rule.selectorText);
    }
  }
  const authorHidden = [];
  for (const sheet of document.styleSheets) {
    let rules = null;
    try { rules = sheet.cssRules; } catch (e) { continue; }
    const found = [];
    walk(rules, found);
    found.forEach(sel => {
      try { if (el.matches(sel)) authorHidden.push(sel); } catch (e) {}
    });
  }
  let hits = 0;
  let topId = '';
  if (r.width > 0 && r.height > 0) {
    const stack = document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    topId = stack[0] ? (stack[0].id || stack[0].tagName) : '';
    if (stack.some(n => n === el || n.id === 'btnResume')) hits = 1;
  } else {
    const card = document.querySelector('#scIntro .card') || document.body;
    const box = card.getBoundingClientRect();
    const x1 = Math.max(0, box.left);
    const y1 = Math.max(0, box.top);
    const x2 = Math.min(window.innerWidth, box.right);
    const y2 = Math.min(window.innerHeight, box.bottom);
    for (let y = y1 + 1; y < y2; y += 16) {
      for (let x = x1 + 1; x < x2; x += 16) {
        const stack = document.elementsFromPoint(x, y);
        if (stack.some(n => n === el || n.id === 'btnResume')) hits++;
      }
    }
  }
  let stored = null;
  try { stored = localStorage.getItem('career.save.v5'); } catch (e) { stored = 'ERR ' + e; }
  const snap = window.__snapshot();
  return {
    text: (el.textContent || '').trim(),
    hidden: !!el.hidden,
    hiddenAttr: el.hasAttribute('hidden'),
    display: cs.display,
    w: r.width,
    h: r.height,
    rects: el.getClientRects().length,
    offsetW: el.offsetWidth,
    offsetH: el.offsetHeight,
    probeDisplay: probeDisplay,
    authorHidden: authorHidden,
    hits: hits,
    topId: topId,
    stored: stored,
    over: !!snap.over,
    year: snap.year,
    v: snap.v,
    endKind: snap.endKind || null
  };
}"""

TOAST_JS = r"""() => {
  function rect(el) {
    const r = el.getBoundingClientRect();
    return {top: r.top, right: r.right, bottom: r.bottom, left: r.left, width: r.width, height: r.height};
  }
  function overlaps(a, b) {
    if (!a || !b) return false;
    if (a.width <= 0 || a.height <= 0 || b.width <= 0 || b.height <= 0) return false;
    return a.left < b.right - 0.5 && a.right > b.left + 0.5 && a.top < b.bottom - 0.5 && a.bottom > b.top + 0.5;
  }
  function measure() {
    const hud = document.querySelector('header.hud');
    const home = document.querySelector('a.home');
    const stats = document.querySelector('#hStats');
    const box = document.querySelector('#toast');
    const hudR = rect(hud);
    const homeR = rect(home);
    const statsR = rect(stats);
    const boxR = rect(box);
    const toasts = [...box.querySelectorAll('.toast')].map(rect);
    return {
      sticky: getComputedStyle(hud).position,
      home: (home.textContent || '').replace(/\s+/g, ' ').trim(),
      statCount: stats.querySelectorAll('.stat').length,
      hud: hudR,
      homeH: homeR.height,
      statsH: statsR.height,
      box: boxR,
      toasts: toasts,
      coversHud: toasts.some(t => overlaps(t, hudR)) || overlaps(boxR, hudR),
      coversHome: toasts.some(t => overlaps(t, homeR)),
      coversStats: toasts.some(t => overlaps(t, statsR)),
      gap: toasts.length ? Math.min.apply(null, toasts.map(t => t.top - hudR.bottom)) : null,
      scrollY: window.scrollY,
      innerWidth: window.innerWidth,
      hudTop: hudR.top
    };
  }
  show('#scEnd');
  toast('成就 · 第一次完成 +50 AP');
  toast('進度 · 累計局數 +20 AP', 'tier');
  const top = measure();
  document.body.style.minHeight = '2400px';
  window.scrollTo(0, 800);
  const scrolled = measure();
  return {top: top, scrolled: scrolled};
}"""

STEPPER_JS = r"""() => {
  const meta = document.querySelector('meta[name="viewport"]');
  const buttons = [...document.querySelectorAll('#allocList .step button')];
  return {
    viewport: meta ? (meta.getAttribute('content') || '') : '',
    viewportMissing: !meta,
    innerWidth: window.innerWidth,
    onAlloc: document.querySelector('#scAlloc').classList.contains('on'),
    buttons: buttons.map(b => ({
      tag: b.tagName,
      typeAttr: b.getAttribute('type'),
      typeProp: b.type,
      touch: getComputedStyle(b).touchAction,
      label: b.getAttribute('aria-label') || '',
      d: b.getAttribute('data-d')
    }))
  };
}"""

FINISHED_SAVE = {
    "v": 5,
    "over": True,
    "year": 20,
    "endKind": "settle",
    "log": ["完"],
    "beats": [],
}

UNFINISHED_SAVE = {
    "v": 5,
    "over": False,
    "year": 16,
    "bi": 2,
    "endKind": None,
    "log": ["未完"],
    "beats": [],
}


def plant_save(page, payload):
    page.evaluate(
        """raw => {
          localStorage.removeItem('career.save.v5');
          localStorage.removeItem('career.save.v4');
          localStorage.removeItem('career.save.v3');
          if (raw !== null) localStorage.setItem('career.save.v5', raw);
        }""",
        None if payload is None else json.dumps(payload, ensure_ascii=False),
    )
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function(
        "() => typeof window.__snapshot === 'function' && document.querySelector('#btnResume')",
        timeout=20000,
    )


def trial_clickable(page):
    try:
        page.locator("#btnResume").click(trial=True, timeout=1200)
        return True, "actionable"
    except Exception as exc:
        line = str(exc).strip().splitlines()
        return False, (line[0] if line else type(exc).__name__)


def near_zero(value):
    return abs(value) <= 0.5


def check_resume(page, kind, expect_hidden, problems, lines):
    view = page.evaluate(RESUME_JS)
    if view.get("missing"):
        problems.append("resume (%s): #btnResume missing" % kind)
        lines.append("resume %-10s MISSING" % kind)
        return view
    visible = page.locator("#btnResume").is_visible()
    box = page.locator("#btnResume").bounding_box()
    clickable, click_msg = trial_clickable(page)
    rules = view.get("authorHidden") or []
    lines.append(
        "resume %-10s hidden %s · display %s · %.0f×%.0f · rects %d · hits %d · %s · author %s · storage %s · y%s over %s"
        % (
            kind,
            "yes" if view["hidden"] else "no",
            view["display"],
            view["w"],
            view["h"],
            view["rects"],
            view["hits"],
            "clickable" if clickable else "not clickable",
            rules[0] if rules else "none",
            "present" if view["stored"] else "absent",
            view["year"],
            view["over"],
        )
    )
    label_ok = "繼續上一局" in view["text"]
    if not label_ok:
        problems.append("resume (%s): text %r is not 繼續上一局" % (kind, view["text"]))
    if expect_hidden:
        if view["stored"] is None and kind != "no save":
            problems.append("resume (%s): career.save.v5 was not stored" % kind)
        if not view["hidden"] or not view["hiddenAttr"]:
            problems.append("resume (%s): hidden attribute is off" % kind)
        if view["display"] != "none":
            problems.append(
                "resume (%s): computed display %r; .btn{display} won (probe .btn is %r)"
                % (kind, view["display"], view["probeDisplay"])
            )
        if view["probeDisplay"] == "none":
            problems.append("resume (%s): probe .btn display is none, so the opposing .btn{display} rule is not live" % kind)
        if not rules:
            problems.append(
                "resume (%s): no author display:none !important rule matches #btnResume, so .btn{display} can override [hidden]"
                % kind
            )
        if view["rects"] != 0 or not near_zero(view["w"]) or not near_zero(view["h"]):
            problems.append(
                "resume (%s): box %.1f×%.1f with %d client rects; expected 0×0 and no rects"
                % (kind, view["w"], view["h"], view["rects"])
            )
        if view["offsetW"] or view["offsetH"]:
            problems.append("resume (%s): offset %s×%s" % (kind, view["offsetW"], view["offsetH"]))
        if view["hits"]:
            problems.append("resume (%s): hit-test reached #btnResume (%d)" % (kind, view["hits"]))
        if visible or box is not None:
            problems.append("resume (%s): Playwright still treats the button as shown" % kind)
        if clickable:
            problems.append("resume (%s): trial click was actionable (%s)" % (kind, click_msg))
    else:
        if view["hidden"] or view["hiddenAttr"] or view["display"] == "none":
            problems.append("resume (%s): button stayed hidden (display %r)" % (kind, view["display"]))
        if view["rects"] < 1 or view["w"] <= 0 or view["h"] <= 0:
            problems.append("resume (%s): no visible box" % kind)
        if view["hits"] < 1:
            problems.append("resume (%s): center hit %r, not #btnResume" % (kind, view["topId"]))
        if not visible or box is None:
            problems.append("resume (%s): Playwright does not treat the button as shown" % kind)
        if not clickable:
            problems.append("resume (%s): not clickable (%s)" % (kind, click_msg))
    return view


def check_toast_view(label, view, problems):
    if view["innerWidth"] < 380 or view["innerWidth"] > 400:
        problems.append("toast (%s): innerWidth %s, expected about 390" % (label, view["innerWidth"]))
    if view["sticky"] != "sticky":
        problems.append("toast (%s): HUD position is %r, not sticky" % (label, view["sticky"]))
    if "主頁" not in view["home"] or "←" not in view["home"]:
        problems.append("toast (%s): home link text %r" % (label, view["home"]))
    if view["homeH"] <= 0:
        problems.append("toast (%s): 「← 主頁」 has no box" % label)
    if view["statCount"] < 1 or view["statsH"] <= 0:
        problems.append("toast (%s): stats row is empty" % label)
    toasts = view["toasts"]
    if len(toasts) < 1:
        problems.append("toast (%s): end-game #toast has no visible toast" % label)
        return
    for i, item in enumerate(toasts):
        if item["width"] <= 0 or item["height"] <= 0:
            problems.append("toast (%s): toast %d has no box" % (label, i))
    if view["gap"] is None or view["gap"] < -0.5:
        problems.append(
            "toast (%s): toast top overlaps HUD (gap %s, hud bottom %.1f)"
            % (label, view["gap"], view["hud"]["bottom"])
        )
    if view["coversHud"] or view["coversHome"] or view["coversStats"]:
        problems.append(
            "toast (%s): covers hud %s · home %s · stats %s"
            % (label, view["coversHud"], view["coversHome"], view["coversStats"])
        )


def check_steppers(page, problems, lines):
    view = page.evaluate(STEPPER_JS)
    buttons = view["buttons"]
    content = view["viewport"]
    lines.append("viewport      %s" % (content or "MISSING"))
    lines.append(
        "steppers      %d · alloc %s · width %s · touch %s"
        % (
            len(buttons),
            "on" if view["onAlloc"] else "off",
            view["innerWidth"],
            ",".join(sorted({b["touch"] for b in buttons})) or "—",
        )
    )
    lines.append("zoom signal   visualViewport.scale is not asserted; DOM/CSS only")
    if view["viewportMissing"]:
        problems.append("viewport meta missing")
    elif re.search(r"user-scalable\s*=\s*(no|0)\b", content, re.I):
        problems.append("viewport sets user-scalable=no: %r" % content)
    if not view["onAlloc"]:
        problems.append("allocation screen did not open")
    minus = [b for b in buttons if b["d"] == "-1"]
    plus = [b for b in buttons if b["d"] == "1"]
    if len(minus) != 6 or len(plus) != 6 or len(buttons) != 12:
        problems.append("steppers: expected 6 + and 6 −, got %d buttons (%d −, %d +)" % (len(buttons), len(minus), len(plus)))
    for b in buttons:
        where = "data-d=%s label=%s" % (b["d"], b["label"])
        if b["tag"] != "BUTTON":
            problems.append("stepper %s tag %s" % (where, b["tag"]))
        if b["typeAttr"] != "button" or b["typeProp"] != "button":
            problems.append("stepper %s type attr %r prop %r" % (where, b["typeAttr"], b["typeProp"]))
        if b["touch"] != "manipulation":
            problems.append("stepper %s touch-action %r, expected manipulation" % (where, b["touch"]))
        expect = "減少" if b["d"] == "-1" else ("增加" if b["d"] == "1" else None)
        if expect and b["label"] != expect:
            problems.append("stepper %s aria-label %r" % (where, b["label"]))


def run_quirks(browser, seed, door, path):
    problems = []
    lines = ["quirks        resume hidden, end toast below HUD, stepper touch-action"]
    url = career_url(seed, door, path)

    context, page, errors = open_page(browser, url)
    try:
        plant_save(page, None)
        none_view = check_resume(page, "no save", True, problems, lines)
        if none_view and none_view.get("stored"):
            problems.append("resume (no save): career.save.v5 already present: %r" % none_view["stored"][:80])
        plant_save(page, FINISHED_SAVE)
        done_view = check_resume(page, "finished", True, problems, lines)
        if done_view and not done_view.get("missing"):
            if not done_view["stored"] or done_view["v"] != 5 or not done_view["over"] or done_view["year"] != 20:
                problems.append(
                    "resume (finished): save did not load (v %s year %s over %s)"
                    % (done_view.get("v"), done_view.get("year"), done_view.get("over"))
                )
        plant_save(page, UNFINISHED_SAVE)
        open_view = check_resume(page, "unfinished", False, problems, lines)
        if open_view and not open_view.get("missing"):
            if not open_view["stored"] or open_view["v"] != 5 or open_view["over"] or open_view["year"] != 16:
                problems.append(
                    "resume (unfinished): save did not load (v %s year %s over %s)"
                    % (open_view.get("v"), open_view.get("year"), open_view.get("over"))
                )
        if errors:
            problems.extend(["quirk pageerror: " + e for e in errors])
    finally:
        context.close()

    context, page, errors = open_page(browser, url)
    try:
        measured = page.evaluate(TOAST_JS)
        for label, view in (("scroll0", measured["top"]), ("scrolled", measured["scrolled"])):
            gap = view["gap"]
            lines.append(
                "toast %-8s width %s · gap %s · hud %.0fpx top %.1f · sticky %s · home %s · stats %d · toasts %d · scrollY %.0f"
                % (
                    label,
                    view["innerWidth"],
                    "—" if gap is None else "%.1f" % gap,
                    view["hud"]["height"],
                    view["hudTop"],
                    view["sticky"],
                    view["home"],
                    view["statCount"],
                    len(view["toasts"]),
                    view["scrollY"],
                )
            )
            check_toast_view(label, view, problems)
        if measured["scrolled"]["scrollY"] < 700:
            problems.append("toast (scrolled): page did not scroll (scrollY %s)" % measured["scrolled"]["scrollY"])
        if abs(measured["scrolled"]["hudTop"]) > 1:
            problems.append("toast (scrolled): sticky HUD top is %.1f" % measured["scrolled"]["hudTop"])
        if errors:
            problems.extend(["toast pageerror: " + e for e in errors])
    finally:
        context.close()

    context, page, errors = open_page(browser, url)
    try:
        click_js(page, "#btnStart")
        page.wait_for_selector("#scAlloc.on #allocList .step button", timeout=20000)
        check_steppers(page, problems, lines)
        if errors:
            problems.extend(["stepper pageerror: " + e for e in errors])
    finally:
        context.close()

    return problems, lines


def main():
    ap = argparse.ArgumentParser(description="Drive one seeded career run and assert its behaviour.")
    ap.add_argument("--door", choices=DOORS, default="f4")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--shots", help="directory for screenshots")
    ap.add_argument("--file", help="alternate career.html path")
    ap.add_argument("--twice", action="store_true", help="also prove determinism and seed spread with clean runs")
    args = ap.parse_args()

    with sync_playwright() as p:
        browser = launch(p)
        context, page, errors = open_page(browser, career_url(args.seed, args.door, args.file))
        result = drive(page, args.door, args.seed, shots=args.shots, check_resume=True)
        result["errors"] = list(errors)
        context.close()
        problems = failures(result)
        if errors:
            problems += ["pageerror: " + e for e in errors]
        report(result, errors)
        q_problems, q_lines = run_quirks(browser, args.seed, args.door, args.file)
        for line in q_lines:
            print(line)
        problems.extend(q_problems)
        if args.twice:
            first, err_a = clean_run(browser, args.seed, args.door, args.file)
            second, err_b = clean_run(browser, args.seed, args.door, args.file)
            other, err_c = clean_run(browser, args.seed + 1, args.door, args.file)
            trace_equal = [
                (t["card"], t["option"], t["check"], t["win"]) for t in first["trace"]
            ] == [
                (t["card"], t["option"], t["check"], t["win"]) for t in second["trace"]
            ]
            report_equal = (
                (first["final"]["report"] or {}).get("score") == (second["final"]["report"] or {}).get("score")
                and (first["final"]["report"] or {}).get("band") == (second["final"]["report"] or {}).get("band")
                and first["final"]["checks"] == second["final"]["checks"]
                and first["final"]["wins"] == second["final"]["wins"]
            )
            spread = set(first["cards_seen"]) != set(other["cards_seen"])
            print("determinism   same seed: trace %s · report %s"
                  % ("identical" if trace_equal else "different",
                     "identical" if report_equal else "different"))
            print("seed spread   seed %d vs %d: %s"
                  % (args.seed, args.seed + 1,
                     "different card sets" if spread else "same card set"))
            if not trace_equal:
                problems.append("same seed produced a different decision trace")
            if not report_equal:
                problems.append("same seed produced a different report")
            if not spread:
                problems.append("seed %d and %d drew the same card set" % (args.seed, args.seed + 1))
            if err_a or err_b or err_c:
                problems.append("pageerror during determinism runs")
        browser.close()

    if problems:
        print("\nFAIL (%d)" % len(problems))
        for item in problems:
            print("  - " + item)
        sys.exit(1)
    print("\nPASS — full run, chapter report, save/resume and 390 px layout all hold; resume hidden, end toast, and stepper zoom locks hold.")


if __name__ == "__main__":
    main()
