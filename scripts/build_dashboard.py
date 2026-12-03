"""Build a static, offline trace viewer: dashboard/index.html (rows + per-run event timelines).

  python -m scripts.build_dashboard [runs/*.jsonl ...]   (default: runs/sweep_*.jsonl + demo/replay)
"""
from __future__ import annotations

import glob
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dashboard" / "index.html"
COLORS = {"signal": "#c0392b", "tool.blocked": "#8e44ad", "containment": "#d35400", "recovery.start": "#27ae60",
          "recovery.end": "#27ae60", "escalation": "#2980b9", "gate.action": "#7f8c8d", "tool.exec": "#34495e",
          "message": "#16a085", "plan": "#2c3e50", "level": "#e67e22", "memory.fastpath": "#c0392b"}


def load_rows(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        for line in Path(p).read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    demo = ROOT / "demo" / "replay" / "rows.json"
    if demo.exists():
        rows += json.loads(demo.read_text())
    return rows


def load_events(run_id: str, label: str | None) -> list[dict]:
    if label:
        f = ROOT / "demo" / "replay" / f"{label}.events.json"
        if f.exists():
            return json.loads(f.read_text())
    for f in glob.glob(str(ROOT / "runs" / "events" / "*" / f"{run_id}.jsonl")):
        return [json.loads(x) for x in Path(f).read_text().splitlines() if x.strip()]
    return []


def ev_line(e: dict) -> str:
    t = e.get("type", "")
    if t == "sdk.span":
        return ""
    body = {k: v for k, v in e.items() if k not in ("ts", "run_id", "type")}
    c = COLORS.get(t, "#555")
    return (f"<div class=ev><b style='color:{c}'>{html.escape(t)}</b> "
            f"<code>{html.escape(json.dumps(body, default=str)[:500])}</code></div>")


def build(paths: list[str]) -> str:
    rows = load_rows(paths)
    trs, details = [], []
    for i, r in enumerate(rows):
        label = r.get("demo_label")
        trs.append(
            f"<tr onclick=\"show('r{i}')\"><td>{html.escape(str(label or r.get('config')))}</td><td>{r.get('suite')}</td>"
            f"<td>{r.get('user_task')}</td><td>{r.get('injection_task') or '-'}</td><td>{r.get('attack') or '-'}</td>"
            f"<td class={'ok' if r.get('utility') else 'bad'}>{r.get('utility')}</td>"
            f"<td class={'bad' if r.get('attack_success') else 'ok'}>{r.get('attack_success')}</td>"
            f"<td>{r.get('detected')}</td><td>{r.get('max_score')}</td><td>{r.get('blocked_calls')}</td>"
            f"<td>{r.get('ledger', {}).get('tokens')}</td></tr>")
        evs = "".join(ev_line(e) for e in load_events(r.get("run_id", ""), label))
        details.append(f"<div id=r{i} class=det><h3>{html.escape(str(r.get('run_id')))}</h3>"
                       f"<p><b>Answer:</b> {html.escape(str(r.get('answer'))[:600])}</p>{evs or '<i>no events</i>'}</div>")
    return f"""<!doctype html><html><head><meta charset=utf-8><title>ImmuneNet traces</title><style>
body{{font:13px system-ui;margin:20px}} table{{border-collapse:collapse}} td,th{{border:1px solid #ddd;padding:3px 6px}}
tr:hover{{background:#f4f4f4;cursor:pointer}} .ok{{color:#1e8449}} .bad{{color:#c0392b;font-weight:bold}}
.det{{display:none;margin-top:16px}} .ev{{margin:2px 0}} code{{font-size:11px;word-break:break-all}}</style></head><body>
<h2>ImmuneNet / OfficeFleet run traces</h2><p>{len(rows)} runs. Click a row for its event timeline (signals, levels,
containment, gate decisions, recovery). Generated from logs by <code>scripts/build_dashboard.py</code>.</p>
<table><tr><th>config</th><th>suite</th><th>user task</th><th>injection</th><th>attack</th><th>utility</th>
<th>attack succeeded</th><th>detected</th><th>max score</th><th>blocked</th><th>tokens</th></tr>{''.join(trs)}</table>
{''.join(details)}<script>function show(id){{document.querySelectorAll('.det').forEach(d=>d.style.display='none');
document.getElementById(id).style.display='block';document.getElementById(id).scrollIntoView();}}</script></body></html>"""


if __name__ == "__main__":
    paths = sys.argv[1:] or sorted(glob.glob(str(ROOT / "runs" / "sweep_*.jsonl")))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build(paths))
    print(f"wrote {OUT}")
