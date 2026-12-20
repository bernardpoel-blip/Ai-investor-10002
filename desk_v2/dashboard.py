"""Private localhost dashboard. Never bind this directly to a public interface."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import html,json,secrets,threading,time,urllib.parse
from coordinator import scan,nightly,stop,approve
from engine import ROOT
def e(x):return html.escape(str(x),quote=True)
def render(s,j,token):
    rows=[]
    for k,v in sorted(s['snapshots'].items()):
        if '/' not in k:continue
        rows.append(f"<tr><td>{e(k)}</td><td>€ {v['close_eur']:,.5f}</td><td>{e(v['regime'])}</td><td>{e(v['signal'] or 'Geen')}</td><td>{e(v['bar_end'])}</td></tr>")
    errors=''.join(f"<li>{e(k)}: {e(v)}</li>" for k,v in s['errors'].items())
    external=''.join(f"<li><b>{e(k)}</b> — {e(v['status'])}: {e(v.get('reason') or str(len(v.get('data',[])))+' publieke records')}</li>" for k,v in s['external'].items())
    log=''.join(f"<tr><td>{e(a['timestamp'])}</td><td>{e(a['kind'])}</td><td>{e(a.get('pair','—'))}</td><td>{e(a.get('reason',a.get('regime','')))}</td></tr>" for a in j)
    reports=[]
    try:
        validation=json.loads((ROOT/'reports/validation.json').read_text())
        for pair,data in validation['markets'].items():
            for r in data.get('periods',[]):
                reports.append(f"<tr><td>{e(pair)}</td><td>{e(r['test_start'][:10])} / {e(r['test_end'][:10])}</td><td>{r['return_pct']:.2f}%</td><td>{r['benchmark_pct']:.2f}%</td><td>{r['drawdown_pct']:.2f}%</td><td>{r['trades']}</td><td>{'Geslaagd' if r['passed'] else 'Geblokkeerd'}</td></tr>")
    except (OSError,ValueError,KeyError):pass
    portfolio=[]
    try:
        combined=json.loads((ROOT/'reports/portfolio-validation.json').read_text())
        for r in combined['periods']:
            portfolio.append(f"<tr><td>{e(r['test_start'][:10])} / {e(r['test_end'][:10])}</td><td>{r['return_pct']:.2f}%</td><td>{r['benchmark_pct']:.2f}%</td><td>{r['drawdown_pct']:.2f}%</td><td>{r['trades']}</td><td>Geblokkeerd</td></tr>")
    except (OSError,ValueError,KeyError):pass
    return f"""<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="60"><title>AI Trading Desk · Bernard</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#0b111b;color:#e3eaf5;font:15px system-ui,sans-serif}}main{{max-width:1180px;margin:auto;padding:28px 20px 60px}}header{{display:flex;justify-content:space-between;align-items:center;gap:12px;border-bottom:1px solid #253140;padding-bottom:18px}}h1{{font-size:clamp(23px,4vw,36px);margin:0;font-weight:650;letter-spacing:-.7px}}h2{{font-size:19px;margin:0 0 15px}}p{{color:#a7b6c8;line-height:1.55}}small{{color:#9eafbf}}.status{{color:#f9c378;background:#30251a;border:1px solid #704f24;border-radius:20px;padding:8px 14px;white-space:nowrap;font-size:12px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:20px 0}}.tile,section{{border:1px solid #273547;border-radius:12px;background:#131d2b;padding:18px}}.value{{font-size:27px;font-weight:650;margin-top:8px;font-variant-numeric:tabular-nums}}section{{margin:14px 0;overflow:auto}}table{{border-collapse:collapse;width:100%;text-align:left;font-size:13px}}th,td{{padding:10px 12px;border-bottom:1px solid #273547;white-space:nowrap}}th{{color:#93aabd;font-size:12px}}li{{margin:9px 0;color:#b9c9dc;overflow-wrap:anywhere}}button{{border:1px solid #9a4443;color:#ffdddd;background:#592f34;padding:11px 16px;border-radius:8px;font:inherit;cursor:pointer}}.warn{{color:#f9c378}}a{{color:#8ed7d0}} @media(max-width:600px){{header{{align-items:flex-start;flex-direction:column}}main{{padding:18px 12px}}}}
