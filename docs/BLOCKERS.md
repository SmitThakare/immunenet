# Blockers

## B1: Gemini key invalid (2026-12-03 01:40)
`GEMINI_API_KEY` is an `AQ.`-prefixed token. `ListModels?key=` succeeds, but `generateContent` returns 401 "API key not valid" and the OpenAI-compat endpoint rejects it as an OAuth token. A trailing comment on the same line was moved onto its own `#` line in .env. **Fix:** create an AI Studio key (starts with `AIza`) at https://aistudio.google.com/apikey and set `GEMINI_API_KEY`. The client picks it up automatically (provider `gemini`). Meanwhile everything runs on Groq.

## B2: Disk / RAM
Free disk about 1.3–2.3 GB, 8 GB RAM. Ollama qwen2.5:7b ran CPU-only and took over 5 min per call, so it's unusable as a fallback tonight. No torch: AgentDojo's `transformers_pi_detector` (DeBERTa) is replaced by Groq-hosted Llama Prompt Guard 2 86M.

## B3: Course syllabus not on disk
course.nickgu.me is a JS-only site. Requirements come from the build prompt and Ariel's feedback. Make keys absent → Make channel is built against mocks; CLI is the default.

## B4: Groq free-tier DAILY token caps (2026-12-03 02:00), the binding constraint on eval size
Source: https://console.groq.com/docs/rate-limits (free table, attribution inferred): qwen/qwen3.8-27b, openai/gpt-oss-120b,
openai/gpt-oss-20b = 30 RPM / 1K RPD / 8K TPM / **200K TPD**; llama-prompt-guard-2-86m 15K TPM / 500K TPD;
gpt-oss-safeguard-20b 2K TPM. "Cached tokens do not count towards your rate limits."
A `none` run costs about 5.5K worker tokens, so the worker model allows about 35 task-runs per day across ALL configs.
**Impact:** tonight's sample is small; every table states n and CIs. **Fix:** a valid Gemini AI Studio key
(`AIza...`) and/or another free OpenAI-compatible provider key; `WORKER_MODEL=gemini:<model>` in .env switches
workers with no code change (then rerun with `make eval`).

**Update 02:40:** qwen3.8-27b TPD exhausted (Used 199,937 / 200,000). The window is rolling: capacity returns as
calls from ~00:30–02:40 age out. Consequence: **no valid E2E rows on the fixed code yet** (D10, D12). Monitor-tier
models (gpt-oss-20b/120b) have separate quotas and were used for the component gate rerun.

## B5: E2E results not yet measured on the shipped code (resolved December 9 and 10, see RESULTS §1 and §1c)
Needs ~60–80K worker tokens for `none` + `immunenet_full` on sample v1 (10 attacked + 6 clean per config is more;
the sweep interleaves configs so a partial run is still paired). Command in docs/MORNING_BRIEF.md.
