"""Paper-only breakout engine. No API keys, no order endpoints."""
import sqlite3, json, sys, time, urllib.request
FEE, SL, TP, SIZE, START = 0.001, 0.015, 0.025, 25.0, 50.0

def db(path="paper.db"):
    c = sqlite3.connect(path)
    c.execute("""CREATE TABLE IF NOT EXISTS trades(id INTEGER PRIMARY KEY, symbol, side,
      entry REAL, exit REAL, opened INTEGER, closed INTEGER, fees REAL, pnl REAL, reason)""")
    return c

def balance(c):
    return START + c.execute("SELECT COALESCE(SUM(pnl),0) FROM trades").fetchone()[0]

# candle = (time, open, high, low, close, volume); closed 1m candles, oldest first
def signal(k, btc):
    if len(k) < 21 or len(btc) < 16: return None
    last = k[-1]
    hi = max(x[2] for x in k[-16:-1]); lo = min(x[3] for x in k[-16:-1])
    if last[5] <= 2.5 * sum(x[5] for x in k[-21:-1]) / 20: return None
    trend = btc[-1][4] - btc[-16][4]
    if last[4] > hi and trend > 0: return "LONG"
    if last[4] < lo and trend < 0: return "SHORT"

def step(c, sym, k, btc):
    t, o, h, l, close, _ = k[-1]
    pos = c.execute("SELECT id,side,entry,opened FROM trades WHERE symbol=? AND closed IS NULL", (sym,)).fetchone()
    if pos:
        i, side, e, opened = pos
        if t <= opened: return
        d = 1 if side == "LONG" else -1
        stop, target = e * (1 - d * SL), e * (1 + d * TP)
        hit_sl = l <= stop if d == 1 else h >= stop
        hit_tp = h >= target if d == 1 else l <= target
        if not (hit_sl or hit_tp): return
        # both in one candle -> assume stop first; gaps through stop fill at open
        if hit_sl: x, why = (min(o, stop) if d == 1 else max(o, stop)), "SL"
        else: x, why = target, "TP"
        qty = SIZE / e; fees = FEE * (SIZE + qty * x)
        c.execute("UPDATE trades SET exit=?,closed=?,fees=?,pnl=?,reason=? WHERE id=?",
                  (x, t, fees, d * (x - e) * qty - fees, why, i))
    else:
        side = signal(k, btc)
        n = c.execute("SELECT COUNT(*) FROM trades WHERE closed IS NULL").fetchone()[0]
        if side and n == 0 and balance(c) >= SIZE:
            c.execute("INSERT INTO trades(symbol,side,entry,opened) VALUES(?,?,?,?)", (sym, side, close, t))
    c.commit()

def run(c, data, btc):
    """Replay unprocessed candles of all coins in time order."""
    c.execute("CREATE TABLE IF NOT EXISTS seen(id PRIMARY KEY, t INTEGER)")
    row = c.execute("SELECT t FROM seen WHERE id=1").fetchone()
    newest = max(k[-1][0] for k in data.values() if k)
    last = row[0] if row else newest - 1   # first run: no back-trading
    for t, sym, i in sorted((x[0], s, i) for s, k in data.items() for i, x in enumerate(k) if x[0] > last):
        step(c, sym, data[sym][:i+1], [b for b in btc if b[0] <= t])
    c.execute("INSERT OR REPLACE INTO seen VALUES(1,?)", (newest,)); c.commit()

def top_symbols(n=30):  # most traded USDT pairs, stablecoins excluded
    d = json.load(urllib.request.urlopen("https://data-api.binance.vision/api/v3/ticker/24hr", timeout=30))
    skip = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "USD1", "USDE", "EUR"}
    d = [x for x in d if x["symbol"].endswith("USDT") and x["symbol"][:-4] not in skip]
    return [x["symbol"] for x in sorted(d, key=lambda x: -float(x["quoteVolume"]))[:n]]

def report(c):
    rows = c.execute("SELECT pnl,fees FROM trades WHERE closed IS NOT NULL").fetchall()
    return {"balance": round(balance(c), 4), "closed": len(rows),
            "open": c.execute("SELECT COUNT(*) FROM trades WHERE closed IS NULL").fetchone()[0],
            "win_rate": round(100 * sum(p > 0 for p, _ in rows) / len(rows), 1) if rows else None,
            "fees": round(sum(f for _, f in rows), 4)}

def fetch(sym):  # public market data only
    u = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1m&limit=1000"
    now = time.time() * 1000
    return [(r[0],) + tuple(map(float, r[1:6])) for r in json.load(urllib.request.urlopen(u, timeout=15)) if r[6] < now]

if __name__ == "__main__":
    c = db(); btc = fetch("BTCUSDT")
    held = [r[0] for r in c.execute("SELECT symbol FROM trades WHERE closed IS NULL")]
    run(c, {s: fetch(s) for s in set(top_symbols() + held)}, btc)
    print(json.dumps(report(c)))
