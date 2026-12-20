"""Walk-forward Lab. Spot-only, no leverage or funding (not applicable).
Historical cost/slippage estimates are explicit. No synthetic data in the CLI."""
import argparse, csv, hashlib, json, math, pathlib, datetime as dt
from zoneinfo import ZoneInfo
from statistics import mean
from market import Bar, kraken, validate, regime, utc
ROOT=pathlib.Path(__file__).parent
CFG=json.loads((ROOT/"config.json").read_text())

def signal(bars, variant):
    r=regime(bars)
    last=bars[-1]; hist=bars[-21:-1]
    if r in ("nervous","free fall"): return None
    if r=="calm" and last.c>max(b.h for b in hist) and last.v>variant*mean(b.v for b in hist):
        return ("breakout",.025,.05)
    if r=="ranging" and last.c<.985*mean(b.c for b in hist) and last.c>last.o:
        return ("mean reversion",.02,.035)
    return None

def simulate(bars, start, end, variant, cfg):
    """Signal on closed t-1; entry at t open. If both stop/target hit, stop first.
    Mark-to-market drawdown uses conservative intrabar low; returns exclude taxes."""
    cap=cfg["startkapitaal_eur"]; cash=cap; peak=cap; dd=0; pos=None; trades=0
    fee=cfg["kosten_per_zijde_schatting"]; slip=cfg["slippage_per_zijde_schatting"]
    day=None; day_base=cap; day_locked=False; locked=False
    def mark(e):
        nonlocal peak,dd,locked,day_locked
        peak=max(peak,e); dd=max(dd,1-e/peak)
        if e<=peak*(1-cfg["max_drawdown"]): locked=True
        if e<=day_base*(1-cfg["dagverlieslimiet"]): day_locked=True
    for i in range(start,end):
        b=bars[i]; d=dt.datetime.fromtimestamp(b.t,dt.timezone.utc).astimezone(ZoneInfo(cfg["tijdzone"])).date()
        if d!=day:
            day=d; day_base=cash+(pos[0]*b.o*(1-slip)*(1-fee) if pos else 0); day_locked=False
        if pos is None and not (locked or day_locked):
            s=signal(bars[i-40:i],variant)
            if s:
                e=b.o*(1+slip); stop=e*(1-s[1]); target=e*(1+s[2])
                unit_loss=e*(1+fee)-stop*(1-slip)*(1-fee)
                q=min(cash*cfg["max_positie_deel"]/(e*(1+fee)),cash*cfg["risico_per_trade"]/unit_loss)
                cash-=q*e*(1+fee); pos=(q,stop,target)
        if pos:
            q,stop,target=pos
            x=min(b.o,stop) if b.l<=stop else target if b.h>=target else None
            if x is None:
                mark(cash+q*b.l*(1-slip)*(1-fee))
                if locked or day_locked or i==end-1: x=b.c
            if x is not None:
                cash+=q*x*(1-slip)*(1-fee); pos=None; trades+=1; mark(cash)
        else: mark(cash)
    b0,bn=bars[start],bars[end-1]
    q=cap/(b0.o*(1+slip)*(1+fee)); bh=q*bn.c*(1-slip)*(1-fee)
    bp=cap; bd=0
    for b in bars[start:end]:
        bd=max(bd,1-q*b.l*(1-slip)*(1-fee)/bp)
        bp=max(bp,q*b.c*(1-slip)*(1-fee))
    return {"return_pct":round((cash/cap-1)*100,4),"drawdown_pct":round(dd*100,4),
      "benchmark_pct":round((bh/cap-1)*100,4),"benchmark_dd_pct":round(bd*100,4),"trades":trades,"max_drawdown_halt":locked}

def walk(bars, minutes, cfg=CFG):
    step=minutes*60; validate(bars,step); per_day=1440//minutes
    train=cfg["train_dagen"]*per_day; test=cfg["test_dagen"]*per_day
    rows=[]
    for start in range(train+40,len(bars)-test+1,test):
        train_a=start-train
        variants=(1.25,2.0)
        chosen=max(variants,key=lambda v: (lambda r:r["return_pct"]-r["drawdown_pct"])(simulate(bars,train_a,start,v,cfg)))
        r=simulate(bars,start,start+test,chosen,cfg)
        r.update({"train_start":utc(bars[train_a].t),"test_start":utc(bars[start].t),"test_end":utc(bars[start+test-1].t+step),"variant":chosen})
        r["passed"]=r["return_pct"]>r["benchmark_pct"] and r["drawdown_pct"]<r["benchmark_dd_pct"] and r["return_pct"]>0 and r["trades"]>=cfg["min_trades_per_test"] and not r["max_drawdown_halt"]
        rows.append(r)
    days=(bars[-1].t-bars[0].t+step)/86400
    crash=any(bars[i].c/bars[i-30*per_day].c<=.85 for i in range(30*per_day,len(bars),per_day))
    enough=days>=cfg["historie_min_dagen"] and crash and bool(rows)
    return {"history_days":days,"crash_30d_15pct":crash,"periods":rows,
            "passed_math":enough and all(r["passed"] for r in rows),"enough_history":enough,
            "limitation":"independent instrument tests, no shared multi-market capital; not an execution authorization"}

def archive(path, minutes):
    # Kraken archive OHLCVT format: epoch,open,high,low,close,volume,trades; no header.
    with open(path,newline="") as f:
        rows=[Bar(int(r[0]),*[float(x) for x in r[1:6]]) for r in csv.reader(f)]
    return validate(rows,minutes*60)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive");p.add_argument("--source");p.add_argument("--pair",default=None)
    p.add_argument("--minutes",type=int,default=1440); p.add_argument("--out",default="reports/validation.json")
    a=p.parse_args()
    if a.archive and not (a.pair and a.source): p.error("archive requires pair and original source URL")
    pairs=[a.pair] if a.pair else CFG["kraken_paren"]
    data={"created_at":utc(),"mode":"RESEARCH_ONLY","estimated_cost_per_side":CFG["kosten_per_zijde_schatting"],"estimated_slippage_per_side":CFG["slippage_per_zijde_schatting"],"funding":"not applicable to unleveraged spot","markets":{}}
    for pair in pairs:
        try:
            if a.archive:
                bars=archive(a.archive,a.minutes); src=a.source
                sha=hashlib.sha256(pathlib.Path(a.archive).read_bytes()).hexdigest()
            else:
                bars,src=kraken(pair,a.minutes); sha=None
            info=walk(bars,a.minutes)
            info.update({"source":src,"archive_sha256":sha,"first":utc(bars[0].t),"last":utc(bars[-1].t),"interval_min":a.minutes})
            data["markets"][pair]=info
        except Exception as e: data["markets"][pair]={"blocked":str(e),"interval_min":a.minutes}
    data["execution_authorized"]=False
    data["reason"]="No independently reviewed shared-portfolio multi-market walk-forward gate, actual fees and liquidity verification; manual review required."
    dest=ROOT/a.out;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_text(json.dumps(data,indent=2))
    print(json.dumps(data,indent=2))
if __name__=="__main__": main()
