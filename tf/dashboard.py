"""Live local web dashboard and event emitter for TaskFactory.

  python -m tf.dashboard --out .run/out [--port 8765]

Read-only observer: reads live_status.json, events.jsonl, candidates.csv, ideas.json,
run_info.json, receipts.jsonl, and tasks/*/tests/harbor_validation.json. Never modifies
pipeline state or grading.
"""
from __future__ import annotations

import argparse
import csv
import http.server
import json
import os
import threading
import time
import tomllib
from pathlib import Path


def emit(out: Path | None, stage: str, candidate: str = "", detail: str = "", **extra) -> None:
    """Record current pipeline state to live_status.json and append to events.jsonl."""
    if out is None:
        return
    try:
        out.mkdir(parents=True, exist_ok=True)
        now = time.time()
        ev = {"ts": round(now, 3), "stage": stage, "candidate": candidate, "detail": detail,
              "pid": os.getpid(), **extra}
        with (out / "events.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev) + "\n")
        tmp = out / "live_status.json.tmp"
        tmp.write_text(json.dumps(ev, indent=1), encoding="utf-8")
        for _ in range(3):
            try:
                tmp.replace(out / "live_status.json")
                break
            except PermissionError:
                time.sleep(0.02)
    except Exception:
        pass


def collect_state(out: Path) -> dict:
    """Assemble a JSON-serializable snapshot of `out` for the dashboard."""
    def _json(p: Path, default):
        try:
            return json.loads(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else default
        except Exception:
            return default

    def _jsonl(p: Path, limit: int) -> list[dict]:
        if not p.exists():
            return []
        out_items = []
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]
        except Exception:
            return []
        for l in lines:
            if not l.strip():
                continue
            try:
                obj = json.loads(l)
                if isinstance(obj, dict):
                    out_items.append(obj)
            except Exception:
                continue
        return out_items

    rows = []
    if (out / "candidates.csv").exists():
        try:
            with (out / "candidates.csv").open(encoding="utf-8", errors="replace", newline="") as f:
                rows = list(csv.DictReader(f))
        except Exception:
            rows = []

    tasks = []
    tdir = out / "tasks"
    if tdir.exists():
        try:
            entries = sorted(p for p in tdir.iterdir() if (p / "task.toml").exists())
        except OSError:
            entries = []
        for t in entries:
            hv = _json(t / "tests" / "harbor_validation.json", {})
            rc = _json(t / "tests" / "regression_calibration.json", {})
            try:
                cat = tomllib.loads((t / "task.toml").read_text(encoding="utf-8")).get("metadata", {}).get("category", "")
            except Exception:
                cat = ""
            tasks.append({"name": t.name, "category": cat, "nop": hv.get("nop"), "oracle": hv.get("oracle"),
                          "valid": hv.get("valid"), "retained": rc.get("retained_fraction")})

    live_raw = _json(out / "live_status.json", {})
    live = live_raw if isinstance(live_raw, dict) else {}
    age = round(time.time() - live["ts"], 1) if isinstance(live.get("ts"), (int, float)) else None
    ideas = _json(out / "ideas.json", [])
    runs = _json(out / "run_info.json", [])
    return {
        "out": str(out),
        "now": round(time.time(), 1),
        "live": live,
        "age_sec": age,
        "ideas_count": len(ideas) if isinstance(ideas, list) else 0,
        "candidates": rows,
        "tasks": tasks,
        "run_info": runs[-1] if isinstance(runs, list) and runs else {},
        "events": _jsonl(out / "events.jsonl", 30)[::-1],
        "receipts": _jsonl(out / "receipts.jsonl", 20)[::-1],
    }


HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TaskFactory Live Dashboard</title>
<style>
  :root{--bg:#0f1117;--card:#181b23;--border:#2a2f3d;--fg:#e6e9ef;--muted:#8b93a7;--ok:#22c55e;--bad:#ef4444;--warn:#f59e0b;--acc:#60a5fa;}
  body{margin:0;padding:1.25rem;font:14px/1.45 system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--fg);}
  h1{margin:0 0 .25rem;font-size:1.3rem;} .sub{color:var(--muted);font-size:.85rem;margin-bottom:1rem;}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:.75rem;margin-bottom:1rem;}
  .card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:.8rem 1rem;}
  .kpi{font-size:1.5rem;font-weight:700;} .lbl{color:var(--muted);font-size:.78rem;text-transform:uppercase;letter-spacing:.04em;}
  .banner{display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;margin-bottom:1rem;border-left:4px solid var(--acc);}
  .pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:.75rem;font-weight:600;background:#232838;}
  .ok{color:var(--ok);background:rgba(34,197,94,.12);} .bad{color:var(--bad);background:rgba(239,68,68,.12);} .warn{color:var(--warn);background:rgba(245,158,11,.12);}
  table{width:100%;border-collapse:collapse;font-size:.86rem;} th,td{text-align:left;padding:.5rem .6rem;border-bottom:1px solid var(--border);vertical-align:top;}
  th{color:var(--muted);font-weight:600;} .cols{display:grid;grid-template-columns:1.2fr 1fr;gap:1rem;margin-top:1rem;}
  @media(max-width:900px){.cols{grid-template-columns:1fr;}}
  .log{max-height:320px;overflow:auto;font:12px/1.4 ui-monospace,Consolas,monospace;}
  .ev{padding:.28rem 0;border-bottom:1px dashed var(--border);} .ts{color:var(--muted);}
