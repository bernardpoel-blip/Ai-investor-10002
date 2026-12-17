import json, urllib.request, statistics, datetime, pathlib, math, os
ROOT=pathlib.Path(__file__).parent
CONFIG=json.loads((ROOT/'config.json').read_text())
LOOKBACK = 20
SIGNAL_WINDOW = LOOKBACK + 1

def candles(pair):
    url='https://api.kraken.com/0/public/OHLC?pair='+pair+'&interval=60'
    with urllib.request.urlopen(url,timeout=20) as r: data=json.load(r)
    if data['error']: raise ValueError(data['error'])
    rows=next(v for k,v in data['result'].items() if k!='last')[:-1]
    return [[float(x) for x in (r[0],r[1],r[2],r[3],r[4],r[6])] for r in rows]
def scout(rows):
    if len(rows) < SIGNAL_WINDOW: return False
    last=rows[-1]; hist=rows[-SIGNAL_WINDOW:-1]
    return last[4]>max(r[2] for r in hist) and last[5]>2*statistics.mean(r[5] for r in hist)
def risk_size(equity,entry,stop,cost=.003):
    if not all(math.isfinite(x) for x in (equity,entry,stop,cost)) or not 0<stop<entry or equity<=0 or cost<0: return 0
    return min(equity/(entry*(1+cost)),equity*CONFIG['risk']/(entry-stop+cost*(entry+stop)))
def backtest(rows):
    equity=CONFIG['capital']; trades=[]; pos=None; streak=0; day=None; start=equity; cost=CONFIG['cost_per_side']
    start_index = max(int(len(rows)*.7), SIGNAL_WINDOW)
    for i in range(start_index,len(rows)):
        t,o,h,l,c,v=rows[i]; d=int(t//86400)
        if d!=day: day=d; start=equity
        if pos is None and streak<3 and equity>start*(1-CONFIG['daily_limit']) and scout(rows[i-SIGNAL_WINDOW:i]):
            stop=o*.98; qty=risk_size(equity,o,stop,cost); pos=(o,stop,o*1.04,qty)
        if pos:
            e,s,g,q=pos
            x=min(o,s) if l<=s else g if h>=g else c if i==len(rows)-1 else None
            if x is not None:
                pnl=q*(x-e-cost*(e+x)); equity+=pnl; streak=streak+1 if pnl<0 else 0; trades.append(pnl); pos=None
    sample = {
        'bars': max(0, len(rows) - start_index),
        'first_bar_utc': utc_time(rows[start_index][0]) if start_index < len(rows) else None,
        'last_bar_utc': utc_time(rows[-1][0]) if start_index < len(rows) else None,
    }
    return {'equity':equity,'trades':len(trades),'pnl':sum(trades),'sample':sample,'verdict':'RESEARCH_ONLY','reason':'No independent statistical validation; no execution permitted'}

def utc_time(timestamp):
    return datetime.datetime.fromtimestamp(timestamp, datetime.timezone.utc).isoformat(timespec='minutes')

def write_job_summary(report, path):
    lines = [
        '## AI Investor · onderzoeksrapport',
        '',
        '**Alleen simulatie. Echt handelen staat uit.**',
        '',
        f"Run: {report['timestamp']}",
        '',
        '| Markt | Koersdata | Laatste gesloten kaars: scannersignaal | Historisch venster (UTC) | Gesimuleerde trades |',
        '| --- | --- | --- | --- | ---: |',
    ]
    for pair, result in report['markets'].items():
        label = pair.replace('|', r'\|').replace('\n', ' ').replace('\r', ' ')
        if 'blocked' in result:
            lines.append(f'| {label} | Geblokkeerd (zie runlog) | n.v.t. | n.v.t. | n.v.t. |')
            continue
        signal = 'Ja' if result['scout'] else 'Nee'
        historical = result['backtest']
        sample = historical['sample']
        if sample['bars']:
            first = sample['first_bar_utc'].replace('T', ' ').removesuffix('+00:00')
            last = sample['last_bar_utc'].replace('T', ' ').removesuffix('+00:00')
            window = f"{first} → {last} (uren: {sample['bars']})"
        else:
            window = 'Onvoldoende koersdata'
        lines.append(f"| {label} | OK | {signal} | {window} | {historical['trades']} |")
    lines.extend([
        '',
        'Het scannersignaal staat los van de backtest. Dit rapport is geen handelsadvies of bewijs van rendement.',
        '',
    ])
    with pathlib.Path(path).open('a', encoding='utf-8') as summary:
        summary.write('\n'.join(lines))

def main():
    report={'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),'mode':'research_only','live':False,'markets':{}}
    for pair in CONFIG['pairs']:
        try:
            rows=candles(pair)
            if any(not all(math.isfinite(x) for x in r) or min(r[1:5])<=0 or r[5]<0 or r[3]>min(r[1],r[4]) or r[2]<max(r[1],r[4]) for r in rows) or any(a[0]>=b[0] for a,b in zip(rows,rows[1:])): raise ValueError('invalid data')
            if not rows or datetime.datetime.now(datetime.timezone.utc).timestamp()-rows[-1][0]>10800: raise ValueError('stale data')
            report['markets'][pair]={'scout':scout(rows),'backtest':backtest(rows)}
        except Exception as e: report['markets'][pair]={'blocked':str(e)}
    p=ROOT/'reports'; p.mkdir(exist_ok=True)
    with (p/'runs.jsonl').open('a') as f: f.write(json.dumps(report)+'\n')
    print(json.dumps(report,indent=2))
    if summary_path := os.environ.get('GITHUB_STEP_SUMMARY'):
        write_job_summary(report, summary_path)
if __name__=='__main__': main()
