"""Coordinator: read-only scanning, explicit paper approval, one nightly summary."""
import argparse, datetime as dt, json, os, pathlib, time, urllib.parse, urllib.request, collections
from zoneinfo import ZoneInfo
from market import kraken, regime, scout_other, utc
from lab import signal
from engine import CFG, ROOT, Ledger, pilot, proposal, mark_position, refresh_risk, shield

# Fail closed: no reviewed shared portfolio gate yet. Changing this requires a reviewed implementation,
# not a config flag, user approval, or a request to the model.
def gate():return False

def scan(ledger,intervals=None,other=True):
    cfg=ledger.cfg; data={}; errors={}
    for pair in cfg["kraken_paren"]:
        for tf in intervals or cfg["timeframes_min"]:
            k=f"{pair}/{tf}m"
            try:
                bars,source=kraken(pair,tf)
                data[k]=(pair,tf,bars,source)
            except Exception as e: errors[k]=str(e)
    external=scout_other(cfg) if other else {}
    def update(s):
        now=time.time(); entries=[]
        s["errors"]={};s["proposals"]={}
        s["last_scan"]=utc(now);s["external"]=external
        for key,(pair,tf,bars,source) in data.items():
            b=bars[-1];r=regime(bars);play=signal(bars,2.0)
            snap={"pair":pair,"interval_min":tf,"bar_t":b.t,"close_eur":b.c,"source":source,"bar_end":utc(b.t+tf*60),"regime":r,"signal":play[0] if play else None}
            s["snapshots"][key]=snap
            if tf==cfg["paper_timeframe_min"]:
                s["snapshots"][pair]=snap
                entries+=mark_position(s,pair,bars,now,cfg)
                if play:
                    p=proposal(pair,b,play,cfg);s["proposals"][p["id"]]=p
                    qty,why=shield(s,p,now,cfg,gate())
                    entries.append({"kind":"BLOCK" if not qty else "PROPOSAL","pair":pair,"id":p["id"],"reason":why,"source":source,"bar_end":snap["bar_end"],"regime":r})
            entries.append({"kind":"SCOUT","pair":pair,"tf":tf,"regime":r,"signal":snap["signal"],"source":source,"bar_end":snap["bar_end"]})
        for key,error in errors.items():
            pair,tf=key.split("/")
            s["errors"][key]=error
            s["snapshots"].pop(key,None)
            if tf==str(cfg["paper_timeframe_min"])+"m":
                s["errors"][pair]=error;s["snapshots"].pop(pair,None)
                if pair in s["positions"]:
                    s["positions"][pair]["stale"]=True;s["user_halt"]=True
            entries.append({"kind":"BLOCK","pair":pair,"tf":tf,"reason":error})
        refresh_risk(s,now,cfg)
        return entries
    return ledger.change(update)

def approve(ledger,oid):
    def fn(s):
        p=s["proposals"].get(oid)
        outcome=pilot(s,p,time.time(),ledger.cfg,oid,gate()) if p else "unknown/expired proposal"
        return [{"kind":"APPROVAL_ATTEMPT","order_id":oid,"reason":outcome,"mode":"paper_only"}]
    return ledger.change(fn)

def stop(ledger):
    def fn(s):
        s["user_halt"]=True
        return [{"kind":"KILL_SWITCH","reason":"user requested new entries halted; pre-approved protective brackets remain monitored"}]
    return ledger.change(fn)

def nightly(ledger,force=False):
    now=dt.datetime.now(ZoneInfo(ledger.cfg["tijdzone"]))
    if not force and (now.strftime("%H:%M")<ledger.cfg["nachtanalyse_lokaal"] or ledger.get()["last_review"]==now.date().isoformat()):return None
    s=ledger.get(); entries=ledger.since((now-dt.timedelta(days=1)).astimezone(dt.timezone.utc).isoformat())
    kinds=collections.Counter(e["kind"] for e in entries)
    blocks=collections.Counter(e["reason"] for e in entries if e["kind"]=="BLOCK")
    p="\n".join(f"- {k}: {v}" for k,v in kinds.items()) or "- No recorded activity"
    b="\n".join(f"- {k}: {v}" for k,v in blocks.most_common(10)) or "- None"
    regimes="\n".join(f"- {k}: {v['regime']} ({v['bar_end']})" for k,v in s["snapshots"].items() if "/" in k)
    positions="\n".join(f"- {k}: size {v['qty']:.8f}, {'stale' if v['stale'] else 'last close mark'}" for k,v in s["positions"].items()) or "- None"
    report=f"""# Night review — {now.isoformat()}
PAPER ONLY. Balance is simulated, not a broker balance. Equity: EUR {s['equity']:.2f}; P/L since start: EUR {s['equity']-ledger.cfg['startkapitaal_eur']:.2f}; open positions: {len(s['positions'])}. Marks may be stale.
## Scout / regime
{regimes or '- No data'}
## Strategist / Lab / Shield / Pilot / Journal
{p}
Lab: execution gate CLOSED. No live orders exist.
## Open paper positions
{positions}
## Shield blocks
{b}
## Improvements — proposals only
- Extend the tested synchronized Kraken basket to four-plus years and other enabled venues; full test NOT RUN; verify actual fees/liquidity.
- Resolve feed errors without inventing fills; status: requires independent data feed check.
- Check every recorded simulated exit and order approval in SQLite; this review has {kinds['PAPER_EXIT']} exits and {kinds['APPROVAL_ATTEMPT']} approval attempts.
No strategy changed. Decision requested: approve only collection/validation of missing data, not a trade.
"""
    (ROOT/"reports").mkdir(exist_ok=True)
    (ROOT/"reports"/"improvements.md").write_text(report)
    from night_codex import run as codex_review
    with (ROOT/"reports"/"improvements.md").open("a") as f:
        f.write("\n## Optional Codex review\n"+codex_review()+"\n")
    def done(st):
        st["last_review"]=now.date().isoformat()
        return [{"kind":"NIGHT_REVIEW","reason":"review saved; no changes, no orders"}]
    ledger.change(done)
    token=os.environ.get("TELEGRAM_BOT_TOKEN");chat=os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        try:
            msg=report[:3800]
            request=urllib.request.Request("https://api.telegram.org/bot"+token+"/sendMessage",data=urllib.parse.urlencode({"chat_id":chat,"text":msg}).encode())
            with urllib.request.urlopen(request,timeout=10) as res: result=json.load(res)
            if not result.get("ok"):raise ValueError("notification rejected")
        except Exception:
            ledger.change(lambda _: [{"kind":"NOTIFICATION_ERROR","reason":"Telegram send failed; verify server secrets privately"}])
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["scan","summary","review","halt","approve","serve","loop"])
    p.add_argument("--id");p.add_argument("--quick",action="store_true")
    a=p.parse_args(); ledger=Ledger(ROOT/"private"/"desk.sqlite")
    if a.command=="serve":
        from dashboard import serve
        serve(ledger);return
    if a.command=="scan": result=scan(ledger,[1440] if a.quick else None)
    elif a.command=="summary":result=ledger.get()
    elif a.command=="review":result=nightly(ledger,True)
    elif a.command=="halt":result=stop(ledger)
    elif a.command=="approve":result=approve(ledger,a.id)
    else:
        while True:
            try:scan(ledger);nightly(ledger)
            except Exception as exc:ledger.change(lambda _: [{"kind":"ERROR","reason":type(exc).__name__}])
            time.sleep(ledger.cfg["scan_seconden"])
        return
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
