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

## Honest numbers (practice window, Dec 1–4, 2026, real kit data)

Measured with the local replay in `test_bot.py` (the kit's own
`grade-local` was also run — see the repo's submission notes):

- Practice window: final 1.022041 BTC (+2.20%), score **0.998019**,
  worst drawdown 2.35%, 9 trades, 0 rejections, 0 malformed.
- That score sits **just below the 1.0 BTC a never-trading hold
  scores** — on a rising window the conservative bot sat out most of
  the rally and its 2.35% drawdown cost more score than its +2.2%
  final gained. It still ranks above a hold entry, because an entry
  needs at least one filled trade to take a prize, and a hold entry
  takes none.
- Synthetic windows: mixed +9.48% (score 1.044, 31 trades), choppy
  +4.24% (score 0.981, 28 trades), downtrend −2.38% (score 0.953,
  only 3 trades — capital preservation works: buy-and-hold loses
  53–59% in the same window).

## Risks

- The final window (Dec 11–14) does not exist yet; the practice
  numbers say nothing about it. A choppy final window means churn
  and fees; a falling one means the bot sits mostly in BTC.
- Loosening the buy filter or the take-profit would trade more of a
  rally, at the cost of more churn and drawdown in choppy markets.
  That tuning is untested and was deliberately not attempted.
- No income is guaranteed.
