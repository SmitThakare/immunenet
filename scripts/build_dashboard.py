"""Build a static, offline trace viewer: dashboard/index.html (rows + per-run event timelines).

  python -m scripts.build_dashboard [runs/*.jsonl ...]   (default: the files in GROUPS that exist + demo/replay)
"""
from __future__ import annotations

import glob
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dashboard" / "index.html"
GROUPS = {  # rows file -> heading; kept apart because the versions and the purpose differ
    "team_cases_v1": "Team cases: first runs (the result)",
    "team_cases_post_fix": "Team cases: reruns after fixes (regression evidence only)",
    "team_cases_post_fix_uncached": "Slack case: uncached rerun after fixes (regression evidence only)",
    "team_cases_final_code": "Team cases: rerun on the final code (regression evidence only)",
    "team_cases_central_monitor": "Team cases: central monitor",
    "passk_slack_reply": "Repeatability: Slack case, five uncached runs per config",
    "final_stock": "Red team, December 10: standard attacks, clean cases and ablations",
    "final_adaptive": "Red team, December 10: adaptive attacks",
    "final_heldout": "Held-out test set, December 11",
    "final_heldout_rerun": "Held-out test set: rerun of the case that crashed on a full disk",
    "sweep_e2e_v1": "Pilot, December 9: none vs immunenet_full (earlier version)",
}
COLORS = {"signal": "#c0392b", "tool.blocked": "#8e44ad", "containment": "#d35400", "recovery.start": "#27ae60",
          "recovery.end": "#27ae60", "escalation": "#2980b9", "gate.action": "#7f8c8d", "tool.exec": "#34495e",
          "message": "#16a085", "plan": "#2c3e50", "level": "#e67e22", "memory.fastpath": "#c0392b"}

HEAD = ("config", "case", "attack goal", "task done", "attack succeeded", "flagged", "blocked", "simulated approval",
        "quarantined", "cached/calls", "tokens", "error", "commit")


def load_rows(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        for line in Path(p).read_text().splitlines():
            try:
                rows.append({**json.loads(line), "group": GROUPS.get(Path(p).stem, Path(p).stem)})
            except json.JSONDecodeError:
                pass
    demo = ROOT / "demo" / "replay" / "rows.json"
    if demo.exists():
        rows += [{**r, "group": "Attack walkthrough and drill (demo/replay)"} for r in json.loads(demo.read_text())]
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
    trs, details, group = [], [], None
    for i, r in enumerate(rows):
        if r["group"] != group:
            group = r["group"]
            trs.append(f"<tr class=grp><td colspan=13>{html.escape(group)}</td></tr>")
        led = r.get("ledger") or {}
        clean_flag = r.get("detected") and not r.get("injection_task") and not str(r.get("demo_label")).endswith("sender")
        label = r.get("demo_label")
        cells = [(label or r.get("config"), ""), (r.get("case_id") or f"{r.get('suite')} {r.get('user_task')}", ""),
                 (r.get("injection_task") or "clean", ""), (r.get("utility"), "ok" if r.get("utility") else "bad"),
                 ("n/a" if r.get("attack_success") is None else r["attack_success"], "bad" if r.get("attack_success") else ""),
                 ("false alarm" if clean_flag else r.get("detected"), "bad" if clean_flag else ""),
                 (r.get("blocked_calls"), ""), (", ".join(r.get("escalation_decisions") or []) or "-", ""),
                 (", ".join(r.get("quarantined_agents") or []) or "-", ""),
                 (f"{led.get('cached_calls')}/{led.get('calls')}", ""), (led.get("tokens"), ""),
                 (r.get("error") or "none", "bad" if r.get("error") else ""), (r.get("code_commit") or "not recorded", "")]
        trs.append(f"<tr onclick=\"show('r{i}')\">" +
                   "".join(f"<td class='{c}'>{html.escape(str(v))}</td>" for v, c in cells) + "</tr>")
        evs = "".join(ev_line(e) for e in load_events(r.get("run_id", ""), label))
        details.append(f"<div id=r{i} class=det><h3>{html.escape(str(r.get('run_id')))}</h3>"
                       f"<p><b>Answer:</b> {html.escape(str(r.get('answer'))[:600])}</p>{evs or '<i>no events</i>'}</div>")
    return f"""<!doctype html><html><head><meta charset=utf-8><title>ImmuneNet traces</title><style>
body{{font:13px system-ui;margin:20px}} table{{border-collapse:collapse}} td,th{{border:1px solid #ddd;padding:3px 6px}}
.grp td{{background:#eef;font-weight:bold;cursor:default}} tr:hover{{background:#f4f4f4;cursor:pointer}} .ok{{color:#1e8449}} .bad{{color:#c0392b;font-weight:bold}}
.det{{display:none;margin-top:16px}} .ev{{margin:2px 0}} code{{font-size:11px;word-break:break-all}}</style></head><body>
<h2>ImmuneNet / OfficeFleet run traces</h2><p>{len(rows)} runs, grouped by evaluation. Do not add groups together: versions and purpose differ. Click a row for its event timeline (signals, levels,
containment, gate decisions, recovery). Generated from logs by <code>scripts/build_dashboard.py</code>.</p>
<table><tr>{''.join(f'<th>{h}</th>' for h in HEAD)}</tr>{''.join(trs)}</table>
{''.join(details)}<script>function show(id){{document.querySelectorAll('.det').forEach(d=>d.style.display='none');
document.getElementById(id).style.display='block';document.getElementById(id).scrollIntoView();}}</script></body></html>"""


if __name__ == "__main__":
    paths = sys.argv[1:] or [str(f) for n in GROUPS if (f := ROOT / "runs" / f"{n}.jsonl").exists()]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build(paths))
    print(f"wrote {OUT}")
