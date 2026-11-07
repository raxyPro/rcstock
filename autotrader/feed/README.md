# rcstock / autotrader / feed – live candle engine

Runs in the background during market hours. It takes live ticks from the brokers' WebSocket feeds and builds
**1, 5, 15, 30 and 60-minute candles** for **NIFTY, BANKNIFTY and the NIFTY 50 stocks** in MySQL `rcstock`
(table `candle_intraday`).

## Setup (once)

```bat
pip install websocket-client mysql-connector-python dhanhq kiteconnect pandas
cd C:\Users\Hp\Dropbox\AppDev\rcstock\autotrader\feed
feed.bat init-db          :: creates candle_intraday + feed_status in rcstock
feed.bat tasks            :: Windows scheduled tasks (see below)
```

DB login is taken from `autotrader\.env`, else `market\.env` (DB_HOST, DB_USER, DB_PASS, DB_NAME).
Broker keys and sessions come from `libs` (`broker.config`, `libs\.env`, `broker_session.json`).

## Daily use

| When | What | How |
|---|---|---|
| once, then only if it lapses | Dhan token (24 h) | `libs\login.bat dhan-rax` |
| automatic 08:30 + 20:30 | renew Dhan token for another 24 h | task `rcstock\FeedRenewAM/PM` → `feed.bat renew` |
| each morning (optional) | Zerodha backup feed | `libs\login.bat zerodha-rax` |
| automatic Mon–Fri 09:00 | engine | task `rcstock\FeedEngine` → `feed.bat run` |
| any time | check | `feed.bat status` |

The PC must be on (and the user logged in) for the scheduled tasks. If the Dhan token lapses (PC off more
than a day), log in again with `libs\login.bat dhan-rax`.

## How it works

- **Feeds**: Dhan Live Market Feed (Quote packets) is primary, Zerodha Kite Ticker (full mode) is backup.
  Both connect at 09:14; each builds its own 1-minute bars. Bars are written from the active feed.
  A feed with no tick for 30 s is dropped and the other takes over without a gap. Dhan is used again
  after it has been healthy for 2 minutes. Either feed can run alone (`--no-zerodha` / `--no-dhan`).
- **1-minute bar**: open/high/low/close of trade prices by **exchange trade time**; closed 3 s after the
  minute ends. Volume = change in the day's cumulative volume during the minute (indices: 0).
- **5/15/30/60-minute bars**: built from the stored 1-minute bars, aligned to 09:15
  (60 m: 09:15, 10:15 … 14:15, then 15:15–15:30). `complete = 0` while a bar is still building.
- **Late start / restart**: today's missing minutes are loaded from the history API first
  (Dhan, else Zerodha); the first partial live minute is re-fetched 3 minutes later.
- **Outage** (no feed at all): when a feed returns, the missed minutes are re-fetched from history.
- **15:30**: last bars closed, feeds stopped, then **reconcile**: every 1-minute bar is compared with the
  broker's 1-minute history; differences are replaced and all timeframes rebuilt (counts in the log).
- **Holiday**: no ticks by 09:45 → status `holiday`, engine exits. Weekends: exits at once.
- **Token**: the engine also renews the Dhan token when less than 12 h is left.
- Logs: `feed\logs\feed_YYYYMMDD.log`. Status row: table `feed_status` (updated every 15 s).

## Commands

```bat
feed.bat run [--symbols NIFTY,RELIANCE] [--no-zerodha] [--no-dhan] [--no-reconcile]
feed.bat status [--date 2026-11-09]
feed.bat backfill [--date 2026-11-06]     :: a past day from history (all timeframes)
feed.bat reconcile [--date 2026-11-06]
feed.bat renew                            :: Dhan token +24 h
feed.bat run --fake --force --speed 300 --start 09:10 --fake-down 10:00-10:05   :: simulated day (test)
```

## Reading the candles

```sql
SELECT dt, open, high, low, close, volume FROM candle_intraday
WHERE symbol = 'ICICIBANK' AND tf = 15 AND dt >= CURDATE() ORDER BY dt;
```

## Change log
- 2026-11-07 created: Dhan + Zerodha WebSocket feeds, 1/5/15/30/60 m candles, history backfill / repair /
  reconcile, Dhan token renew, Windows scheduled tasks. Tested on simulated days (not yet on a live session).
