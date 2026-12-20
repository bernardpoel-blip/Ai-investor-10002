"""Research-only synchronized Kraken spot portfolio. No execution authorization.
One EUR250 account; deterministic instrument order; estimates, not actual fills."""
import json, math, datetime as dt, hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
from market import kraken, utc
from lab import CFG, simulate, signal
ROOT=Path(__file__).parent

def test_period(data,start,end,variants,c):
    cap=c["startkapitaal_eur"];cash=cap;peak=cap;dd=0;positions={};trades=0
    day=None;day_base=cap;daily=False;hard=False
    fee=c["kosten_per_zijde_schatting"];slip=c["slippage_per_zijde_schatting"]
    def liquidation(price):return price*(1-slip)*(1-fee)
    def mark(prices):
        return cash+sum(p["qty"]*liquidation(prices[k]) for k,p in positions.items())
    def observe(e):
        nonlocal peak,dd,hard,daily
        peak=max(peak,e);dd=max(dd,1-e/peak)
        hard=hard or e<=peak*(1-c["max_drawdown"])
        daily=daily or e<=day_base*(1-c["dagverlieslimiet"])
    def close(k,raw):
        nonlocal cash,trades
        p=positions.pop(k);cash+=p["qty"]*liquidation(raw);trades+=1
    keys=sorted(data)
    for i in range(start,end):
        bars={k:data[k][i] for k in keys}
        op={k:b.o for k,b in bars.items()};lo={k:b.l for k,b in bars.items()};cl={k:b.c for k,b in bars.items()}
        d=dt.datetime.fromtimestamp(bars[keys[0]].t,dt.timezone.utc).astimezone(ZoneInfo(c["tijdzone"])).date()
        if d!=day:day=d;day_base=mark(op);daily=False
        observe(mark(op))
        # Close gap stops first; no re-entry of an exited instrument on that bar.
        exited=set()
        for k,p in list(positions.items()):
            if op[k]<=p["stop"]:close(k,op[k]);exited.add(k)
        observe(mark(op))
        for k in keys:
            if hard or daily or k in positions or k in exited or len(positions)>=c["max_posities"]:continue
            rule=signal(data[k][i-40:i],variants[k])
            if not rule:continue
            equity=mark(op);entry=op[k]*(1+slip);stop=entry*(1-rule[1]);target=entry*(1+rule[2])
            loss=entry*(1+fee)-liquidation(stop)
            existing=sum(p["risk"] for p in positions.values())
            risk=min(equity*c["risico_per_trade"],equity*c["max_totaal_open_risico"]-existing,
                     equity-day_base*(1-c["dagverlieslimiet"])-existing,
                     equity-peak*(1-c["max_drawdown"])-existing)
            qty=min(risk/loss,cash/(entry*(1+fee)),equity*c["max_positie_deel"]/entry)
            if qty<=0:continue
            cash-=qty*entry*(1+fee)
            positions[k]={"qty":qty,"stop":stop,"target":target,"risk":qty*loss}
            observe(mark(op))
        # All intraday lows treated as concurrent solely for conservative DD;
        # capped at stop if no opening gap. Stop takes priority when both hit.
        pessimistic={k:max(lo[k],p["stop"]) if op[k]>p["stop"] else op[k] for k,p in positions.items()}
        observe(mark(pessimistic))
        for k,p in list(positions.items()):
            if lo[k]<=p["stop"]:close(k,min(op[k],p["stop"]))
            elif bars[k].h>=p["target"]:close(k,p["target"])
        observe(mark(cl))
        if (daily or hard or i==end-1):
            # hypothetical Lab-only liquidation at close on breach or end.
            for k in list(positions):close(k,cl[k])
            observe(cash)
    # Equal weight passive basket at start, no rebalancing, same cost model.
    shares={k:(cap/len(keys))/(data[k][start].o*(1+slip)*(1+fee)) for k in keys}
    bp=cap;bd=0
    for i in range(start,end):
        low=sum(shares[k]*liquidation(data[k][i].l) for k in keys)
        end_equity=sum(shares[k]*liquidation(data[k][i].c) for k in keys)
        bd=max(bd,1-low/bp);bp=max(bp,end_equity)
    return dict(return_pct=round(100*(cash/cap-1),4),drawdown_pct=round(100*dd,4),
      benchmark_pct=round(100*(end_equity/cap-1),4),benchmark_dd_pct=round(100*bd,4),trades=trades,max_drawdown_halt=hard)

def main():
    data={};sources={}
    for pair in CFG["kraken_paren"]:
        bars,url=kraken(pair,1440)
        data[pair]=bars
        sources[pair]={"source":url,"first":utc(bars[0].t),"last":utc(bars[-1].t),
          "normalized_bars_sha256":hashlib.sha256(json.dumps([b.__dict__ for b in bars],sort_keys=True).encode()).hexdigest()}
    series={k:[b.t for b in bars] for k,bars in data.items()}
    if not all(v==next(iter(series.values())) for v in series.values()):raise ValueError("unsynchronized histories; refuse test")
    bars=next(iter(data.values()));train=CFG["train_dagen"];test=CFG["test_dagen"];rows=[]
    for start in range(train+40,len(bars)-test+1,test):
        variants={}
        for k,v in data.items():
            variants[k]=max((1.25,2.0),key=lambda p:(lambda r:r["return_pct"]-r["drawdown_pct"])(simulate(v,start-train,start,p,CFG)))
        r=test_period(data,start,start+test,variants,CFG)
        r.update({"train_start":utc(bars[start-train].t),"test_start":utc(bars[start].t),"test_end":utc(bars[start+test-1].t+86400),"variants":variants})
        r["passed"]=r["return_pct"]>r["benchmark_pct"] and r["drawdown_pct"]<r["benchmark_dd_pct"] and r["return_pct"]>0 and r["trades"]>=CFG["min_trades_per_test"] and not r["max_drawdown_halt"]
        rows.append(r)
    payload={"created_at":utc(),"history_days":len(bars),"sources":sources,"periods":rows,
              "benchmark":"equal-weight buy-and-hold 4 Kraken EUR spot pairs, reset each test period",
              "estimated_cost_per_side":CFG["kosten_per_zijde_schatting"],"estimated_slippage_per_side":CFG["slippage_per_zijde_schatting"],
              "qualified":False,"reason":"less than 4 years; only Kraken spot, not multi-venue; daily rather than candidate 60m; no verified cost/orderbook review"}
    (ROOT/"reports"/"portfolio-validation.json").write_text(json.dumps(payload,indent=2))
    print(json.dumps(payload,indent=2))
if __name__=="__main__":main()
