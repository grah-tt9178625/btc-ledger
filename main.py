#!/usr/bin/env python3
"""BTC Ledger bot for make.fun (agent-fun/btc-ledger/v1) — tuned version.

Trend-following bot over ETH, SOL and RAY quoted in BTC. It reads one
JSON line per 15-minute candle per asset on stdin and answers each with
exactly one decision: {"action":"hold"} or {"action":"buy"|"sell",
"pct":N}. No network, no randomness, deterministic: the same lines
always give the same answers.

Tuned strategy (measured on the local exact-integer replay; see
tuning/SPEC.md): per asset, a fast 12-bar EMA against a slow 26-bar
EMA on closes. A buy needs the fast EMA at least 1.0% above the slow
one, the gap still rising bar-on-bar, the asset's gap the best of the
three, no open position, no pending buy, and the cooldown after a sell
to have passed (8 bars after a winning exit, 32 after a losing one);
it buys 50% of total holdings. A position is closed when the close
falls 4% below its peak since entry (trailing stop), rises 6% above
its entry (take profit), or the fast EMA crosses back below the slow
one. Fills happen at the next candle's open with a 0.3% fee, so the
bot tracks its own pending orders and its own BTC balance, and sizes
every order from its own estimate of total holdings.
"""

import json
import sys

ASSETS = ("ETH", "SOL", "RAY")
FAST_LEN = 12
SLOW_LEN = 26
WARMUP_BARS = 26
GAP_MIN = 0.010
BUY_PCT = 50
COOLDOWN_BARS = 8
LOSS_COOLDOWN_BARS = 32
TRAIL_STOP = 0.04
TAKE_PROFIT = 0.06
PBTC = 10 ** 12
START_PBTC = PBTC
FEE_KEEP = 9970  # 0.3% fee: keep 9970/10000
STEP_MS = 900_000


def after_fee(amount):
    return amount * FEE_KEEP // 10000


class Asset:
    """Per-asset state: signal, position, and pending orders."""

    __slots__ = ("fast", "slow", "bars", "gap", "prev_gap", "qty",
                 "entry", "peak", "pending", "cool_until", "latest",
                 "last_t")

    def __init__(self):
        self.fast = None
        self.slow = None
        self.bars = 0
        self.gap = None
        self.prev_gap = None
        self.qty = 0
        self.entry = 0
        self.peak = 0
        self.pending = []  # (side, amount): buy spend pBTC, or sell qty
        self.cool_until = -1
        self.latest = 0
        self.last_t = None

    def note_close(self, close):
        if self.fast is None:
            self.fast = float(close)
            self.slow = float(close)
        else:
            self.fast += (close - self.fast) * 2.0 / (FAST_LEN + 1)
            self.slow += (close - self.slow) * 2.0 / (SLOW_LEN + 1)
        self.bars += 1
        self.latest = close
        if self.bars >= SLOW_LEN and self.slow > 0:
            self.prev_gap = self.gap
            self.gap = (self.fast - self.slow) / self.slow
        if self.qty > 0 and close > self.peak:
            self.peak = close


class Bot:
    """Tracks balance, positions and pending orders; answers each line."""

    def __init__(self):
        self.assets = {a: Asset() for a in ASSETS}
        self.balance = START_PBTC

    def holdings(self):
        total = self.balance
        for a in ASSETS:
            st = self.assets[a]
            if st.qty > 0:
                total += st.qty * st.latest // PBTC
        return total

    def pending_buys(self):
        return sum(amount for st in self.assets.values()
                   for (side, amount) in st.pending if side == "buy")

    def settle(self, st, line):
        """Fill this asset's pending orders at this line's open.

        A line arriving later than the expected next step means the
        pending orders were rejected (no candle), so drop them. A buy
        whose quantity floors to 0 is rejected and takes no BTC."""
        if not st.pending:
            return
        if st.last_t is None or line["t"] != st.last_t + STEP_MS:
            st.pending = []
            return
        open_price = line["open"]
        for side, amount in st.pending:
            if side == "buy":
                qty = after_fee(amount) * PBTC // open_price
                if qty > 0:
                    self.balance -= amount
                    st.qty += qty
                    st.entry = open_price
                    st.peak = open_price
            else:
                gross = amount * open_price // PBTC
                self.balance += after_fee(gross)
                st.qty -= amount
        st.pending = []

    def sell(self, st):
        """Close the whole position: pct is its share of holdings.

        A losing exit (close below entry) pauses re-entry for 32 bars;
        a winning exit pauses for 8. Whipsaw losses cluster, so the
        long pause after a loss is what keeps the bot out of choppy
        churn; in a rally exits are usually winners, so it rarely
        binds there."""
        total = self.holdings()
        value = st.qty * st.latest // PBTC
        if value <= 0 or total <= 0:
            return '{"action":"hold"}'
        pct = (100 * value + total - 1) // total
        if pct < 20:
            pct = 20
        if pct > 100:
            pct = 100
        st.pending.append(("sell", st.qty))
        if st.latest < st.entry:
            st.cool_until = st.bars + LOSS_COOLDOWN_BARS
        else:
            st.cool_until = st.bars + COOLDOWN_BARS
        return '{"action":"sell","pct":%d}' % pct

    def decide(self, line):
        st = self.assets[line["asset"]]
        self.settle(st, line)
        st.note_close(line["close"])
        st.last_t = line["t"]
        if st.qty > 0:
            close = line["close"]
            if close <= st.peak * (1.0 - TRAIL_STOP):
                return self.sell(st)
            if close >= st.entry * (1.0 + TAKE_PROFIT):
                return self.sell(st)
            if st.gap is not None and st.gap < 0:
                return self.sell(st)
            return '{"action":"hold"}'
        if st.bars < WARMUP_BARS or st.gap is None:
            return '{"action":"hold"}'
        if st.gap < GAP_MIN:
            return '{"action":"hold"}'
        if st.prev_gap is None or st.gap <= st.prev_gap:
            return '{"action":"hold"}'
        if st.bars <= st.cool_until:
            return '{"action":"hold"}'
        if st.pending:
            return '{"action":"hold"}'
        best = None
        best_gap = None
        for a in ASSETS:
            g = self.assets[a].gap
            if g is None:
                continue
            if best_gap is None or g > best_gap:
                best, best_gap = a, g
        if best != line["asset"]:
            return '{"action":"hold"}'
        total = self.holdings()
        spend = total * BUY_PCT // 100
        if spend <= 0 or spend > self.balance - self.pending_buys():
            return '{"action":"hold"}'
        st.pending.append(("buy", spend))
        return '{"action":"buy","pct":50}'


def parse_line(raw):
    """Parse one v1 wire line; None for anything that is not one."""
    try:
        line = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(line, dict):
        return None
    if line.get("asset") not in ASSETS:
        return None
    try:
        t = int(line["t"])
        open_price = int(line["open"])
        close = int(line["close"])
    except (KeyError, TypeError, ValueError):
        return None
    if open_price <= 0 or close <= 0 or t < 0:
        return None
    return {"asset": line["asset"], "t": t,
            "open": open_price, "close": close}


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin:
        line = parse_line(raw.strip())
        if line is None:
            out.write('{"action":"hold"}\n')
        else:
            out.write(bot.decide(line) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
