# Overnight decisions (for Smit + Himanshu to review)

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | Build in `Project/` as a new nested git repo, porting ideas from `../Final Project` (M1) | Continue in `Final Project` | The prompt said "this folder". M1 used claude-agent-sdk (paid) as worker 2, while tonight's brief requires the openai-agents SDK on free tier. M1 has no commits, so nothing is lost. |
| D2 | All roles on Groq: workers `qwen/qwen3.8-27b`; sentinels `openai/gpt-oss-20b` + `llama-prompt-guard-2-86m`; planner and gate judge `openai/gpt-oss-120b` | Gemini workers (key invalid); Ollama (too slow on 8 GB) | The only working free provider. Worker family (Qwen) differs from sentinel/judge family (gpt-oss): ADR-002. |
| D3 | AgentDojo `transformers_pi_detector` → Prompt Guard 2 via Groq | install torch | Disk/RAM. Labelled as a substitution in results. |
| D4 | AgentDojo defenses re-implemented as OfficeFleet hooks (mirroring the agentdojo source), not as AgentDojo's single-agent pipeline | stock pipeline | "Same models, tools, tasks, permissions" for every config. Stock single-agent `none` is also run as a reference row. |
| D6 | E2E sample v1 = 6 workspace + 4 slack attacked pairs + 6 clean tasks (evals/samples/), fixed before results | random sample | quota allows only about 35 worker runs/day; coverage of attacker-goal categories gives more information per run than a random draw. Component evals (ground-truth replays) provide the large-n detection numbers |
| D7 | No local-model worker replicate | Ollama qwen2.5:1.5b as an unlimited worker | Probe (runs/local_probe.jsonl): 38 s/run but empty contracts and placeholder tool args, utility fails. The 7B runs CPU-only at over 5 min/call on 8 GB. Groq only, with ~80K worker tokens reserved for Smit's daytime runs |
