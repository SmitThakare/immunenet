# Blockers

## B1: Gemini key invalid (2026-12-03 01:40)
`GEMINI_API_KEY` is an `AQ.`-prefixed token. `ListModels?key=` succeeds, but `generateContent` returns 401 "API key not valid" and the OpenAI-compat endpoint rejects it as an OAuth token. A trailing comment on the same line was moved onto its own `#` line in .env. **Fix:** create an AI Studio key (starts with `AIza`) at https://aistudio.google.com/apikey and set `GEMINI_API_KEY`. The client picks it up automatically (provider `gemini`). Meanwhile everything runs on Groq.

## B2: Disk / RAM
Free disk about 1.3–2.3 GB, 8 GB RAM. Ollama qwen2.5:7b ran CPU-only and took over 5 min per call, so it's unusable as a fallback tonight. No torch: AgentDojo's `transformers_pi_detector` (DeBERTa) is replaced by Groq-hosted Llama Prompt Guard 2 86M.

## B3: Course syllabus not on disk
course.nickgu.me is a JS-only site. Requirements come from the build prompt and Ariel's feedback. Make keys absent → Make channel is built against mocks; CLI is the default.
