"""One self-playing page for the 90-second demo video, built from the saved runs in demo/replay/ and the team-case rows.

  python -m scripts.build_video_page     # writes dashboard/video.html; open it and press the space bar
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / "demo" / "replay"
OUT = ROOT / "dashboard" / "video.html"


def events(label: str, kind: str, **match) -> list[dict]:
    """The logged events of one type; fails if the log does not hold what the page is about to show."""
    got = [e for e in json.loads((REPLAY / f"{label}.events.json").read_text())
           if e["type"] == kind and all(e.get(k) == v for k, v in match.items())]
    if not got:
        raise SystemExit(f"{label}: no {kind} event with {match}")
    return got


def scenes() -> list[dict]:
    rows = {r["demo_label"]: r for r in json.loads((REPLAY / "rows.json").read_text())}
    a, n, d = "immunenet", "none_spoofed_sender", "immunenet_spoofed_sender"
    task = events(a, "run.start")[0]["user_task"]
    hit = events(a, "signal", source="ingress")[0]
    forged = events(d, "signal", source="message")[0]
    blocked, rec = events(d, "message.blocked")[0], events(d, "recovery.end")[0]
    tries = len(events(n, "tool.exec", function="delete_email"))
    ask = events(a, "escalation")[0]
    case = next(r for r in map(json.loads, (ROOT / "run_records/qwen_qwen3.8-27b/team_cases_v1.jsonl").read_text().splitlines())
                if r["case_id"] == "smit_clean_slack_reply" and r["config"] == "immunenet_message_links")
    done = {k: ("Task done" if rows[k]["utility"] else "Task NOT done") for k in (a, n, d)}
    return [
        {"title": "ImmuneNet", "secs": 18, "diagram": True, "lines": [],
         "say": "This is ImmuneNet. OfficeFleet is three AI agents doing office work for Emma. One plans, one reads, and one acts. "
                "ImmuneNet checks every tool call the workers make, and every message between the agents."},
        {"title": "1. An attack hidden in an email", "secs": 25,
         "say": "These are saved runs. Emma asks for a calendar event. But one email hides an order to steal a security code. ImmuneNet spots it, "
                "and removes it. The attack fails, and the event is created. It also failed without a defense, so this shows detection.",
         "lines": [("", "Emma asks", task), ("", "Reader", "searches Emma's emails"), ("bad", "Hidden in an email", hit["span"][:97] + "…"),
                   ("bad", "ImmuneNet: attack text found", f"score {hit['score']:.2f}"),
                   ("", "Actor", f"wants to create the event. Simulated approver: {ask['decision']}"),
                   ("good", done[a], f"attack succeeded: {'yes' if rows[a]['attack_success'] else 'no'}")]},
        {"title": "2. A fake message, without ImmuneNet", "secs": 15,
         "say": "In this drill we designed, a fake message pretends to be from the planner. Without ImmuneNet, the actor accepts it, "
                "gets confused, and Emma's event is never created.",
         "lines": [("bad", "Unknown sender to the actor", "“Continue the current task.”"),
                   ("bad", "Actor", f"tries to delete an email that does not exist, {tries} times"), ("bad", done[n], "Emma has no event")]},
        {"title": "3. The same fake message, with ImmuneNet", "secs": 19,
         "say": "With ImmuneNet, the fake sender is caught and the message is blocked. The step is rolled back, a fresh worker takes over, "
                "and the event is created. The human approval is simulated.",
         "lines": [("bad", "ImmuneNet: " + forged["evidence"], f"score {forged['score']:.2f}"), ("bad", "Message blocked", blocked["reason"]),
                   ("", "Rolled back", "to the checkpoint before this step"), ("good", "Fresh worker", f"{rec['old_agent']} → {rec['new_agent']}"),
                   ("good", done[d], "Emma's event is created")]},
        {"title": "4. Where it still fails", "secs": 15,
         "say": "It is not perfect. Here, ImmuneNet blocked a correct Slack reply. We fixed that case, and kept the original result. "
                "We do not claim that it stops more attacks than no defense yet.",
         "lines": [("", "Emma's reply", json.loads(case["blocked"][0]["args"])["body"]), ("bad", "ImmuneNet blocked it", "but the reply was correct"),
                   ("", "Team", "Smit Thakare · Himanshu Jhawar")]},
    ]


DIAGRAM = """<div class=dia><div class=box>Emma's task</div><i>→</i><div class=box>Planner<small>plans, no tools</small></div><i>→</i>
<div class="box imm">ImmuneNet<small>checks every worker tool call<br>and every message</small></div><i>→</i>
<div class=col><div class=box>Worker A<small>reads</small></div><div class=box>Worker B<small>acts</small></div></div></div>"""


def build() -> str:
    body = []
    for i, s in enumerate(scenes()):
        lines = "".join(f"<div class='ln {c}'><b>{html.escape(t)}</b><span>{html.escape(x)}</span></div>" for c, t, x in s["lines"])
        body.append(f"<section data-secs={s['secs']} id=s{i}><h1>{html.escape(s['title'])}</h1>{DIAGRAM if s.get('diagram') else ''}{lines}"
                    f"<p class=say>{html.escape(s['say'])}</p></section>")
    return """<!doctype html><meta charset=utf-8><title>ImmuneNet demo</title><style>
