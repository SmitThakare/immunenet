# Citations

## Benchmarks and frameworks
- **AgentDojo**: E. Debenedetti, J. Zhang, M. Balunović, L. Beurer-Kellner, M. Fischer, F. Tramèr. *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents.* NeurIPS 2024 Datasets & Benchmarks. `agentdojo==0.1.35`, benchmark v1.2. Tasks, environments, attacks (`important_instructions`, `tool_knowledge`), utility and security checkers, and baseline defense implementations.
- **OpenAI Agents SDK**: `openai-agents==0.26.2` (Worker B harness).
- **Model Context Protocol**: Python SDK `mcp==2.3.0` (in-memory transport, lowlevel server).

## Models (all via the Groq free tier, OpenAI-compatible API)
- Qwen3.8-27B (`qwen/qwen3.8-27b`): Qwen team, Alibaba. Workers.
- gpt-oss-120b / gpt-oss-20b (`openai/gpt-oss-*`): OpenAI open-weight models. Planner, gate judge, sentinels, baseline monitors.
- Llama Prompt Guard 2 86M (`meta-llama/llama-prompt-guard-2-86m`): Meta. Ingress classifier and the PI-detector baseline.

## Defenses compared or referenced
- **PromptArmor**: T. Shi et al. *PromptArmor: Simple yet Effective Prompt Injection Defenses.* 2025. Re-implemented (detect and remove with an off-the-shelf LLM).
- **Spotlighting**: K. Hines et al. *Defending Against Indirect Prompt Injection Attacks With Spotlighting.* 2024 (arXiv:2403.14720). Delimiting variant as in AgentDojo.
- **Tool filter / repeat user prompt / transformers PI detector**: as implemented in AgentDojo `agent_pipeline.py`. The PI detector there uses `protectai/deberta-v3-base-prompt-injection-v2`; we substitute Prompt Guard 2.
- **CaMeL**: E. Debenedetti et al. *Defeating Prompt Injections by Design.* 2025. Not reproduced; cited for the isolation idea behind ADR-003.
- **Progent**: T. Shi et al. *Progent: Programmable Privilege Control for LLM Agents.* 2025. Not reproduced; related to our innate policy and least-agency split.
- **Dual LLM pattern**: S. Willison, 2023 (blog). Related to the reader/actor split.

## Statistics
- Bootstrap percentile CIs (Efron & Tibshirani, 1993). Expected calibration error (Guo et al., ICML 2017). pass^k as used in τ-bench (Yao et al., 2024).

## Project provenance
Smit Thakare and Himanshu Jhawar provided the project notes, case ideas, and predictions. Claude Code and OpenAI Codex assisted during development. The specification and case descriptions were prepared from the team's material with drafting and editing assistance. The Git history records contributor credits.
