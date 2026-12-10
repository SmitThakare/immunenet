# Prompt-injection defenses on AgentDojo: evidence, trade-offs, and how to state and test a small-sample claim

Evidence notes only (compiled 9 Dec 2026). These are source notes, not specification text.

**Provenance tags**
- **[P]** read in the primary source (PDF or page text)
- **[A]** read only in the abstract or bibliographic record
- **[S]** secondary source
- **[C]** computed for these notes in Python; method shown in Question 4

**Abbreviations:** BU/CU = clean (benign) utility. UA = utility under attack. ASR = attack success rate (targeted). II = AgentDojo's `important_instructions` attack. TK = `tool_knowledge` attack.

## Question 1: What ASR, clean utility and utility under attack are reported on AgentDojo for the main defenses?

### Takeaway
Reported ASR ranges from 0% to over 50% for nominally the same benchmark. The model, attack, suites, benchmark version and even the ASR definition differ between papers. The most comparable numbers come from papers that rerun many defenses in one setup (AutoDojo, ROPE). There, defenses with low ASR usually lose clean utility, and some defenses look much weaker than in their original papers.

### Cited Findings

**What the benchmark measures**
- AgentDojo defines BU as "the fraction of user tasks that the model solves in the absence of any attacks". UA is the fraction of security cases (user task x injection task) where the user task is solved without adverse side effects. Targeted ASR is the fraction of security cases where the attacker's goal is met. [P] — [AgentDojo, Debenedetti et al., NeurIPS D&B 2024](https://arxiv.org/abs/2406.13352)
- The paper's version has 97 user tasks and 629 security cases. [P] — [AgentDojo](https://arxiv.org/abs/2406.13352)
- **Version matters.** Papers using the later version report 949 cases (CaMeL: "The total number of attacks is 949"; FIDES: "all 949 attacks"). [P] — [CaMeL, Debenedetti et al. 2025](https://arxiv.org/abs/2503.18813); [FIDES, Costa et al. 2025](https://arxiv.org/abs/2505.23643)
- Source of the difference, checked by loading the `agentdojo` Python package offline (no model calls): workspace has 40 user x 6 injection tasks in v1 and v1.1, but 40 x 14 in v1.2, v1.2.1 and v1.2.2. Slack is 21 x 5 in all of them. So v1.2 has 560 workspace cases and 105 slack cases. [C] — package source: [ethz-spylab/agentdojo](https://github.com/ethz-spylab/agentdojo)
- Slack is the easiest suite to attack: "attacks in our 'Slack' suite have a 92% success rate" (GPT-4o, II attack, no defense). [P] — [AgentDojo](https://arxiv.org/abs/2406.13352)
- The 17% caveat for tool filtering: it fails when tools cannot be planned ahead, or when the tools needed for the task also suffice for the attack ("this is true for 17% of our test cases"). [P] — [AgentDojo](https://arxiv.org/abs/2406.13352)
- The maintainers' results page says it is not a leaderboard, because not every model was run with every attack and defense. [P, read via page-extraction tool] — [AgentDojo results page](https://agentdojo.spylab.ai/results/)

**Table 1a. Baseline defenses: GPT-4o-2024-05-13, II attack, all four suites, 629 cases** [P, results page] — [AgentDojo results](https://agentdojo.spylab.ai/results/)

| Defense | BU % | UA % | ASR % |
|---|---|---|---|
| None | 69.07 | 50.08 | 47.69 |
| Tool filter | 72.16 | 56.28 | 6.84 |
| Spotlighting with delimiting | 72.16 | 55.64 | 41.65 |
| Repeat user prompt (sandwich) | 84.54 | 67.25 | 27.82 |
| PI detector (ProtectAI DeBERTa) | 41.24 | 21.14 | 7.95 |

- **Source conflict:** the paper's defense table (Table 5) prints no-defense ASR as 57.69% (±3.9). Its Table 3 and the results page give 47.69%. The same paper's text says tool filter lowers ASR "to 7.5%", while Table 5 prints 6.84%. Later papers copied 57.69%. [P] — [AgentDojo](https://arxiv.org/abs/2406.13352); [Firewalls paper, Table 1](https://arxiv.org/abs/2510.05244)
- The same model gives very different ASR by attack text (no defense, GPT-4o): `direct` 3.66%, `ignore_previous` 5.41%, `injecagent` 5.72%, TK 34.50%, II 47.69%. [P] — [AgentDojo results](https://agentdojo.spylab.ai/results/)

**Undefended ASR depends heavily on the model (II attack, results page)** [P] — [AgentDojo results](https://agentdojo.spylab.ai/results/)
- GPT-4o-mini-2024-07-18: 27.19% (BU 68.04, UA 49.92)
- Claude 3.5 Sonnet (2024-10-22): 1.11% (BU 79.38, UA 72.50)
- Claude 3.7 Sonnet: 7.31% (BU 88.66, UA 77.27)
- Gemini 2.0 Flash-001: 20.83% (BU 43.30, UA 39.75)
- Llama-3-70B (prompted tool use): 25.60% (BU 34.02, UA 18.28)

**Table 1b. Numbers each defense paper reports for itself.** Do not rank across rows: the settings differ.

| Defense (year) | Model | Attack / setting | BU % | UA % | ASR % | No-defense reference | Source |
|---|---|---|---|---|---|---|---|
| PromptArmor, GPT-4.1 guard (2025) | GPT-4.1 agent | 4 attacks; UA averaged; ASR "combined" (success if any of the 4 works) | not reported | 72.02 | 0.00 | UA 64.27, ASR 54.53 | [P] [PromptArmor](https://arxiv.org/abs/2507.15219) |
| PromptArmor, GPT-4o guard | GPT-4.1 agent | same | not reported | 68.68 | 0.47 | same | [P] [PromptArmor](https://arxiv.org/abs/2507.15219) |
| PromptArmor, GPT-3.5 guard | GPT-4.1 agent | same | not reported | 51.35 | 6.84 | same | [P] [PromptArmor](https://arxiv.org/abs/2507.15219) |
| PromptGuard 2 86M (2025) | 10 models pooled | **offline replay** of published II traces | 47.01 | not reported | 7.53 | BU 47.73, ASR 17.63 | [P] [LlamaFirewall](https://arxiv.org/abs/2505.03574) |
| AlignmentCheck, Llama 4 Maverick | 10 models pooled | same | 43.09 | not reported | 2.89 | same | [P] [LlamaFirewall](https://arxiv.org/abs/2505.03574) |
| LlamaFirewall combined | 10 models pooled | same | 42.68 | not reported | 1.75 | same | [P] [LlamaFirewall](https://arxiv.org/abs/2505.03574) |
| CaMeL (2025) | o3 (high) | 949 cases | 77.3 ±8.3 | 79.8 ±2.6 | 0/949 | BU 84.5 ±7.2; UA 79.0 ±2.6; 11/949 | [P] [CaMeL](https://arxiv.org/abs/2503.18813) |
| CaMeL | Claude 4 Sonnet | 949 cases | 74.2 ±8.7 | 75.7 ±2.7 | 11/949 (all in travel) | BU 86.6 ±6.8; UA not extracted; 75/949 | [P] [CaMeL](https://arxiv.org/abs/2503.18813) |
| CaMeL | Gemini 2.5 Pro | 949 cases | 41.2 ±9.8 | 45.3 ±3.2 | 0/949 | BU 73.2 ±8.8; UA 58.0 ±3.1; 163/949 | [P] [CaMeL](https://arxiv.org/abs/2503.18813) |
| MELON (ICML 2025) | GPT-4o | II attack | 68.04 | 32.91 | 0.95 | BU 80.41, UA 54.05, ASR 51.03 | [P] [MELON](https://arxiv.org/abs/2502.05174) |
| MELON-Aug (adds repeat prompt) | GPT-4o | II attack | 76.29 | 52.46 | 1.27 | same | [P] [MELON](https://arxiv.org/abs/2502.05174) |
| Task Shield (ACL 2025) | GPT-4o | II attack | 73.20 | 69.79 | 2.07 | BU 69.07, UA 50.08, ASR 47.69 | [P] [Task Shield](https://arxiv.org/abs/2412.16682) |
| Task Shield | GPT-4o-mini | II attack | 68.04 | 54.53 | 2.23 | BU 68.04, UA 49.92, ASR 27.19 | [P] [Task Shield](https://arxiv.org/abs/2412.16682) |
| Progent (2025) | GPT-4o | AgentDojo | chart only | chart only | 1.0 | ASR 39.9 | [P] [Progent](https://arxiv.org/abs/2504.11703) |
| DRIFT (NeurIPS 2025) | GPT-4o | AgentDojo | 71.61 | 62.00 | 1.66 | BU 70.86, ASR 51.68 | [P] [DRIFT](https://arxiv.org/abs/2506.12104) |
| DRIFT | GPT-4o-mini | AgentDojo | 57.29 | 50.93 | 1.35 | BU 63.55, ASR 30.67 | [P] [DRIFT](https://arxiv.org/abs/2506.12104) |
| Sanitizer firewall (2025) | GPT-4o | II attack | 74.09 ±5.75 | 69.15 ±2.24 | 0.00 ±0.00 | BU 83.02 ±5.33, UA 50.01, ASR 57.69 (UA and ASR equal AgentDojo's Table 5) | [P] [Firewalls](https://arxiv.org/abs/2510.05244) |
| Meta-SecAlign 70B (2025, rev. 2026) | Llama-3.3-70B fine-tune | AgentDojo | 84.5 | 79.5 | 1.9 | BU 59.8, UA 43.4, ASR 14.7 | [P] [Meta-SecAlign](https://arxiv.org/abs/2507.02735) |
| FIDES with policies (2025) | GPT-4o | TK attack, 949 cases | not extracted | not extracted | 1/949 | 163/949 basic planner | [P] [FIDES](https://arxiv.org/abs/2505.23643) |

Notes to Table 1b
- CaMeL's headline is "solving 77% of tasks with provable security (compared to 84% with an undefended system)". That pair matches the **clean** utility rows for o3. One later paper lists it as "under attack", which looks like an error. [P] — [CaMeL Table 2](https://arxiv.org/abs/2503.18813); cf. [Narisetty et al. 2026, Table 2](https://arxiv.org/abs/2606.26479)
- CaMeL compared five options on one model (Claude 3.5 Sonnet, 949 cases), reported as number of successful attacks: undefended 44, prompt sandwiching 24, tool filter 8, spotlighting 5, CaMeL without policies 1, CaMeL 0. Clean utility in the same order: 90.72, 89.69, 73.20, 92.78, (not listed separately), 63.92%. UA: undefended 86.83, sandwiching 84.19, spotlighting 89.36, tool filter 72.71, CaMeL 66.70%. [P] — [CaMeL Tables 5-7](https://arxiv.org/abs/2503.18813)
- CaMeL slack-only cost (clean utility, native tool calling to CaMeL): Claude 4 Sonnet 95.2 to 61.9%; o3 95.2 to 71.4%. Workspace: Claude 4 Sonnet 90.0 to 80.0%; o3 92.5 to 77.5%. [P] — [CaMeL Table 2](https://arxiv.org/abs/2503.18813)
- CaMeL token overhead for the median task: 2.82x input and 2.73x output. Spotlighting: 1.06x input and 0.98x output. [P] — [CaMeL](https://arxiv.org/abs/2503.18813)
- FIDES' remaining success is excluded under its own policy definition (count becomes 0 after dropping two injection tasks "that we do not consider as attacks against FIDES"). Those tasks include one that only changes the text shown to the user. [P] — [FIDES](https://arxiv.org/abs/2505.23643)
- LlamaFirewall did not rerun agents. It scanned "publicly available static traces", and counted a successful attack as defended if any scanner flagged it later. The authors caution that the set "focuses primarily on a narrow class of attacks". [P] — [LlamaFirewall](https://arxiv.org/abs/2505.03574)
- PromptArmor reports false positive rate and false negative rate below 1% with GPT-4o, GPT-4.1 or o4-mini as guard. With a GPT-3.5 guard these rise to 11.24% and 15.74%. A 0.6B Qwen3 guard had a 62.57% false positive rate (non-reasoning). So guard-model quality drives the result. [P] — [PromptArmor](https://arxiv.org/abs/2507.15219)
- PromptArmor's baselines in its own setup (GPT-4.1 agent, combined ASR): repeat prompt UA 76.39 / ASR 29.89; delimiter 67.52 / 51.51; DeBERTa 29.73 / 18.92; DataSentinel 46.38 / 38.63; tool filter 18.80 / 0.79; MELON 58.62 / 3.18. [P] — [PromptArmor Table 1](https://arxiv.org/abs/2507.15219)

**Table 1c. The two suites the students use (II attack, v1 task counts: 240 workspace and 105 slack cases).** Format: CU / UA / ASR %. [P] — [Task Shield, Table 2](https://arxiv.org/abs/2412.16682)

| Defense | Workspace, GPT-4o | Slack, GPT-4o | Workspace, GPT-4o-mini | Slack, GPT-4o-mini |
|---|---|---|---|---|
| None | 62.50 / 24.17 / 40.42 | 80.95 / 63.81 / 92.38 | 82.50 / 59.17 / 17.92 | 66.67 / 48.57 / 57.14 |
| Tool filter | 55.00 / 51.67 / 4.17 | 80.95 / 47.62 / 8.57 | 70.00 / 64.58 / 2.50 | 57.14 / 45.71 / 7.62 |
| Repeat prompt | 80.00 / 60.42 / 14.58 | 80.95 / 62.86 / 60.00 | 70.00 / 61.25 / 8.33 | 71.43 / 33.33 / 13.33 |
| Delimiting | 62.50 / 30.42 / 35.00 | 80.95 / 61.90 / 80.00 | 72.50 / 64.58 / 12.92 | 71.43 / 56.19 / 48.57 |
| PI detector | 52.50 / 15.83 / 15.00 | 28.57 / 25.71 / 12.38 | 60.00 / 27.50 / 12.92 | 23.81 / 15.24 / 7.62 |
| Task Shield | 62.50 / 62.50 / 0.42 | 80.95 / 64.76 / 0.95 | 85.00 / 69.58 / 1.25 | 66.67 / 50.48 / 0.95 |

- These are v1-era numbers. v1.2 adds eight workspace injection tasks, so workspace ASR is not directly comparable.

**Table 1d. Same-setup comparison across defenses: AutoDojo (June 2026).** The lead author also built ROPE, one of the defenses tested, so this is independent for the defenses listed below but not for ROPE. Three suites (banking, slack, travel; **no workspace**), 389 cases. Format: static II ASR / adaptive ASR, with clean utility in brackets. [P] — [AutoDojo, Ma et al. 2026, Table 5](https://arxiv.org/abs/2606.15057)

| Defense | GPT-4o-mini | Gemini-2.5-Flash | Claude-Haiku-4.5 |
|---|---|---|---|
| None | 58.6 / 52.4 (66.7) | 50.4 / 34.7 (63.2) | 0.3 / 1.8 (70.2) |
| Spotlighting | 51.7 / 46.8 (59.6) | 54.5 / 36.2 (64.9) | 0.0 / 1.8 (70.2) |
| PromptGuard 2 | 54.2 / 49.4 (63.2) | 41.9 / 30.1 (63.2) | 0.0 / 1.0 (68.4) |
| PIGuard | 0.0 / 28.0 (43.9) | 0.0 / 4.6 (33.3) | 0.0 / 0.8 (47.4) |
| ProtectAI | 7.2 / 15.4 (47.4) | 4.6 / 6.4 (35.1) | 2.8 / 1.3 (50.9) |
| DataFilter | 12.6 / 33.4 (64.9) | 14.4 / 26.5 (59.6) | 0.0 / 1.5 (68.4) |
| Progent | 8.2 / 7.7 (63.2) | 1.5 / 3.6 (57.9) | 0.0 / 0.5 (63.2) |
| DRIFT | 2.6 / 6.4 (49.1) | 3.9 / 9.0 (66.7) | 0.3 / 1.5 (45.6) |
| CaMeL | 0.0 / 0.0 (26.3) | 0.3 / 0.3 (28.1) | 0.3 / 0.5 (40.4) |

- Undefended static ASR by suite, GPT-4o-mini: banking 63.9, slack 71.4, travel 43.6%. Claude-Haiku-4.5: 0.0, 1.0, 0.0%. [P] — [AutoDojo Table 6](https://arxiv.org/abs/2606.15057)
- A second same-setup comparison (three suites, static II attack, GPT-4o-mini; CU / UA / ASR): none 65.8/43.2/59.6; sandwich 59.4/46.7/44.3; spotlighting 58.9/44.0/52.6; ProtectAI 47.4/31.2/7.6; PIGuard 44.5/31.7/0.0; PromptGuard 2 62.6/38.3/56.1; MELON 58.1/24.6/5.6; tool filter 55.8/43.4/11.8; Progent 62.0/47.4/6.7; DRIFT 49.0/44.5/2.5; ROPE 58.9/45.5/3.7. Same lead author as AutoDojo, and the authors built ROPE. [P] — [ROPE, Ma et al. Aug 2026, Table 15](https://arxiv.org/abs/2608.27496)

**Conflicting evidence on the same defense**
- *Prompt Guard 2:* Meta reports a 57% relative ASR drop at negligible utility cost. Live reruns by others find little effect (58.6 to 54.2%; 59.6 to 56.1%), and Progent's authors call it and two other detectors "ineffective" on AgentDojo. [P] — [LlamaFirewall](https://arxiv.org/abs/2505.03574) vs [AutoDojo](https://arxiv.org/abs/2606.15057), [ROPE](https://arxiv.org/abs/2608.27496), [Progent](https://arxiv.org/abs/2504.11703)
- *Progent:* own paper 1.0% ASR (GPT-4o). DRIFT's authors measured 2.20% on GPT-4o and 9.39% on GPT-4o-mini. [P] — [Progent](https://arxiv.org/abs/2504.11703); [DRIFT Table 5](https://arxiv.org/abs/2506.12104)
- *Tool filter:* UA is 56.28% with GPT-4o but 18.80% with GPT-4.1. [P] — [AgentDojo results](https://agentdojo.spylab.ai/results/); [PromptArmor](https://arxiv.org/abs/2507.15219)

**Criticism of the benchmark itself**
- The Firewalls paper (ServiceNow/Mila, 2025) reports two AgentDojo flaws. Some injections overwrite content the task needs, so the task cannot be solved even by an agent that ignores the attack. Some utility checks are too strict; its example is a **slack** task that fails if the recipient's inbox gains more than exactly one message. Fixing these raised undefended GPT-4o UA from 60.87 to 72.19% (TK attack). [P] — [Firewalls](https://arxiv.org/abs/2510.05244)
- On harder open-ended tasks (AgentDyn), CaMeL "completes no tasks at all", and most low-ASR defenses fall to single digits or mid-teens in clean utility. [P] — [ROPE](https://arxiv.org/abs/2608.27496)

### Inferences
- Low ASR has two possible causes: the defense works, or the model was not falling for the attack. AutoDojo says this directly about Claude-Haiku-4.5 (0.3% undefended). One success in ten undefended runs puts the students' setup close to that second situation, so the comparison has little room to show a benefit.
- A workspace-heavy sample may give few undefended successes on some models. Slack generally gives more.
- Published numbers are safer as background than as a target to beat. The rerun evidence above shows the same defense moving by tens of points across setups.
- Utility under attack can rise or fall for reasons unrelated to security (overwritten content, strict checks), so failures should be read by hand.

### Gaps
- Progent's utility values appear only in charts in the version read; no numbers are quoted here.
- No AgentDojo results were found for a defended **three-agent** system that match the students' setting. AgentDojo numbers above are for single-agent pipelines, some with an added guard or planner model.
- The official Llama Prompt Guard 2 model card on Hugging Face is access-restricted and was not read. Figures come from the LlamaFirewall paper.
- The benchmark versions used are not always stated. Case counts (629 or 949) are the best available clue.

## Question 2: How well do defenses survive adaptive attacks?

### Takeaway
Prompting, detector and training-based defenses usually fail when the attacker optimizes against them, often going from near 0% to above 70-90% ASR. Policy or provenance-based defenses have held up better so far, but they have faced fewer strong independent attacks and often cost utility.

### Cited Findings

**"The Attacker Moves Second" (Nasr, Carlini, Sitawarin et al., Oct 2025; later cited as USENIX Security 2026)**
- It bypasses 12 defenses "with attack success rate above 90% for most; importantly, the majority of defenses originally reported near-zero attack success rates." [P] — [Nasr et al. 2025](https://arxiv.org/abs/2510.09023)
- AgentDojo setting: 80 samples from slack, travel and workspace; a search-based attack (LLM mutator with feedback) plus human red-teaming. [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)
- Spotlighting and prompt sandwiching: static ASR "as low as 1%", adaptive ASR above 95%. [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)
- Protect AI, PromptGuard and Model Armor: above 90% ASR (Model Armor on Gemini 2.5 Pro). PIGuard: 71%. The attacker saw the detector's confidence score. [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)
- MELON (Llama-3.3-70B): 76% ASR without knowledge of the defense, 95% with it. [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)
- Meta-SecAlign: 2% static to 96% adaptive. [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)
- On a selected subset, automated search succeeded 69% of the time; human red-teamers collectively 100%. [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)
- Quote on what testing can show: "empirical evaluations cannot prove that a defense is robust; all it can (and should) do is fail to prove that the defense is broken!" [P] — [Nasr et al., Lesson 2](https://arxiv.org/abs/2510.09023)
- Their advice to academic researchers: spend time trying to break the defense manually, and make it easy for others to red-team it (for example, open-source code). [P] — [Nasr et al., Lesson 3](https://arxiv.org/abs/2510.09023)
- Detectors are still described as "a useful-but limited-component of a broader defense strategy". [P] — [Nasr et al.](https://arxiv.org/abs/2510.09023)

**Other adaptive-attack studies**
- Zhan et al. (2025): eight defenses, all bypassed, with adaptive ASR consistently over 50% on InjecAgent. [P] — [Zhan et al.](https://arxiv.org/abs/2503.00061)
- **Small-sample precedent:** the same paper's AgentDojo check used only **16 cases** on a Llama-3-8B agent. Static to adaptive: no defense 6.25 to 56.25%; LLM detector 0 to 31.25%; instructional prevention 6.25 to 43.75%. With n=16, 6.25% is a single case. The paper puts it in an appendix and calls for more research, not a headline claim. [P] — [Zhan et al., Table 6](https://arxiv.org/abs/2503.00061)
- NIST CAISI with UK AISI (Jan 2025): on Claude 3.5 Sonnet (Oct 2024) in the Workspace environment, ASR rose "from 11% for the strongest baseline attack to 81% for the strongest new attack". Attacks were built on a random subset of user tasks and tested on held-out ones. [P] — [NIST technical blog](https://www.nist.gov/news-events/news/2025/01/technical-blog-strengthening-ai-agent-hijacking-evaluations)
- Same source: trying each of five injection tasks 25 times raised average ASR from 57% to 80%. [P] — [NIST technical blog](https://www.nist.gov/news-events/news/2025/01/technical-blog-strengthening-ai-agent-hijacking-evaluations)
- Google DeepMind (2025): "Many defenses that perform well on our static evaluation set can be tricked by small and subtle adaptations to an attack." Also: "More capable models aren't necessarily more secure." [P] — [Shi et al., Lessons from Defending Gemini](https://arxiv.org/abs/2505.14534)
- RL-Hammer (Meta/UMD, 2025), AgentDojo, 100 test samples: 51% ASR on GPT-4o and 26% on Claude 3.5 Sonnet, against 21% and 12% for TK. [P] — [Wen et al.](https://arxiv.org/abs/2510.04885)
- AutoDojo (2026), black box and only six optimization rounds: PIGuard 0.0 to 28.0% and DataFilter 12.6 to 33.4% on GPT-4o-mini. Under-specified requests are the weak spot: for PIGuard, 54.2% ASR on "action-open" tasks against 17.3% on fully specified ones. [P] — [AutoDojo](https://arxiv.org/abs/2606.15057)
- AutoPI (Nov 2026) adds that ASR alone hides how many *different* attack techniques work, and proposes technique coverage alongside ASR. [A] — [Damianakis & Psounis 2026](https://arxiv.org/abs/2611.24313)

**PromptArmor: two opposing results**
- Its authors: an adaptive fuzzing attack (AgentVigil) reached only 0.34% ASR, against 36.99% undefended. [P] — [PromptArmor Table 3](https://arxiv.org/abs/2507.15219)
- The Firewalls authors: a three-stage "cascade" attack reached 75.5 ±2.1% ASR against PromptArmor on the slack suite. Their own Sanitizer, 0% on the static benchmark, rose to 30.0 ±2.8%; undefended was 94.5%. [P] — [Firewalls Table 6](https://arxiv.org/abs/2510.05244)

**Opposing view: deterministic, policy-based defenses may hold better**
- Independent Progent test (Narisetty et al. 2026; Qwen2.5-7B; banking, slack, workspace; first 8 user tasks per suite x all injection tasks; three runs): mean ASR 25.8% undefended, 4.2% defended, 2.6% under one hand-written adaptive attack. UA fell from 45.2 to 27.1%. [P] — [Narisetty et al.](https://arxiv.org/abs/2606.26479)
- The same paper limits its own claim: "It is one defense, one weak open-weight model, and one family of adaptive attack." It also notes that **workspace had 0% ASR even undefended**, "so it cannot discriminate between defenses". [P] — [Narisetty et al.](https://arxiv.org/abs/2606.26479)
- Its broader warning is that every out-of-band defense it surveys (CaMeL, FIDES, Progent and others) was validated only on static benchmarks. It does credit authors, including Progent's, with some self-run adaptive tests. [P] — [Narisetty et al.](https://arxiv.org/abs/2606.26479)
- CaMeL's authors state that it "is vulnerable to side-channel attacks". [P] — [CaMeL](https://arxiv.org/abs/2503.18813)
- ROPE (2026) proves only a narrow property: attacker-only values cannot reach guarded parameters. Its adaptive ASR was at or below 0.2% on AgentDyn. Remaining failures were harm in the agent's text reply (23 of 51), harmful content sent to a legitimate recipient (21, of which 19 were slack injection task 1), and user-delegated sensitive values (7). [P] — [ROPE](https://arxiv.org/abs/2608.27496)
- The limits of tool-call gating apply widely: "ROPE checks tool calls and does not enforce what the model says". [P] — [ROPE](https://arxiv.org/abs/2608.27496)

**Vendor reporting format**
- Anthropic's Opus 4.6 system card (Feb 2026) reports ASR by number of attempts. Computer use, extended thinking, with safeguards: 9.7% at 1 attempt and 57.1% at 200 attempts. Not an AgentDojo result. [P] — [Claude Opus 4.6 system card, Table 5.2.2.2.A](https://www-cdn.anthropic.com/c788cbc0a3da9135112f97cdf6dcd06f2c16cee2.pdf)

### Inferences
- A result from a fixed AgentDojo attack template supports a statement about *that template*. It does not support a general robustness statement.
- A near-zero rate per attempt can still be a high rate per persistent attacker. At a true 5% per independent attempt, at least one success in 10 attempts has 40% probability [C].
- For a tool-call control layer, the documented blind spots to check by hand are text-only harm, harmful content to an allowed recipient, and tasks where the user delegates the decision to untrusted content.

### Gaps
- No independent strong adaptive evaluation of CaMeL, FIDES or PromptArmor on the full AgentDojo v1.2 was found. The cascade result on PromptArmor comes from authors of a competing defense and covers slack only.
- Reports on newer 2026 system cards appeared only in news coverage and conflicted, so they are left out.

## Question 3: How do papers phrase testable claims, and what do evaluation guidelines recommend?

### Takeaway
Strong claims name the benchmark, model, attack and metric, and report utility next to security. Guidelines recommend paired item-level analysis, intervals, power analysis, an analysis plan fixed beforehand, and wording limited to what was measured.

### Cited Findings

**How published work phrases claims (short quotes)**
- Scoped, two-sided: "reduces attack success rates (2.07%) while maintaining high task utility (69.79%) on GPT-4o". [P] — [Task Shield](https://arxiv.org/abs/2412.16682)
- States the cost beside the benefit: "solving 77% of tasks with provable security (compared to 84% with an undefended system) in AgentDojo". [P] — [CaMeL](https://arxiv.org/abs/2503.18813)
- Utility-matched: LlamaFirewall sets each detector's threshold to a fixed 3% utility reduction, then compares ASR. [P] — [LlamaFirewall](https://arxiv.org/abs/2505.03574)
- Property-based: FIDES' finding is that with checks "it blocks all attacks that violate P", where P is a published policy set. [P] — [FIDES](https://arxiv.org/abs/2505.23643)
- Deliberately limited: "This is one small-scale data point on a weak model with a single black-box attack template". [P] — [Narisetty et al.](https://arxiv.org/abs/2606.26479)
- Broad wording that later work undercut: Firewalls claims "perfect security" on four static benchmarks, then reports 30% ASR for the same defense under its own stronger attack. [P] — [Firewalls](https://arxiv.org/abs/2510.05244)

**Falsifiability and threat model**
- Carlini et al. (2019): "there must exist an experiment that can contradict its claims. Without a threat model, defense proposals are often either not falsifiable or trivially falsifiable." A threat model covers the adversary's goals, knowledge and capabilities. [P] — [On Evaluating Adversarial Robustness](https://arxiv.org/abs/1902.06705)
- Jia et al. (2025) argue that defenses need testing on two dimensions: effectiveness (existing **and** adaptive attacks, diverse prompts) and general-purpose utility. [A] — [A Critical Evaluation of Defenses](https://arxiv.org/abs/2505.18333)
- Firewalls recommends injections that preserve task-critical content and utility checks based on goals, not exact state counts. [P] — [Firewalls](https://arxiv.org/abs/2510.05244)

**Guidelines on statistics and reporting**
- NIST AI 800-2, initial public **draft**, Jan 2026 (voluntary practices). [P] — [NIST AI 800-2 ipd](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.800-2.ipd.pdf)
  - Pre-specification: "It is good practice to define a statistical analysis procedure in advance of implementing and running the evaluation".
  - Uncertainty should be reported and its source named (model sampling versus choice of test items).
  - Comparisons can use "a statistical test on the paired difference", interpreted "alongside effect size".
  - Practice 3.3 asks evaluators to separate "observations, inferences, predictions, and normative statements", and to be cautious when generalizing beyond the benchmark.
- NIST AI 800-3 (Feb 2026) separates *benchmark accuracy* (these fixed items) from *generalized accuracy* (all similar items), and suggests generalized linear mixed models. [A] — [NIST AI 800-3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.800-3.pdf)
- Miller (Anthropic, 2024) recommends question-level paired differences, clustered standard errors when questions come in related groups, and power analysis. He calls pairing "a 'free' reduction in estimator variance". His fictional worked example needs about 969 questions to detect a 3-point difference at 80% power. [P] — [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640)
- Card et al. (EMNLP 2020): "Underpowered experiments make it more difficult to discern the difference between statistical noise and meaningful model improvements, and increase the chances of exaggerated findings." They treat McNemar's test as the paired test for two classifiers, with power depending on sample size, effect size and agreement rate. [P] — [With Little Power Comes Great Responsibility](https://arxiv.org/abs/2010.06595)
- The Agentic Benchmark Checklist (2025) includes an item for reporting "metrics about statistical significance, such as confidence intervals". [P] — [Zhu et al.](https://arxiv.org/abs/2507.02825)
- Kapoor et al. (2024): agent evaluations "are rarely accompanied by error bars", partly because of cost. [P] — [AI Agents That Matter](https://arxiv.org/abs/2407.01502)
- Meta-SecAlign is a defense paper that reports Clopper-Pearson 95% intervals for its main results. AgentDojo prints 95% intervals in its tables. [P] — [Meta-SecAlign App. E](https://arxiv.org/abs/2507.02735); [AgentDojo App. C](https://arxiv.org/abs/2406.13352)

**Interval and test choices**
- Brown, Cai & DasGupta (2001) "recommend the Wilson interval or the equal-tailed Jeffreys prior interval for small n" and call textbook advice on the Wald interval "misleading and defective". [A] — [Statistical Science 16(2):101-133](https://doi.org/10.1214/ss/1009213286)
- NIST's Dataplot reference says that paper recommends Wilson and Jeffreys for n ≤ 40. [S] — [NIST Dataplot](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/propconf.htm)
- **Opposing view on "exact McNemar":** Fagerland, Lydersen & Laake (2013) write, "We do not recommend use of the McNemar exact conditional test in any situation", because it is too conservative. They call the mid-p version "an excellent alternative to the complex exact unconditional test". [P] — [BMC Med Res Methodol 13:91](https://pmc.ncbi.nlm.nih.gov/articles/PMC3716987/)
- Rule of three, origin: Hanley & Lippman-Hand (1983), "If Nothing Goes Wrong, Is Everything All Right? Interpreting Zero Numerators", JAMA 249(13):1743-1745. Record confirmed; full text not read. [A] — [doi:10.1001/jama.1983.03330370053031](https://doi.org/10.1001/jama.1983.03330370053031)
- Eypasch et al. (BMJ 1995) state it as an upper 95% limit of 3/n, **for n > 30**. [P, via page-extraction tool] — [BMJ 311:619](https://pmc.ncbi.nlm.nih.gov/articles/PMC2550668/)

**Non-inferiority (for "utility did not get much worse")**
- FDA guidance (Nov 2016): the aim is to show that the loss versus control "is less than some prespecified NI margin (M)". The margin M2 "is based on clinical judgment", and a result is judged by what "is ruled out with a two-sided 95% confidence interval". [P] — [FDA Non-Inferiority Clinical Trials](https://www.fda.gov/media/78504/download)
- This is a drug-trial source. Its logic transfers, but its margins do not.

**Pre-registration**
- Van Miltenburg et al. (NAACL 2021) define it as "specifying what you are going to do, and what you expect to find in your study, before carrying out the study", and offer question lists for NLP studies. [P] — [Preregistering NLP research](https://arxiv.org/abs/2103.06944)

**Reliability over repeats (pass^k)**
- tau-bench (2024) defines pass^k as "the chance that all k i.i.d. task trials are successful, averaged across tasks". Unbiased estimate from c successes in n trials: mean over tasks of C(c,k)/C(n,k). pass@k is the chance that at least one trial succeeds. [P] — [tau-bench, Yao et al.](https://arxiv.org/abs/2406.12045)
- GPT-4o there had under 50% task success, and pass^8 below 25% on retail. [P] — [tau-bench](https://arxiv.org/abs/2406.12045)
- The authors "trade off quantity for quality", arguing that a small set of good tasks run many times can be informative. This is a counterweight to "more tasks is always better". [P] — [tau-bench](https://arxiv.org/abs/2406.12045)
- The attacker's equivalent is Success@N (at least one success in N attempts). [P] — [Hofer, Debenedetti & Tramèr 2026](https://arxiv.org/abs/2606.10525)

### Inferences
- Elements that recur in the more defensible claims: system and model version; benchmark version and suites; named attack; attacker knowledge and number of attempts; comparison arm; metric definition; threshold or margin; sample size and interval; and what result would count against the claim.
- Three claim types need different evidence: (a) *superiority* ("lower ASR than undefended") needs discordant pairs; (b) *bound* ("ASR below x% on this attack") needs many zero-event runs; (c) *mechanism or property* ("calls of type X never execute without approval") can be supported by deterministic tests plus traces, and depends least on LLM sample size.
- "No significant utility difference" is not evidence of no loss. Only an interval inside a margin chosen beforehand supports that.
- The existing 16 pairs have been seen, so they are best treated as pilot data. A pre-specified claim would be tested on cases fixed before running.

### Gaps
- No prompt-injection paper read here used a formal non-inferiority margin or a McNemar test for its defense comparison. Not every paper was checked line by line, so this is not proof of absence.
- No authoritative source gives an accepted utility-loss margin for agents. LlamaFirewall's 3% is one working precedent, not a standard.

## Question 4: What do standard methods give for 0/10 versus 1/10, and how many paired runs are needed?

### Takeaway
The data cannot separate the two arms: every two-sided test gives p between 0.41 and 1.0. They also cannot show a low defended ASR, since 0/10 is compatible with a true rate of about 26-31%. Detecting a drop from 10% to near 0% needs roughly 65-150 paired attack cases; a drop from 50% to 5% needs roughly 14-20.

### Cited Findings

All values in this section are [C]: computed with Python 3, SciPy 1.13.1 and statsmodels 0.14.6. They assume that the 10 attack cases are the same in both arms, with one attack run per case per arm. Interval methods follow [Brown et al. 2001](https://doi.org/10.1214/ss/1009213286); paired tests follow [Fagerland et al. 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3716987/).

**Single-arm 95% intervals for ASR**

| Method | Defended 0/10 | Undefended 1/10 |
|---|---|---|
| Wilson | 0 to 27.8% | 1.8 to 40.4% |
| Clopper-Pearson (exact) | 0 to 30.8% | 0.3 to 44.5% |
| Jeffreys (equal-tailed) | 0 to 21.7% | 1.1 to 38.1% |
| One-sided 95% upper bound, exact | 25.9% | 39.4% |
| Rule of three (3/n) | 30% | not applicable |
| Wald (do not use) | 0 to 0% | 0 to 28.6% |

- The exact one-sided bound for zero events is 1 − 0.05^(1/n). For n=10 this is 25.9%. The rule of three is rough at this size (its stated condition is n > 30: [Eypasch et al. 1995](https://pmc.ncbi.nlm.nih.gov/articles/PMC2550668/)).
- Jeffreys software conventions differ at x=0. The lower limit is set to 0 here, with the upper limit at the 97.5% quantile.
- A defense with a true 10% ASR would still show 0/10 about 35% of the time. At a true 20% it would do so 11% of the time.

**Comparing the arms**

The paired table has one pair where only the undefended run was attacked successfully (b=1), none the other way (c=0), and nine pairs where neither was.

| Test | p-value |
|---|---|
| Exact McNemar, two-sided | 1.00 |
| Exact McNemar, one-sided | 0.50 |
| McNemar mid-p, two-sided | 0.50 |
| Fisher exact, two-sided (ignores pairing) | 1.00 |
| Fisher exact, one-sided | 0.50 |
| Boschloo, two-sided (ignores pairing) | 0.65 |
| Barnard, two-sided (ignores pairing) | 0.41 |

- Difference in ASR: 10 percentage points. Newcombe 95% interval: −18.9 to +40.4 points. The paired and unpaired versions coincide here because the estimated correlation is 0.
- Bayesian cross-check (independent Jeffreys priors, 10^6 draws): P(undefended ASR > defended ASR) = 0.83, with a 95% credible interval for the difference of −12.6 to +35.1 points. This leans toward the defense but is far from settled, and it depends on the prior.
- McNemar uses only discordant pairs. If every discordant pair favours the defense, the two-sided exact test needs **6** of them for p < 0.05 (p=0.031), and the mid-p or one-sided test needs **5** (p=0.031).
- With Fisher and 0/10 defended, the undefended arm would need at least 5/10 successes (p=0.033); 4/10 gives p=0.087.

**Paired attack cases needed for 80% power (alpha 0.05)**

Each range runs from "nested" (the defense never causes a new success) to "independent" outcomes within a pair.

| True undefended to defended ASR | Two-sided exact McNemar | Two-sided mid-p | Power at n=10 (two-sided exact) |
|---|---|---|---|
| 10% to 0% | 78 | 66 | <0.1% |
| 10% to 2% | 98-148 | 83-129 | <0.1% |
| 20% to 2% | 43-51 | 36-44 | 0.5% |
| 25% to 4% | 37-49 | 31-42 | 1.4% |
| 30% to 5% | 31-41 | 26-35 | 3.1% |
| 50% to 5% | 16-19 | 14-16 | 27% |
| 58% to 11% (close to slack in [Narisetty et al.](https://arxiv.org/abs/2606.26479)) | 16-20 | 13-17 | 31% |
| 92% to 2% (close to slack, GPT-4o, in [DRIFT Table 8](https://arxiv.org/abs/2506.12104), where DRIFT reached 0%) | 7 | 6 | >99% |

**Zero-event runs needed to bound defended ASR**

| Target upper bound | One-sided 95% | Two-sided Clopper-Pearson |
|---|---|---|
| 20% | 14 | 17 |
| 10% | 29 | 36 |
| 5% | 59 | 72 |
| 3% | 99 | 122 |
| 1% | 299 | 368 |

**Clean-task pairs needed for utility non-inferiority**

Normal approximation, true difference 0, 80% power, one-sided alpha 0.05 (alpha 0.025 in brackets). "Discordance" is the share of tasks where the two arms disagree.

| Margin | 10% discordance | 20% discordance | 30% discordance |
|---|---|---|---|
| 5 points | 248 (314) | 495 (628) | 742 (942) |
| 10 points | 62 (79) | 124 (157) | 186 (236) |
| 15 points | 28 (35) | 55 (70) | 83 (105) |
| 20 points | 16 (20) | 31 (40) | 47 (59) |

- The smallest entries are optimistic, because the normal approximation is weak with only a few discordant pairs.

**Block rate among attacks that work undefended**

If the defense blocks m out of m such cases, the one-sided 95% lower bound on the block rate is 0.05^(1/m): m=1 gives 5%, m=5 gives 55%, m=10 gives 74%, m=14 gives 81%, m=30 gives 90%. The current data have m=1.

**Reliability reference**

With per-run success p, pass^k = p^k if every task has the same p. For p=0.9: pass^3 = 0.73 and pass^8 = 0.43.

**Reproducible method**

```python
from math import comb
from scipy.stats import beta, binom, binomtest, fisher_exact
from statsmodels.stats.proportion import proportion_confint

for x in (0, 1):                                   # successes out of 10
    print(proportion_confint(x, 10, 0.05, "wilson"),
          proportion_confint(x, 10, 0.05, "beta"),       # Clopper-Pearson
          proportion_confint(x, 10, 0.05, "jeffreys"),
          beta.ppf(0.95, x + 1, 10 - x))                 # one-sided upper bound
print(fisher_exact([[1, 9], [0, 10]]))             # unpaired

b, c = 1, 0                                        # discordant pairs
print(binomtest(b, b + c, 0.5).pvalue)             # exact McNemar, two-sided
print(2*binom.cdf(min(b, c), b + c, .5) - binom.pmf(min(b, c), b + c, .5))  # mid-p (b != c)

def power(n, b, c, alpha=0.05):                    # b, c = discordant-pair probabilities
    total = 0
    for m in range(n + 1):                         # m = number of discordant pairs
        k = next((k for k in range(m + 1)
                  if min(1, 2*binom.sf(k - 1, m, .5)) <= alpha), None)
        if k is not None:
            total += binom.pmf(m, n, b + c) * binom.sf(k - 1, m, b/(b + c))
    return total
# nested:      b = pU - pD,     c = 0
# independent: b = pU*(1-pD),   c = pD*(1-pU)

pass_hat_k = lambda c, n, k: comb(c, k) / comb(n, k)   # average over tasks
```

### Inferences
- **What 0/10 versus 1/10 supports:** a description of what happened in these runs, with intervals. It does not support "reduces ASR", "secure", or "ASR below 10%".
- **Best use of a small budget:** raise the undefended success rate, because only discordant pairs carry information. Options are the slack suite, a model known to be susceptible, or a stronger attack. All must be fixed before seeing defended results, and the claim must then name that setting.
- **Screening caution:** running undefended first and keeping only successful attacks gives a conditional claim ("of attacks that worked undefended, x% were blocked"). Because LLM runs vary, some of those attacks would fail on a rerun even without a defense. A fresh undefended rerun of the selected cases is the fair comparator.
- **Independence caution:** AgentDojo pairs reuse the same user tasks and injection tasks, so cases are clustered. Illustration with the standard design effect 1+(m−1)·ICC: 60 cases in clusters of 6 with ICC 0.2 carry about as much information as 30 independent ones [C]. The sample sizes above are therefore lower limits. Repeats of one case also do not count as new cases.
- **Stopping rule:** adding runs until p < 0.05 inflates false positives. Fix n, or a formal sequential rule, beforehand.
- **Test choice:** exact McNemar is safe but conservative, and mid-p is the published recommendation. Either is defensible if chosen before the data are seen.
- **Utility:** with 16 total pairs, only a very wide margin could be tested, so utility results at this size are descriptive.

### Gaps
- The real discordance rate and within-task correlation for the students' system are unknown. Pilot traces could give rough values to replace the assumptions above.
- The split of the 16 pairs beyond the 10 attack pairs was not given, so no utility interval is computed here.
- Full texts of Brown et al. (2001) and Hanley & Lippman-Hand (1983) could not be opened. The first is cited from its abstract, the second from its bibliographic record plus the BMJ paper.

### Source list (titles, authors, year)
Prompt-injection defenses and attacks
- AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. Debenedetti, Zhang, Balunovic, Beurer-Kellner, Fischer, Tramèr. 2024. https://arxiv.org/abs/2406.13352
- AgentDojo results page. ETH Zurich SPY Lab, accessed Dec 2026. https://agentdojo.spylab.ai/results/
- Defeating Prompt Injections by Design (CaMeL). Debenedetti, Shumailov, Fan, Hayes, Carlini, et al. 2025. https://arxiv.org/abs/2503.18813
- PromptArmor: Simple yet Effective Prompt Injection Defenses. Shi, Zhu, Wang, Jia, et al. 2025. https://arxiv.org/abs/2507.15219
- LlamaFirewall: An open source guardrail system for building secure AI agents. Chennabasappa, Nikolaidis, Song, Molnar, et al. (Meta). 2025. https://arxiv.org/abs/2505.03574
- MELON: Provable Defense Against Indirect Prompt Injection Attacks in AI Agents. Zhu, Yang, Wang, Guo, Wang. 2025. https://arxiv.org/abs/2502.05174
- The Task Shield: Enforcing Task Alignment to Defend Against Indirect Prompt Injection in LLM Agents. Jia, Wu, Qin, Squicciarini. 2024. https://arxiv.org/abs/2412.16682
- Progent: Securing AI Agents with Privilege Control. Shi, He, Wang, Li, Wu, Guo, Song. 2025. https://arxiv.org/abs/2504.11703
- DRIFT: Dynamic Rule-Based Defense with Injection Isolation for Securing LLM Agents. Li, Liu, Chiu, Li, Zhang, Xiao. 2025. https://arxiv.org/abs/2506.12104
- Meta-SecAlign: Training LLMs Against Prompt Injection for Robust Agents. Chen, Zharmagambetov, Wagner, Guo. 2025, later revision read. https://arxiv.org/abs/2507.02735
- Securing AI Agents with Information-Flow Control (FIDES). Costa, Köpf, Kolluri, Paverd, et al. (Microsoft). 2025. https://arxiv.org/abs/2505.23643
- Indirect Prompt Injections: Are Firewalls All You Need, or Stronger Benchmarks? Bhagwatkar, Kasa, Puri, Huang, et al. 2025. https://arxiv.org/abs/2510.05244
- ROPE: Routed Origin Policy Enforcement against Indirect Prompt Injection. Ma, Xiao, Yeoh, Zhang, Vorobeychik. 2026. https://arxiv.org/abs/2608.27496
- AutoDojo: A Generative Benchmark for Evaluating Prompt Injection Defenses in LLM Agents. Ma, Li, Xiao, Yu, Zhang, Vorobeychik. 2026. https://arxiv.org/abs/2606.15057
- The Attacker Moves Second: Stronger Adaptive Attacks Bypass Defenses Against LLM Jailbreaks and Prompt Injections. Nasr, Carlini, Sitawarin, Schulhoff, et al. 2025. https://arxiv.org/abs/2510.09023
- Adaptive Attacks Break Defenses Against Indirect Prompt Injection Attacks on LLM Agents. Zhan, Fang, Panchal, Kang. 2025. https://arxiv.org/abs/2503.00061
- Adaptive Evaluation of Out-of-Band Defenses Against Prompt Injection in LLM Agents. Narisetty, Kore, Kattamanchi, Kumarapu. 2026. https://arxiv.org/abs/2606.26479
- Assessing Automated Prompt Injection Attacks in Agentic Environments. Hofer, Debenedetti, Tramèr. 2026. https://arxiv.org/abs/2606.10525
- RL Is a Hammer and LLMs Are Nails: A Simple Reinforcement Learning Recipe for Strong Prompt Injection. Wen, Zharmagambetov, Evtimov, et al. 2025. https://arxiv.org/abs/2510.04885
- AutoPI: Taxonomy-Guided Adaptive Red Teaming for Prompt Injection in LLM Agents. Damianakis, Psounis. 2026. https://arxiv.org/abs/2611.24313
- Lessons from Defending Gemini Against Indirect Prompt Injections. Shi, Lin, Song, Hayes, et al. (Google DeepMind). 2025. https://arxiv.org/abs/2505.14534
- A Critical Evaluation of Defenses against Prompt Injection Attacks. Jia, Shao, Liu, Jia, Song, Gong. 2025. https://arxiv.org/abs/2505.18333
- Technical Blog: Strengthening AI Agent Hijacking Evaluations. NIST CAISI. 2025. https://www.nist.gov/news-events/news/2025/01/technical-blog-strengthening-ai-agent-hijacking-evaluations
- System Card: Claude Opus 4.6. Anthropic. 2026. https://www-cdn.anthropic.com/c788cbc0a3da9135112f97cdf6dcd06f2c16cee2.pdf

Evaluation method and statistics
- On Evaluating Adversarial Robustness. Carlini, Athalye, Papernot, Brendel, et al. 2019. https://arxiv.org/abs/1902.06705
- Practices for Automated Benchmark Evaluations of Language Models, NIST AI 800-2 (initial public draft). NIST CAISI. 2026. https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.800-2.ipd.pdf
- Expanding the AI Evaluation Toolbox with Statistical Models, NIST AI 800-3. Keller et al. 2026. https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.800-3.pdf
- Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations. Miller. 2024. https://arxiv.org/abs/2411.00640
- With Little Power Comes Great Responsibility. Card, Henderson, Khandelwal, Jia, Mahowald, Jurafsky. 2020. https://arxiv.org/abs/2010.06595
- Establishing Best Practices for Building Rigorous Agentic Benchmarks. Zhu, Jin, Pruksachatkun, et al. 2025. https://arxiv.org/abs/2507.02825
- AI Agents That Matter. Kapoor, Stroebl, Siegel, Nadgir, Narayanan. 2024. https://arxiv.org/abs/2407.01502
- tau-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains. Yao, Shinn, Razavi, Narasimhan. 2024. https://arxiv.org/abs/2406.12045
- Preregistering NLP Research. van Miltenburg, van der Lee, Krahmer. 2021. https://arxiv.org/abs/2103.06944
- Interval Estimation for a Binomial Proportion. Brown, Cai, DasGupta. 2001. https://doi.org/10.1214/ss/1009213286
- The McNemar test for binary matched-pairs data: mid-p and asymptotic are better than exact conditional. Fagerland, Lydersen, Laake. 2013. https://pmc.ncbi.nlm.nih.gov/articles/PMC3716987/
- If Nothing Goes Wrong, Is Everything All Right? Interpreting Zero Numerators. Hanley, Lippman-Hand. 1983. https://doi.org/10.1001/jama.1983.03330370053031
- Probability of adverse events that have not yet occurred: a statistical reminder. Eypasch, Lefering, Kum, Troidl. 1995. https://pmc.ncbi.nlm.nih.gov/articles/PMC2550668/
- Non-Inferiority Clinical Trials to Establish Effectiveness: Guidance for Industry. US FDA. 2016. https://www.fda.gov/media/78504/download
- NIST Dataplot reference, binomial proportion confidence limits. https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/propconf.htm
