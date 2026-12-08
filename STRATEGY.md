# BTC Ledger — Strategy

## The idea in one paragraph

A trend-following bot over ETH, SOL and RAY quoted in BTC. It never
tries to predict a price level. It rides a trend while the fast EMA
(12 bars) sits above the slow EMA (26 bars), and it gets out when the
trend breaks, the position pays, or the position bleeds. Everything is
sized from the bot's own books: it tracks its own BTC balance, its own
positions and its own pending orders, because the harness never tells
it a balance.

## Signals

- **Warm-up:** 26 bars of closes per asset before any trade. No signal
  is trusted before the slow EMA exists.
- **Buy:** the asset's fast EMA at least 1.0% above its slow EMA,
  **and that gap still rising bar-on-bar**, that gap the best of the
  three assets (ties go to the earliest asset in ETH, SOL, RAY order),
  no open position in that asset, no pending buy, and the cooldown
  after a sell has passed (8 bars after a winning exit, **32 bars
  after a losing exit**). Size: 50% of total holdings.
- **Sell (close the whole position):** the close falls 4% below the
  peak since entry (trailing stop), or rises 6% above the entry (take
  profit), or the fast EMA crosses back below the slow EMA. The sell
  size is the position's share of total holdings, rounded up, clamped
  to 20–100%.

## Fill and bookkeeping

- Fills happen at the **next** candle's open with a 0.3% fee, so a
  decision is only a pending order until the asset's next line arrives
  at exactly t + 15 minutes. The bot applies the fill then, at that
  line's open. A line arriving later than expected means the pending
  order was rejected (no candle), so it is dropped.
- A buy is only placed when its spend fits the BTC balance minus
  buys already waiting to fill, so the bot never over-commits.
- A position that has shrunk under 20% of holdings can always be
  closed: a sell asking for more than the position holds sells the
  whole position.
- Unrecognised lines (anything that is not a v1 line for ETH, SOL or
  RAY) are answered with one hold each, staying in lockstep.

## What it does not do

- No leverage, no shorting, no cross-asset hedging.
- No randomness, no wall clock, no network. The same lines always
  give the same answers; the entry runs twice and must agree.
- No fitting to the practice window for the original parameters
  (EMA 12/26, 4% trailing stop, 6% take profit, 50% buys). The 1.0%
  gap, the rising-gap filter and the 32-bar loss cooldown **were**
  chosen by tuning on the practice and choppy windows (see the
  tuning report): the practice margin is thin (+0.0023, decided by
  3 trades), so the improvement is broad-based (9 of 10 windows
  better) rather than a single-window fit — but no tuning can promise
  anything about the final window.

## Honest numbers (measured, not promised)

Local replay (`test_bot.py`, exact-integer mirror of the documented
rules) and the kit's own `grade-local` agree exactly on the practice
window. Tuned version (this file's parameters):

- **Practice (real kit data, Dec 1–4, 2026):** final 1.035197 BTC
  (+3.52%), score **1.022678**, worst drawdown 1.21%, 3 trades
  (2 buys / 1 sell), 0 rejections, 0 malformed. The official
  `grade-local` (process driver, Python 3.13.18) reproduced it
  exactly: score_pbtc 1022677517470, result_sha256
  a8c5d01af8e11259647439d7df99199e421790030616da17065e2877ad5b7d7e,
  L1 reproduced true. Submitted version was 1.020423 (+0.0023).
- **Mixed (synthetic):** final 1.150884 (+15.09%), score 1.110485,
  drawdown 3.51%, 24 trades.
- **Choppy (synthetic):** final 1.021524 (+2.15%), score 0.983118,
  drawdown 3.76%, 16 trades. Improved from 0.888492 but still under
  1.0: the synthetic choppy window is zero-drift pure noise, and
  chasing the last 0.017 would be overfitting to noise.
- **Downtrend (synthetic):** final 1.000000, score 1.000000,
  drawdown 0.00%, 0 trades — the bot sits out entirely.

The practice score sits **above** the 1.0 BTC a never-trading hold
scores. It still ranks only by its score: the final window (Dec 11–14) does
not exist yet and may be choppy, falling, or rising.

## Risks

- The final window (Dec 11–14) does not exist yet; the practice
  numbers say nothing about it. A choppy final window means churn
  and fees; a falling one means the bot sits mostly in BTC.
- Loosening the buy filter or the take-profit would trade more of a
  rally, at the cost of more churn and drawdown in choppy markets.
  That tuning is untested and was deliberately not attempted.
- No income is guaranteed.