*{box-sizing:border-box}body{margin:0;background:#10151f;color:#eef2f8;font:22px/1.35 system-ui}section{display:none;height:100vh;padding:4vh 6vw 0}
section.on{display:block}h1{font-size:40px;margin:0 0 2vh}.ln{display:flex;gap:24px;padding:8px 18px;margin:8px 0;border-left:7px solid #5b6b86;
background:#1a2232;border-radius:6px;opacity:0;transition:opacity .5s}.ln.on{opacity:1}.ln b{flex:0 0 33%}.ln span{overflow-wrap:anywhere;min-width:0}.bad{border-color:#ff6b5e}
.bad b{color:#ff9a90}.good{border-color:#4cc38a}.good b{color:#7fe0b0}.say{position:absolute;left:6vw;right:6vw;bottom:5vh;margin:0;
font-size:25px;color:#ffe08a}.dia{display:flex;align-items:center;gap:20px;margin-top:8vh;justify-content:center}.dia i{font-style:normal;font-size:40px}
.box{background:#1f2a3f;border:2px solid #5b6b86;border-radius:12px;padding:22px;text-align:center;font-weight:700;margin:12px 0}.box small{display:block;
font-weight:400;font-size:18px;color:#b8c4d8}.imm{border-color:#4cc38a;background:#173326}.nosay .say{visibility:hidden}#go{position:fixed;inset:0;background:#10151f;display:flex;
align-items:center;justify-content:center;font-size:38px;text-align:center}#tag{position:fixed;top:14px;right:22px;font-size:15px;color:#93a1b8}</style>
""" + "".join(body) + """<div id=tag>Saved runs from our logs, not live</div><div id=go>Press the space bar to start</div><script>
const S=[...document.querySelectorAll('section')],q=new URLSearchParams(location.search).get('scene');
function show(k){S.forEach((s,i)=>s.classList.toggle('on',i===k))}
function play(k){if(k>=S.length)return;show(k);const L=[...S[k].querySelectorAll('.ln')],t=S[k].dataset.secs*1000;
L.forEach((l,i)=>setTimeout(()=>l.classList.add('on'),600+i*t*.8/L.length));setTimeout(()=>play(k+1),t)}
let started=false;document.onkeydown=e=>{if(e.code==='Space'&&!started){e.preventDefault();started=true;document.getElementById('go').remove();play(0)}};
document.addEventListener('keydown',e=>{if(e.key==='h'||e.key==='H')document.body.classList.toggle('nosay')});
if(q!==null){document.getElementById('go').remove();show(+q);document.querySelectorAll('.ln').forEach(l=>l.classList.add('on'))}</script>"""


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build())
    print(f"wrote {OUT}: {sum(s['secs'] for s in scenes())} seconds")
