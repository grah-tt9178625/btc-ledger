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
- **Buy:** the asset's fast EMA at least 0.15% above its slow EMA,
  that gap the best of the three assets (ties go to the earliest asset
  in ETH, SOL, RAY order), no open position in that asset, no pending
  buy, and the 8-bar cooldown after a sell has passed. Size: 50% of
  total holdings.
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
- No fitting to the practice window. The parameters (EMA 12/26, 0.15%
  gap, 4% trailing stop, 6% take profit, 8-bar cooldown, 50% buys)
  were chosen a priori, not tuned to the data.

## Honest numbers (measured, not promised)

Local replay (`test_bot.py`, exact-integer mirror of the documented
rules) and the kit's own `grade-local` agree exactly on the practice
window:

- **Practice (real kit data, Dec 1–4, 2026):** final 1.047763 BTC
  (+4.78%), score **1.020423**, worst drawdown 2.61%, 16 trades
  (9 buys / 7 sells), 0 rejections, 0 malformed. The official
  `grade-local` (process driver, Python 3.13.18) reproduced it
  exactly: score_pbtc 1020423389072, result_sha256
  b797bd224b48e563dd7b613c54639dca571ba04565c215f56c1c6c350521b268,
  L1 reproduced true.
- **Mixed (synthetic):** final 1.153033 (+15.30%), score 1.089795,
  drawdown 5.48%, 37 trades.
- **Choppy (synthetic):** final 0.985152 (−1.49%), score 0.888492,
  drawdown 9.81%, 44 trades. This is the weak point: in a trendless
  market the bot churns (44 round trips) and the drawdown eats the
  score. A no-cross-down-exit variant was tried and rejected: it
  scored higher on mixed (1.152) but lower on practice (1.007),
  choppy (0.876) and downtrend (0.940).
- **Downtrend (synthetic):** final 0.978070 (−2.19%), score 0.956223,
  drawdown 2.23%, only 3 trades. Capital preservation works:
  buy-and-hold loses 53–59% in the same window, while the bot stays
  almost flat by staying mostly in BTC.

The practice score sits **above** the 1.0 BTC a never-trading hold
scores, because the bot traded 16 times and kept most of the rally.
It still ranks only by its score: the final window (Dec 11–14) does
not exist yet and may be choppy, falling, or rising.

## Risks

- The final window (Dec 11–14) does not exist yet; the practice
  numbers say nothing about it. A choppy final window means churn
  and fees; a falling one means the bot sits mostly in BTC.
- Loosening the buy filter or the take-profit would trade more of a
  rally, at the cost of more churn and drawdown in choppy markets.
  That tuning is untested and was deliberately not attempted.
- No income is guaranteed.
