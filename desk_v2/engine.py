"""Shield, Pilot and Journal. Atomic local paper ledger; no live order code."""
import datetime as dt, json, math, sqlite3, hashlib, time
from pathlib import Path
from zoneinfo import ZoneInfo
from market import utc
ROOT=Path(__file__).parent
CFG=json.loads((ROOT/"config.json").read_text())

def day_at(ts,cfg=CFG):
    return dt.datetime.fromtimestamp(ts,dt.timezone.utc).astimezone(ZoneInfo(cfg["tijdzone"])).date().isoformat()

def new_state(now,cfg):
    cap=cfg["startkapitaal_eur"]
    return dict(cash=cap,equity=cap,peak=cap,day_start=cap,day=day_at(now,cfg),day_halt=False,hard_halt=False,
                user_halt=False,positions={},processed=[],proposals={},snapshots={},errors={},external={},last_scan=None,last_review=None)

def check_config(c):
    if c["modus"]!="paper_only" or c["live_orders"] is not False: raise ValueError("live mode forbidden")
    for x,limit in [("risico_per_trade",.005),("dagverlieslimiet",.03),("max_drawdown",.15),("max_totaal_open_risico",.015),("max_positie_deel",.35)]:
        if not math.isfinite(c[x]) or not 0<c[x]<=limit: raise ValueError("unsafe config "+x)
    if c["startkapitaal_eur"]!=250 or not 1<=c["max_posities"]<=3: raise ValueError("unapproved account config")
    for k in ("kosten_per_zijde_schatting","slippage_per_zijde_schatting"):
        if not math.isfinite(c[k]) or not 0<c[k]<.1: raise ValueError("invalid cost estimate")

def equity(s,c):
    return s["cash"]+sum(p["qty"]*p["mark"]*(1-c["slippage_per_zijde_schatting"])*(1-c["kosten_per_zijde_schatting"]) for p in s["positions"].values())

def refresh_risk(s,now,c):
    e=equity(s,c); s["equity"]=e
    today=day_at(now,c)
    if s["day"]!=today:
        # Reset only at next local date; known stale marks block entry separately.
        s.update(day=today,day_start=e,day_halt=False)
    s["peak"]=max(s["peak"],e)
    if e<=s["day_start"]*(1-c["dagverlieslimiet"]): s["day_halt"]=True
    if e<=s["peak"]*(1-c["max_drawdown"]): s["hard_halt"]=True

def id_for(pair,t,play):
    return hashlib.sha256(f"{pair}:{t}:{play}".encode()).hexdigest()[:20]

def proposal(pair,bar,play,c):
    label,sd,td=play; price=bar.c*(1+c["slippage_per_zijde_schatting"])
    return dict(id=id_for(pair,bar.t,label),pair=pair,bar_t=bar.t,price=price,stop=price*(1-sd),target=price*(1+td),playbook=label)

def shield(s,p,now,c,gate=False):
    """Gate is an internal validation result, never supplied by a user request."""
    check_config(c)
    refresh_risk(s,now,c)
    if s["user_halt"] or s["hard_halt"] or s["day_halt"]: return 0,"kill switch / verlieslimiet"
    if not gate: return 0,"Lab: multi-market validatie ontbreekt of niet geslaagd"
    if p["id"] in s["processed"]: return 0,"duplicate order"
    if p["pair"] in s["positions"] or len(s["positions"])>=c["max_posities"]: return 0,"positiecap"
    if any(v.get("stale") for v in s["positions"].values()): return 0,"stale open position"
    vals=[p["price"],p["stop"],p["target"],s["equity"],s["cash"]]
    if not all(math.isfinite(x) for x in vals) or not 0<p["stop"]<p["price"]<p["target"] or min(s["equity"],s["cash"])<=0: return 0,"invalid order"
    snap=s["snapshots"].get(p["pair"],{})
    step=c["paper_timeframe_min"]*60
    if snap.get("bar_t")!=p["bar_t"] or not 0<=now-p["bar_t"]-step<=step or p["pair"] in s["errors"]:
        return 0,"stale/mismatched quote"
    fee=c["kosten_per_zijde_schatting"]; slip=c["slippage_per_zijde_schatting"]
    loss=p["price"]*(1+fee)-p["stop"]*(1-slip)*(1-fee)
    existing=sum(v["risk"] for v in s["positions"].values())
    remain=min(s["equity"]*c["risico_per_trade"],s["equity"]*c["max_totaal_open_risico"]-existing,
               s["equity"]-s["day_start"]*(1-c["dagverlieslimiet"])-existing,
               s["equity"]-s["peak"]*(1-c["max_drawdown"])-existing)
    qty=min(remain/loss,s["cash"]/(p["price"]*(1+fee)),s["equity"]*c["max_positie_deel"]/p["price"])
    return (qty,"approved") if qty>0 else (0,"risk budget exhausted")

