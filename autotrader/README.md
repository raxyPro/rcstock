# rcstock / autotrader

## trade15.py - 15m range breakout alerts (ICICI Breeze)

```bat
libs\login.bat ic-rax                              :: once a day
python trade15.py ICICIBANK 6                      :: one symbol, last 6 months
python trade15.py ICICIBANK,RELIANCE,TCS 3         :: several symbols
python trade15.py ICICIBANK=ICIBAN 6               :: force the ICICI code if the lookup fails
python trade15.py ICICIBANK 6 --band 4 --minbars 40 --pivot 10 --fail 10
```

Rules (15m bars built from Breeze 5m candles):
1. **Marked high** - bar whose high is the highest of `--pivot` (10) bars on each side; known 10 bars later (no look-ahead).
2. **In range** - no 15m close above the high and no close more than `--band` (4%) below it (deeper close forgets the high).
3. **Alert** - first 15m close above the top marked high after at least `--minbars` (40) bars in range. Lower highs inside the range are crossed silently.

Report (`output\trade15_<time>.html`, opens in the browser): alert list with previous high, bars in range,
range low, move after 1 / 3 / 5 days, max gain / drop to day 5, FAILED if a close goes back below the high
within `--fail` (10) bars; highs still being watched; a 15m chart per symbol with the high lines and alert arrows.

- One extra month is downloaded before the period so older highs are known.
- 5m data is cached in `cache\<SYMBOL>_5m.csv`; reruns download only new days (`--no-cache` to refresh).
- `--fake` runs on synthetic data (no Breeze session needed); `--no-browser` skips opening the report.

## Change log
- 2026-11-07 trade15.py created.