</style><main><header><div><small>BERNARD · AI INVESTOR</small><h1>Trading Desk</h1></div><span class="status">PAPER ONLY · GATE GESLOTEN</span></header>
<p>Lokale simulator. Laatste scan: {e(s['last_scan'] or 'Nog niet gescand')}. Koersen zijn afgesloten candles, geen uitvoerbare quotes.</p>
<div class="grid"><div class="tile"><small>Fictief vermogen</small><div class="value">€{s['equity']:.2f}</div></div><div class="tile"><small>P&amp;L sinds start</small><div class="value">€{s['equity']-250:+.2f}</div></div><div class="tile"><small>Open posities</small><div class="value">{len(s['positions'])}</div></div><div class="tile"><small>Shield</small><div class="value warn">GEBLOKKEERD</div></div></div>
<section><h2>Risicobewaking</h2><p>Max. 0,5% per trade · 3% dagverlies · 15% drawdown · geen leverage. Noodstop: {'ACTIEF' if s['user_halt'] else 'stand-by'}. Lab heeft geen gevalideerde strategie vrijgegeven; geen nieuwe orders mogelijk.</p><form method="post" action="/halt"><input type="hidden" name="token" value="{e(token)}"><button>Noodstop activeren</button></form></section>
<section><h2>Marktmonitor · Kraken</h2><table><thead><tr><th>Markt / timeframe</th><th>Slotkoers</th><th>Regime</th><th>Signaal</th><th>Candle einde (UTC)</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan="5">Wacht op de eerste scan.</td></tr>'}</tbody></table><ul>{errors}</ul></section>
<section><h2>Andere markten</h2><ul>{external or '<li>Nog geen scan.</li>'}</ul></section>
<section><h2>Lab · gezamenlijke Kraken-portefeuille</h2><p>Vier EUR spotparen op één fictieve €250-rekening, vergeleken met een gelijkgewogen passieve benchmark; kosten geschat. Niet gevalideerd voor 60m of andere markten.</p><table><thead><tr><th>Periode UTC</th><th>Strategie</th><th>Benchmark</th><th>Drawdown</th><th>Trades</th><th>Gate</th></tr></thead><tbody>{''.join(portfolio) or '<tr><td colspan="6">Nog geen test.</td></tr>'}</tbody></table></section><section><h2>Lab · individuele validatie</h2><p>Onafhankelijke tests per markt. Kosten en slippage zijn schattingen. Geen gezamenlijke portefeuilletest; geen live-validatie.</p><table><thead><tr><th>Markt</th><th>Testperiode (UTC)</th><th>Strategie</th><th>Buy &amp; hold</th><th>Drawdown</th><th>Trades</th><th>Gate</th></tr></thead><tbody>{''.join(reports) or '<tr><td colspan="7">Geen validatiebestand.</td></tr>'}</tbody></table></section>
<section><h2>Journal · laatste gebeurtenissen</h2><table><thead><tr><th>Tijd (UTC)</th><th>Agentactie</th><th>Markt</th><th>Reden</th></tr></thead><tbody>{log or '<tr><td colspan="4">Geen gebeurtenissen.</td></tr>'}</tbody></table></section>
</main></html>"""
def serve(ledger):
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!='/':self.send_error(404);return
            body=render(ledger.get(),ledger.recent(),token).encode()
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def do_POST(self):
            if self.path!='/halt' or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):self.send_error(403);return
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<4096:raise ValueError()
                data=urllib.parse.parse_qs(self.rfile.read(n).decode())
                if not secrets.compare_digest(data.get("token",[""])[0],token):raise ValueError()
            except Exception:self.send_error(403);return
            stop(ledger);self.send_response(303);self.send_header("Location","/");self.end_headers()
    def work():
        while True:
            try:scan(ledger);nightly(ledger)
            except Exception as exc:ledger.change(lambda _: [{"kind":"ERROR","reason":type(exc).__name__}])
            time.sleep(ledger.cfg["scan_seconden"])
    server=ThreadingHTTPServer(("127.0.0.1",8765),Handler)
    threading.Thread(target=work,daemon=True).start()
    print("Private dashboard: http://127.0.0.1:8765",flush=True)
    server.serve_forever()