def pilot(s,p,now,c,approved_id,gate=False,fill_fraction=1.0):
    """Called under ledger transaction. Entry + bracket consent bound to id.
    All fills hypothetical. Partial fill is booked only for executed portion and halts."""
    if approved_id!=p["id"]: return "no explicit approval"
    q,reason=shield(s,p,now,c,gate)
    if q<=0:return reason
    if not 0<fill_fraction<=1 or not math.isfinite(fill_fraction): return "invalid fill"
    q*=fill_fraction; fee=c["kosten_per_zijde_schatting"]; slip=c["slippage_per_zijde_schatting"]
    debit=q*p["price"]*(1+fee)
    s["cash"]-=debit
    s["positions"][p["pair"]]={**p,"qty":q,"debit":debit,"mark":p["price"]/(1+slip),"risk":q*(p["price"]*(1+fee)-p["stop"]*(1-slip)*(1-fee)),
         "opened_at":now,"last_bar":p["bar_t"],"stale":False,"bracket_approved":True}
    s["processed"].append(p["id"])
    if fill_fraction<1:s["user_halt"]=True
    refresh_risk(s,now,c)
    return "partial hypothetical fill; remainder cancelled and halt" if fill_fraction<1 else "hypothetical entry; bracket approved"

def mark_position(s,pair,bars,now,c):
    p=s["positions"].get(pair)
    if not p:return []
    step=c["paper_timeframe_min"]*60; new=[b for b in bars if b.t>p["last_bar"]]; events=[]
    if not bars or not 0<=now-bars[-1].t-step<=step*2 or (new and new[0].t!=p["last_bar"]+step):
        p["stale"]=True;s["user_halt"]=True;return [{"kind":"BLOCK","pair":pair,"reason":"missing/stale stop monitoring; manual reconciliation required"}]
    if p["stale"]:return [{"kind":"BLOCK","pair":pair,"reason":"manual reconciliation required"}]
    for b in new:
        p["last_bar"]=b.t; p["mark"]=b.c
        # A candle already underway at approval cannot reveal post-entry high/low.
        if b.t<p["opened_at"]:
            if b.l<=p["stop"] or b.h>=p["target"]:
                p["stale"]=True;s["user_halt"]=True
                return [{"kind":"BLOCK","pair":pair,"reason":"ambiguous intrabar chronology; no invented fill"}]
            continue
        if p["bracket_approved"] and (b.l<=p["stop"] or b.h>=p["target"]):
            raw=min(b.o,p["stop"]) if b.l<=p["stop"] else p["target"]
            proceeds=p["qty"]*raw*(1-c["slippage_per_zijde_schatting"])*(1-c["kosten_per_zijde_schatting"])
            s["cash"]+=proceeds;del s["positions"][pair]
            events.append({"kind":"PAPER_EXIT","pair":pair,"id":p["id"],"pnl_eur":proceeds-p["debit"],"source_bar":utc(b.t),"reason":"pre-approved bracket; worst-case stop-first; estimated fill"})
            break
        # Conservative intrabar drawdown. Halts don't add unapproved exits.
        old=p["mark"]; p["mark"]=b.l; refresh_risk(s,now,c);p["mark"]=old
    refresh_risk(s,now,c);return events

class Ledger:
    def __init__(self,path,cfg=CFG):
        check_config(cfg);self.path=str(path);self.cfg=cfg
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS journal (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, entry TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO state VALUES(1,?)",(json.dumps(new_state(time.time(),cfg)),))
    def connect(self):return sqlite3.connect(self.path,timeout=30)
    def get(self):
        with self.connect() as db:return json.loads(db.execute("SELECT body FROM state WHERE id=1").fetchone()[0])
    def change(self,fn):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            s=json.loads(db.execute("SELECT body FROM state WHERE id=1").fetchone()[0])
            entries=fn(s)
            for e in entries:db.execute("INSERT INTO journal(ts,entry) VALUES(?,?)",(utc(),json.dumps(e,allow_nan=False)))
            db.execute("UPDATE state SET body=? WHERE id=1",(json.dumps(s,allow_nan=False),))
            return entries
    def recent(self,n=50):
        with self.connect() as db:return [{"timestamp":t,**json.loads(e)} for t,e in db.execute("SELECT ts,entry FROM journal ORDER BY id DESC LIMIT ?",(n,))]
    def since(self,timestamp):
        with self.connect() as db:return [{"timestamp":t,**json.loads(e)} for t,e in db.execute("SELECT ts,entry FROM journal WHERE ts>=? ORDER BY id",(timestamp,))]
