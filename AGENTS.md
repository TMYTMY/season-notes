# Career Notes

After a change, run:

```bash
python3 tools/card_audit.py --file career.html
python3 tools/run_fixtures.py
python3 tools/race_engine_test.py
python3 tools/play_test.py --door f4 --seed 11
```

Those are the `card-audit` workflow steps. `play_test.py` checks save v5, resume, 26+ decisions, no pageerror, and 390 px targets, plus the quirk locks in that file. A new quirk needs an assertion there that fails without the fix. Do not patch the UI only.

## Locks

- Save key stays `career.save.v5`.
- Yearly time-point quota is hardcoded at 10. Leftover points do not carry into the next year.
- Visual direction A (Pit-wall editorial) stays unchanged.

## Repo map

Static site — no build step, no external requests (works offline; no webfonts, no CDN, no image files).

| Path | What it is |
|---|---|
| `index.html` | 門 / landing (Career Notes — 車手生涯) |
| `career.html` | Career Notes game (main playable page, save `career.save.v5`) |
| `career-cards.js`, `career-meta.js`, `career-px.js` | card data, meta tables, play/rules engine |
| `season-notes.html` | Season Notes page (AURORA JUNIOR) |
| `grand-prix.html`, `race-timing.html`, `race-track.html`, `team-strategy.html` | race weekend / timing / track / strategy views |
| `design/STYLES.md`, `design/tokens-game.css`, `design/tokens-poster.css` | style rules + tokens (game vs poster roles) |
| `design/style-a…f.html` + `.json`, `compare.html` | style candidates (locked: A) |
| `tools/card_audit.py` | card data audit on an HTML file |
| `tools/play_test.py` | Playwright playthrough: 26+ decisions, chapter report, zero pageerror, save v5 + resume, 390 px targets |
| `tools/race_engine_test.py`, `tools/run_fixtures.py` | race engine tests + fixture runner |
| `tools/balance.py` | N seeds × routes balance stats (attributes, bands, win rate, card coverage) |
| `tools/style_audit.py`, `style_compare.py`, `style_tokens.py`, `vehicle_scale.py`, `scene_scale.json` | style/scale checks |
| `DESIGN-HANDOFF.md` | design handoff (screens, hard limits) |
| `.scratch/` | local design drafts (gitignored, not published) |

Where to look: card text → `career-cards.js`; quirk locks → `tools/play_test.py`; design tokens → `design/tokens-*.css`.
