"""Scout's read-only transport. No credentialed trading endpoints."""
from dataclasses import dataclass
import datetime as dt, json, math, time, urllib.request, urllib.parse
from statistics import mean

@dataclass(frozen=True)
class Bar:
    t: int
    o: float
    h: float
    l: float
    c: float
    v: float

def utc(t=None):
    return dt.datetime.fromtimestamp(time.time() if t is None else t, dt.timezone.utc).isoformat()

def read(url):
    req=urllib.request.Request(url, headers={"User-Agent":"PaperDeskResearch/1.0", "Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=12) as res:
        return json.load(res)

def validate(bars, step, now=None):
    if len(bars)<40: raise ValueError("onvoldoende candles")
    for b in bars:
        if not all(math.isfinite(x) for x in (b.o,b.h,b.l,b.c,b.v)) or min(b.o,b.h,b.l,b.c)<=0 or b.v<0 or b.h<max(b.o,b.c) or b.l>min(b.o,b.c) or b.t%step:
            raise ValueError("ongeldige OHLCV/tijdstempel")
    if any(b.t-a.t!=step for a,b in zip(bars,bars[1:])):
        raise ValueError("ontbrekende of dubbele candles")
    if now is not None and not 0<=now-(bars[-1].t+step)<=step*2:
        raise ValueError("verouderde of toekomstige candle")
    return bars

def kraken(pair, interval, now=None):
    now=time.time() if now is None else now
    url="https://api.kraken.com/0/public/OHLC?"+urllib.parse.urlencode({"pair":pair,"interval":interval})
    data=read(url)
    if data["error"]: raise ValueError(str(data["error"]))
    rows=next(v for k,v in data["result"].items() if k!="last")
    bars=[Bar(int(r[0]),*[float(r[i]) for i in (1,2,3,4,6)]) for r in rows[:-1]]
    return validate(bars,interval*60,now),url

def regime(bars):
    """Thresholds are hypotheses, not a validated prediction."""
    last=bars[-1].c
    ret=last/bars[-6].c-1
    vol=mean((b.h-b.l)/b.c for b in bars[-20:])
    slope=last/mean(b.c for b in bars[-20:])-1
    if ret<=-0.09: return "free fall"
    if vol>=0.04 or ret<=-0.04: return "nervous"
    if abs(slope)<0.012: return "ranging"
    return "calm"

def scout_other(cfg):
    """Public research only; no executable quotes or fills."""
    result={}
    url="https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=10"
    try:
        rows=read(url)
        result["Polymarket"]={"status":"research_only", "source":url,"retrieved_at":utc(),
          "data":[{"question":r.get("question"),"liquidity_reported":r.get("liquidity"),"outcomes_reported":r.get("outcomes"),"prices_reported":r.get("outcomePrices")} for r in rows]}
    except Exception as e: result["Polymarket"]={"status":"blocked","reason":str(e),"source":url,"retrieved_at":utc()}
    url="https://api.dexscreener.com/latest/dex/search?"+urllib.parse.urlencode({"q":cfg["dex_zoekterm"]})
    try:
        rows=read(url).get("pairs") or []
        result["Solana DEX"]={"status":"research_only","source":url,"retrieved_at":utc(),"data":[{"pair":r.get("pairAddress"),"token":r.get("baseToken",{}).get("symbol"),"usd_reported":r.get("priceUsd"),"liquidity_reported":r.get("liquidity")} for r in rows if r.get("chainId")=="solana"][:10]}
    except Exception as e: result["Solana DEX"]={"status":"blocked","reason":str(e),"source":url,"retrieved_at":utc()}
    result["Interactive Brokers"]={"status":"not_connected","reason":"IBKR paper-account, TWS/Gateway and market-data permissions required; equities, forex, indices, commodities not yet connected."}
    return result