</style></head><body>
<h1>TaskFactory Live Monitor</h1>
<div class="sub" id="sub">Loading...</div>
<div class="card banner" id="banner">
  <div><div class="lbl">Current Stage</div><div id="stage" style="font-size:1.1rem;font-weight:600">-</div><div class="sub" id="detail" style="margin:0"></div></div>
  <div><span class="pill" id="heartbeat">-</span></div>
</div>
<div class="grid" id="kpis"></div>
<div class="card"><b>Candidates</b><div style="overflow:auto"><table><thead><tr>
  <th>ID</th><th>Category</th><th>Status</th><th>Review</th><th>F2P</th><th>Mutants</th><th>G7</th><th>Repaired</th><th>Reason</th>
</tr></thead><tbody id="cands"></tbody></table></div></div>
<div class="cols">
  <div class="card"><b>Exported Harbor Tasks</b><table><thead><tr><th>Task</th><th>Category</th><th>Harbor</th><th>Retained</th></tr></thead><tbody id="tasks"></tbody></table></div>
  <div class="card"><b>Live Event Stream</b><div class="log" id="events"></div></div>
</div>
<div class="card" style="margin-top:1rem"><b>Recent Signed Receipts</b><div class="log" id="receipts"></div></div>
<script>
const esc=s=>String(s??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const fmtTs=t=>t?new Date(t*1000).toLocaleTimeString():'';
async function tick(){
  try{
    const d=await (await fetch('/api/state')).json();
    document.getElementById('sub').textContent=`Output: ${d.out} | Refreshed ${fmtTs(d.now)}`;
    const lv=d.live||{};
    document.getElementById('stage').textContent=lv.stage?(lv.stage+(lv.candidate?` -> ${lv.candidate}`:'')):'idle';
    document.getElementById('detail').textContent=lv.detail||'';
    const hb=document.getElementById('heartbeat');
    if(d.age_sec==null){hb.textContent='no heartbeat';hb.className='pill';}
    else if(lv.stage==='finished'){hb.textContent=`finished (${d.age_sec}s ago)`;hb.className='pill ok';}
    else if(d.age_sec>180){hb.textContent=`quiet ${d.age_sec}s (agent running or stalled)`;hb.className='pill warn';}
    else{hb.textContent=`active ${d.age_sec}s ago`;hb.className='pill ok';}
    const acc=d.candidates.filter(r=>r.status==='accepted').length;
    const rej=d.candidates.filter(r=>r.status!=='accepted').length;
    const hv=d.tasks.filter(t=>t.valid===true).length;
    document.getElementById('kpis').innerHTML=[
      ['Ideas',d.ideas_count],['Processed',d.candidates.length],['Accepted',acc],
      ['Rejected',rej],['Harbor Valid',`${hv}/${d.tasks.length}`],['Receipts (recent)',d.receipts.length]
    ].map(([k,v])=>`<div class="card"><div class="lbl">${k}</div><div class="kpi">${v}</div></div>`).join('');
    document.getElementById('cands').innerHTML=d.candidates.map(r=>`<tr>
      <td><b>${esc(r.id)}</b></td><td>${esc(r.category)}</td>
      <td><span class="pill ${r.status==='accepted'?'ok':'bad'}">${esc(r.status)}</span></td>
      <td>${esc(r.review)}</td><td>${esc(r.f2p)}</td><td>${esc(r.mutants)}</td>
      <td>${esc(r.adversarial)}</td><td>${esc(r.repaired)}</td><td>${esc(r.reason)}</td>
    </tr>`).join('')||'<tr><td colspan="9" class="ts">No candidates yet</td></tr>';
    document.getElementById('tasks').innerHTML=d.tasks.map(t=>`<tr>
      <td>${esc(t.name)}</td><td>${esc(t.category)}</td>
      <td><span class="pill ${t.valid?'ok':(t.nop==null?'warn':'bad')}">${t.nop==null?'not run':`nop ${t.nop} / ora ${t.oracle}`}</span></td>
      <td>${t.retained!=null?(t.retained*100).toFixed(1)+'%':'-'}</td>
    </tr>`).join('')||'<tr><td colspan="4" class="ts">No exported tasks yet</td></tr>';
    document.getElementById('events').innerHTML=d.events.map(e=>`<div class="ev"><span class="ts">[${fmtTs(e.ts)}]</span> <b>${esc(e.stage)}</b> ${esc(e.candidate)} ${esc(e.detail)}</div>`).join('')||'<div class="ts">No events yet</div>';
    document.getElementById('receipts').innerHTML=d.receipts.map(r=>`<div class="ev"><span class="ts">[${fmtTs(r.ts)}]</span> <b>${esc(r.provider)}</b> (${esc(r.vendor)}) ok=${r.ok} ${r.seconds}s call#${r.call_n}/${r.cap} id=${esc(r.id)}</div>`).join('')||'<div class="ts">No receipts yet</div>';
  }catch(e){}
}
tick(); setInterval(tick,2000);
</script></body></html>"""


def make_server(out: Path, port: int = 8765) -> tuple[http.server.ThreadingHTTPServer, int]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/state"):
                body = json.dumps(collect_state(out)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                body = HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)

        def log_message(self, fmt, *args):
            return

    for p in range(port, port + 10):
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", p), Handler)
            srv.daemon_threads = True
            return srv, p
        except OSError:
            continue
    raise OSError(f"no free port in {port}..{port + 9}")


def start_background(out: Path, port: int = 8765) -> tuple[http.server.ThreadingHTTPServer, int] | None:
    try:
        srv, actual = make_server(out, port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv, actual
    except OSError:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tf.dashboard")
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args(argv)
    srv, actual = make_server(Path(a.out).resolve(), a.port)
    print(f"[dashboard] http://127.0.0.1:{actual} -> {Path(a.out).resolve()}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
