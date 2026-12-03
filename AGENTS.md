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
