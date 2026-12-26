"""Binance Spot TESTNET only (fake funds). LONG only; SL/TP placed on the exchange."""
import os, time, hmac, hashlib, json, urllib.request, urllib.parse
from decimal import Decimal as D
from paper_engine import fetch, signal, top_symbols, SL, TP
BASE = "https://testnet.binance.vision"   # fixed on purpose
USD = 25

def call(method, path, signed=True, **p):
    if signed:
        p.update(timestamp=int(time.time()*1000), recvWindow=10000)
    q = urllib.parse.urlencode(p)
    if signed:
        q += "&signature=" + hmac.new(os.environ["TESTNET_SECRET"].encode(), q.encode(), hashlib.sha256).hexdigest()
    h = {"X-MBX-APIKEY": os.environ["TESTNET_KEY"]} if signed else {}
    r = urllib.request.Request(f"{BASE}{path}?{q}", method=method, headers=h)
    return json.load(urllib.request.urlopen(r, timeout=20))

def cut(x, step):  # round down to the exchange step
    s = D(step).normalize()
    return format((D(str(x)) // s) * s, "f")

def buy(sym):
    info = call("GET", "/api/v3/exchangeInfo", False, symbol=sym)["symbols"][0]
    f = {x["filterType"]: x for x in info["filters"]}
    step, tick = f["LOT_SIZE"]["stepSize"], f["PRICE_FILTER"]["tickSize"]
    o = call("POST", "/api/v3/order", symbol=sym, side="BUY", type="MARKET", quoteOrderQty=USD)
    got = D(o["executedQty"])
    if got <= 0: return print(sym, "not filled")
    price = D(o["cummulativeQuoteQty"]) / got
    fee = sum(D(x["commission"]) for x in o.get("fills", []) if x["commissionAsset"] == info["baseAsset"])
    qty = cut(got - fee, step)
    try:
        call("POST", "/api/v3/orderList/oco", symbol=sym, side="SELL", quantity=qty,
             aboveType="LIMIT_MAKER", abovePrice=cut(price * D(str(1+TP)), tick),
             belowType="STOP_LOSS_LIMIT", belowStopPrice=cut(price * D(str(1-SL)), tick),
             belowPrice=cut(price * D(str(1-SL-0.005)), tick), belowTimeInForce="GTC")
        print("BOUGHT", sym, qty, "with SL/TP on exchange")
    except Exception as e:  # never stay unprotected
        call("POST", "/api/v3/order", symbol=sym, side="SELL", type="MARKET", quantity=qty)
        print("OCO failed, sold immediately:", sym, e); raise

def main():
    print("connected, canTrade =", call("GET", "/api/v3/account")["canTrade"])
    if call("GET", "/api/v3/openOrders"): return print("position already open")
    btc = fetch("BTCUSDT")
    for s in top_symbols():
        if signal(fetch(s), btc) == "LONG":
            try: call("GET", "/api/v3/exchangeInfo", False, symbol=s)
            except urllib.error.HTTPError: continue   # not listed on testnet
            return buy(s)
    print("no signal")

if __name__ == "__main__":
    main()
