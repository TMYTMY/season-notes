#!/usr/bin/env python3
"""Audit a style specimen page against the design/STYLES.md hard rules.

    python3 tools/style_audit.py design/style-a.html
    python3 tools/style_audit.py --all
    python3 tools/style_audit.py --all --json

Checks, at 390x844 with device scale 2:
  1. document.documentElement.scrollWidth === 390 (no horizontal overflow)
  2. no pageerror
  3. zero http(s) resource requests (single-file offline)
  4. canvas painted, and clientWidth / canvas.width is an integer >= 2
  5. every clickable element >= 44 px tall
  6. computed text contrast >= 4.5:1 (>= 3:1 for large text), against the
     composited ancestor background; handles rgb()/rgba()/color(srgb ...)

Exit code 1 when any check fails. Needs playwright plus PLAYWRIGHT_CHROME_PATH
(the bundled Chrome), same as tools/play_test.py.
"""
import argparse
import glob
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WIDTH = 390
CHROME = os.environ.get("PLAYWRIGHT_CHROME_PATH")

AUDIT_JS = r"""() => {
  const parse = c => {
    let m = c.match(/rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(',').map(Number); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; }
    m = c.match(/color\(srgb\s+([^)]+)\)/);
    if (m) { const p = m[1].split(/[\/\s]+/).filter(Boolean).map(Number); return {r:p[0]*255,g:p[1]*255,b:p[2]*255,a:p.length>3?p[3]:1}; }
    return null;
  };
  const lum = c => { const f = v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4); };
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const over = (t,b) => ({r:t.r*t.a+b.r*(1-t.a), g:t.g*t.a+b.g*(1-t.a), b:t.b*t.a+b.b*(1-t.a), a:1});
  const cr = (a,b) => { const l1=lum(a), l2=lum(b); return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05); };

  const bodyBg = parse(getComputedStyle(document.body).backgroundColor) || {r:255,g:255,b:255,a:1};
  const fails = [];
  let min = 99, minEl = '';
  document.querySelectorAll('body *').forEach(el => {
    if (el.children.length) return;
    const t = (el.textContent || '').trim(); if (!t) return;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') return;
    const fg = parse(cs.color); if (!fg) return;
    let bg = {r:bodyBg.r, g:bodyBg.g, b:bodyBg.b, a:1};
    const chain = []; let n = el;
    while (n && n !== document.documentElement) { const c = parse(getComputedStyle(n).backgroundColor); if (c && c.a > 0) chain.push(c); n = n.parentElement; }
    chain.reverse().forEach(c => { bg = over(c, bg); });
    const ratio = cr(over(fg, bg), bg);
    const px = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight) >= 600;
    const need = (px >= 24 || (px >= 18.66 && bold)) ? 3 : 4.5;
    if (ratio < min) { min = ratio; minEl = t.slice(0, 16); }
    if (ratio < need) fails.push({t: t.slice(0, 20), ratio: +ratio.toFixed(2), need, px});
  });

  const taps = [...document.querySelectorAll('button,a,[role=button]')]
    .map(e => { const r = e.getBoundingClientRect(); return {t: (e.innerText || '').trim().slice(0, 14), h: Math.round(r.height)}; })
    .filter(x => x.h > 0);
  const small = taps.filter(x => x.h < 44);

  const cv = document.querySelector('canvas');
  let painted = false, scale = null;
  if (cv) {
    const c = cv.getContext('2d');
    const d = c.getImageData(0, 0, cv.width, cv.height).data;
    let n = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 60) n++;
    painted = n > 200;
    scale = cv.getBoundingClientRect().width / cv.width;
  }

  const ext = performance.getEntriesByType('resource').filter(r => r.name.startsWith('http')).map(r => r.name);
  const fs = [...document.querySelectorAll('body *')].map(e => parseFloat(getComputedStyle(e).fontSize)).filter(x => x > 0);

  return {
    scrollWidth: document.documentElement.scrollWidth,
    pageHeight: document.body.scrollHeight,
    minContrast: +min.toFixed(2), minContrastEl: minEl,
    contrastFails: fails.slice(0, 10), contrastFailCount: fails.length,
    taps: taps.length, smallTaps: small,
    canvas: cv ? {w: cv.width, h: cv.height, scale: scale, painted} : null,
    externalRequests: ext,
    minFont: fs.length ? Math.min(...fs) : null,
    maxFont: fs.length ? Math.max(...fs) : null,
  };
}"""


def audit(page, url):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url, wait_until="load")
    page.wait_for_timeout(900)
    res = page.evaluate(AUDIT_JS)
    problems = []
    if res["scrollWidth"] != DEFAULT_WIDTH:
        problems.append("horizontal overflow: scrollWidth %s" % res["scrollWidth"])
    if errors:
        problems.append("pageerror: %s" % errors[0][:120])
    if res["externalRequests"]:
        problems.append("%d external request(s): %s" % (len(res["externalRequests"]), res["externalRequests"][0][:60]))
    cv = res["canvas"]
    if not cv:
        problems.append("no canvas stage")
    else:
        if not cv["painted"]:
            problems.append("canvas not painted (career-px.js missing?)")
        if cv["scale"] is None or abs(cv["scale"] - round(cv["scale"])) > 0.01 or cv["scale"] < 2:
            problems.append("stage scale %s is not an integer >= 2" % (round(cv["scale"], 3) if cv["scale"] else cv["scale"]))
    if res["smallTaps"]:
        problems.append("%d tap target(s) under 44px: %s" % (len(res["smallTaps"]), res["smallTaps"][0]["t"]))
    if res["contrastFailCount"]:
        worst = res["contrastFails"][0]
        problems.append("%d text contrast failure(s), worst %.2f:1 (%s)"
                        % (res["contrastFailCount"], worst["ratio"], worst["t"]))
    res["problems"] = problems
    res["ok"] = not problems
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", help="specimen page(s)")
    ap.add_argument("--all", action="store_true", help="every design/style-*.html")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    targets = args.files
    if args.all or not targets:
        targets = sorted(glob.glob(str(ROOT / "design" / "style-*.html")))
    if not targets:
        sys.exit("no specimen pages found")

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": DEFAULT_WIDTH, "height": 844})
        results = {}
        for rel in targets:
            path = Path(rel)
            if not path.is_absolute():
                path = (ROOT / rel) if (ROOT / rel).exists() else Path(rel)
            url = "file://%s" % path.resolve()
            results[path.name] = audit(page, url)
        browser.close()

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for name, r in results.items():
            print("%-16s %s  contrast %.2f:1  stage %sx  page %dpx  fonts %s–%s"
                  % (name, "PASS" if r["ok"] else "FAIL", r["minContrast"],
                     ("%g" % r["canvas"]["scale"]) if r["canvas"] else "-",
                     r["pageHeight"], r["minFont"], r["maxFont"]))
            for prob in r["problems"]:
                print("   - %s" % prob)
    sys.exit(0 if all(r["ok"] for r in results.values()) else 1)


if __name__ == "__main__":
    main()
