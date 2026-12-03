#!/usr/bin/env python3
"""Build design/compare.html: the three style specimens side by side at 390 px.

Run after each style page exists:
  python3 tools/style_compare.py            # writes design/compare.html
Each design/style-<key>.html must be self-contained and render at 390 px with no
horizontal overflow; this script only frames them, it does not validate them.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "design" / "compare.html"

CARD = """      <section class="phone">
        <header><b>{label}</b><span>{tagline}</span></header>
        <div class="frame"><iframe src="{src}" title="{label}" loading="lazy"></iframe></div>
      </section>"""

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Style candidates — 三個方向</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#0b0b0c;color:#e9e6df;font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC",sans-serif}}
.wrap{{max-width:1320px;margin:0 auto;padding:28px 20px 60px}}
h1{{font-size:20px;letter-spacing:.02em;margin:0 0 6px}}
p.lede{{color:#9a958c;margin:0 0 26px;max-width:70ch}}
.row{{display:flex;gap:22px;flex-wrap:wrap;align-items:flex-start}}
.phone{{flex:1 1 380px;max-width:400px}}
.phone header{{display:flex;align-items:baseline;gap:10px;padding:0 2px 8px;border-bottom:1px solid #2a2a2c;margin-bottom:10px}}
.phone header b{{font-size:14px;letter-spacing:.12em;text-transform:uppercase}}
.phone header span{{color:#9a958c;font-size:12px}}
.frame{{position:relative;height:1500px;border:1px solid #2a2a2c;border-radius:14px;overflow:hidden;background:#000}}
iframe{{width:390px;height:1500px;border:0;display:block;transform-origin:top left}}
@media (max-width:900px){{
  .frame{{height:1125px}} iframe{{transform:scale(.75)}}
}}
footer{{margin-top:34px;color:#7d786f;font-size:12px;line-height:1.9;border-top:1px solid #2a2a2c;padding-top:14px}}
code{{color:#cfc7b8}}
</style>
</head>
<body>
<div class="wrap">
  <h1>三個風格方向 — 同一段內容，三種系統</h1>
  <p class="lede">每格都係 390px 實尺、整頁展開、單檔可離線開。內容相同（HUD、像素舞台、決策卡、報告卡），只有顏色、字體、間距與構圖規則不同。選一個之後，只改 <code>design/tokens.css</code> 就套用到全站。</p>
  <div class="row">
{cards}
  </div>
  <footer>
    技術約束：390px 無橫向溢出 · 可點區域 ≥44px · 單檔離線 · 像素場景 canvas 程序生成。<br>
    來源檔：{links}
  </footer>
</div>
</body>
</html>
"""


def find_styles():
    found = []
    for path in sorted((ROOT / "design").glob("style-*.html")):
        key = path.stem.replace("style-", "")
        meta = {}
        meta_path = ROOT / "design" / ("style-%s.json" % key)
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        label = meta.get("name") or key.upper()
        tagline = meta.get("tagline") or ""
        found.append((key, label, tagline, path.name))
    return found


def main():
    styles = find_styles()
    if not styles:
        raise SystemExit("no design/style-*.html yet")
    cards = "\n".join(
        CARD.format(label=html.escape(label), tagline=html.escape(tagline), src=src)
        for _key, label, tagline, src in styles
    )
    links = " · ".join("<code>design/%s</code>" % src for _k, _l, _t, src in styles)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(TEMPLATE.format(cards=cards, links=links), encoding="utf-8")
    print("wrote %s with %d style(s): %s" % (OUT, len(styles), ", ".join(s[0] for s in styles)))


if __name__ == "__main__":
    main()
