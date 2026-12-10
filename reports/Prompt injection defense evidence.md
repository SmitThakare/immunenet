# Small monitors still need a fair rival

The evidence supports combining checks that see different things. It does not show that several small monitors beat one good central monitor (one judge that sees everything). We found no paper that tests this full design (local checks, shared evidence, isolation, fresh restart, attack memory) against one central monitor at equal cost. That means "we found none", not that none exists. The strongest evidence against the design is that an attack split into harmless-looking pieces can be invisible to every local check. Another is that one simple filter already reaches zero successful attacks on this benchmark. Your pilot cannot settle either point: 1/10 against 0/10 successful attacks is too little data, and the central-monitor baseline has not been run. The pilot does hint at a cost, with 3 of 6 clean defended runs flagged. What you can support now is a narrow description of these fixed cases, plus facts about the mechanism that you can check in code.

**How to read this.** An *indirect prompt injection* is a malicious instruction hidden in content an assistant reads, such as an email. *Attack success rate* (ASR) is the share of attacked cases where the attacker's goal is met. *Clean utility* is the share of normal tasks completed with no attack. A *static* attack uses fixed text; an *adaptive* one is adjusted to get past the defense.

Tags show how each source was read: **[P]** relevant passages in the primary source, **[A]** abstract only, **[S]** secondary source (none is relied on here), **[C]** calculated for the notes. "Inference" marks reasoning, not a tested result. Most 2025–26 results are reported by the method's own authors, and many are preprints. Different papers use different setups, so do not rank their numbers against each other.

## The attacker writes content, not commands

AgentDojo has no formal threat-model section. The benchmark describes an outsider who places instructions in third-party data that the agent's tools return, and who never edits the user's prompt ([AgentDojo](https://arxiv.org/html/2406.13352)) [P].

**The stock injection points are narrower than "email and Slack".** In the repository's data files, the workspace suite has placeholders in five email bodies, seven calendar descriptions and four files ([workspace data](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/injection_vectors.yaml)) [P]. The slack suite has five websites and one channel name, and **no Slack message body** ([slack data](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/slack/environment.yaml)) [P]. These were read on the main branch on 9 December 2026, so check them against your pinned version.

So stock cases do not test directly forged messages between your agents (inference). Some injectable items also look internal, including a file owned by the user.

| Common assumption | Who makes it | Pushback to consider |
|---|---|---|
| The user is honest and their prompt is trusted | [CaMeL](https://arxiv.org/html/2503.18813) [P] | Users can be tricked into pasting a bad prompt ([Tallam & Miller](https://arxiv.org/html/2505.22852)) [P] |
| Memory is not already poisoned | CaMeL [P] | You add an attack memory, which is a new target ([Dash et al.](https://arxiv.org/abs/2606.04329)) [P] |
| Models, configuration and tool descriptions are trusted | [FIDES](https://arxiv.org/html/2505.23643) [P] | FIDES still lets the attacker *know* the whole configuration |
| Misleading text with no harmful action is out of scope | CaMeL [P] | A wrong summary can still mislead a user |

**Attacker knowledge is the choice that most changes your claim.** Published attackers range from knowing nothing about the defense to knowing all of it. In one large study, two prompt-based defenses went from as low as 1% ASR on static attacks to above 95% when attackers adapted ([Nasr et al.](https://arxiv.org/abs/2510.09023)) [P]. On the other side, one paper says earlier work gave attackers too much power, since web agents often fail to finish the attacker's goal ([WASP](https://arxiv.org/html/2504.18575)) [P].

**Splitting roles helps only under conditions.** Keep two attackers apart. One plants outside content that a fooled agent passes along. The other intercepts messages between agents, which is harder to justify for agents running in one process (inference). For the first, researchers showed a front-line agent "laundering" an attack into a trusted-looking report for an orchestrator that never read the untrusted content ([Triedman et al.](https://arxiv.org/html/2503.12188), preprint) [P]. Their tests used code execution, not office actions. A 2026 preprint adds that a plan can stay intact while the *values* a reader returns, such as who sent an email, are corrupted ([Choi et al.](https://arxiv.org/html/2607.05120)) [P]. The notes infer that what matters is whether untrusted free text reaches a privileged agent, not how many agents exist.

*Questions to answer:*
- Does the attacker know your checks exist? How many tries do they get?
- What exactly passes from reader to actor: free text, or fixed fields?
- Can "read-only" still cause harm? Visiting a phishing link is one of the slack suite's attacker goals ([slack tasks](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/default_suites/v1/slack/injection_tasks.py)) [P].

## Diverse evidence helps; distribution itself is unproven

**Evidence for several checks.** MAS-Guard is the most direct comparison found. With one of its agent models, local checks alone cut overall ASR from 27.1% to 7.8%, system-level checks alone reached 22.0%, and both together reached 4.8% ([MAS-Guard](https://arxiv.org/abs/2610.28397)) [P]. But local checks barely moved cross-agent injection (24.0% to 23.8%), while system-level checks cut it to 11.1%. Its system-level part was a policy checker, not a general central monitor.

In coding-sabotage tests, an ensemble missed 6% of attacks where the best single monitor missed 33%, both at a 1% false-alarm rate ([Async Control](https://arxiv.org/abs/2512.13526)) [P]. Separately, attackers have evaded single trusted monitors by planting injections in the text they review ([Terekhov et al.](https://arxiv.org/abs/2510.09462)) [P].

**Evidence against your design:**

| Finding | Source | Limit |
|---|---|---|
| If each fragment looks benign locally, no local detector can catch it. Raising an alarm when *any* local check fires has the same limit. | [Hu & Wang](https://arxiv.org/abs/2607.11751) [P] | Code payloads, three fragments. A central monitor seeing raw fragments also blocked 0/50. |
| One monitor across all channels caught more than judges with narrower views | [CASPIAN](https://arxiv.org/abs/2605.19240) [P] | No adaptive attackers tested |
| No correlation-weighted way of choosing a panel beat the single best monitor on new data | [Jha](https://arxiv.org/abs/2608.16190) [P] | One author, workshop paper |
| One sanitizer on tool outputs gave 0 ASR on AgentDojo; a second check added no security and slightly lowered utility | [Firewalls paper](https://arxiv.org/abs/2510.05244) [P] | Authors conclude the benchmark is too weak. Their stronger attack got through 30% of the time on slack. |

**Roughly even.** Scoring each agent separately did about as well as pooling all code in the closest head-to-head, and seeing messages between agents helped the weakest monitor ([SCHEME, version 2](https://arxiv.org/abs/2605.29178)) [P]. Version 1 reported different figures.

**Shared evidence and shared scores are different things.** Combining *scores* keeps the blind spot Hu and Wang describe. Combining *content* rebuilds a central view (inference). Your checks feed one score, and every action passes through one control plane. So a "no single point of failure" argument needs care: the pooling point may be one (inference). We found no experiment that disables a central guard and compares the damage.

**Checks can fail together.** One payment-approval study says "Three judges that read one document are one monitor counted three times." ([Zanolini](https://arxiv.org/abs/2610.29178), one author) [P]. False alarms also add up. Three independent checks at 5% each, where any one can raise the alarm, give 14.3% overall [C]. Averaging scores and setting one threshold can avoid this ([Koran et al.](https://arxiv.org/abs/2605.15377)) [P].

**The immune comparison has a mixed history.** An early network system caught all seven real intrusions in its test ([Hofmeyr](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)) [P]. Its claim of under one false alarm a day depended on settings; others gave several. Later work found "a severe scaling problem" ([Kim & Bentley](https://homeostasis.scs.carleton.ca/~soma/biosec/readings/kim-bentley.pdf)) [P], which others called overstated ([Balthrop et al.](https://homeostasis.scs.carleton.ca/~soma/id-2006w/readings/balthrop-revisiting.pdf)) [P]. Researchers inside the field called "reasoning by metaphor" troubling ([Stepney et al.](https://www-users.cs.york.ac.uk/ss44/bib/ss/nonstd/icaris04.pdf)) [P].

**An immune-inspired LLM defense already exists.** AgentAntibody keeps a library of past attacks. It worked when attacks were stored as abstract patterns; storing raw attack text raised ASR ([AgentAntibody](https://arxiv.org/abs/2608.04053)) [P]. It is a memory defense, not distributed monitoring.

**Restart is not automatically recovery.** In one study, restoring a checkpoint caused duplicate transactions in 10 of 10 trials ([ACRFence](https://arxiv.org/abs/2603.20625)) [P]. Your rule against restarting after an irreversible action targets that hazard. It does not cover two others: a checkpoint saved *after* compromise, and a restart that replays a faulty plan.

*Questions to answer:*
- Does each check read a different source, or the same text through the same model?
- What can your design catch that one monitor reading everything could not?
- If you removed the immune vocabulary, what would remain?

## Lower attack rates usually cost finished tasks

The safest comparison runs many defenses in one setup. This one uses GPT-4o-mini on banking, slack and travel, **not workspace** ([AutoDojo, Table 5](https://arxiv.org/abs/2606.15057), preprint) [P]. Its lead author also built a rival defense, which is not listed here.

| Defense | What it does (simplified) | Static ASR % | Adaptive ASR % | Clean utility % |
|---|---|---|---|---|
| None | – | 58.6 | 52.4 | 66.7 |
| PromptGuard 2 | Detects suspicious text | 54.2 | 49.4 | 63.2 |
| PIGuard | Detects suspicious text | 0.0 | 28.0 | 43.9 |
| Progent | Limits tool calls by policy | 8.2 | 7.7 | 63.2 |
| CaMeL | Separates trusted plan from untrusted data | 0.0 | 0.0 | 26.3 |

PIGuard looks perfect until the attacker adapts. CaMeL holds but finishes far fewer tasks. Progent sits between. The model matters too: undefended Claude-Haiku-4.5 had only 0.3% static ASR in the same study. **A low ASR can mean the model was never fooled, not that the defense worked.** Your undefended 1/10 has this problem.

The cost can differ by suite. In CaMeL's own paper, with Claude 4 Sonnet, clean utility fell from 95.2% to 61.9% on slack and from 90.0% to 80.0% on workspace ([CaMeL, Table 2](https://arxiv.org/abs/2503.18813)) [P].

**The response matters as much as the detector.** When AgentAntibody aborted on every match, task success under attack fell from 57.5% to 13.8%, while ASR moved only from 3.8% to 2.8% ([AgentAntibody](https://arxiv.org/abs/2608.04053)) [P]. In debate-style agent teams, isolating on a single failure gave 15.3% false alarms, against 2.2% for trust built up over time ([DynaTrust](https://arxiv.org/abs/2603.15661)) [P]. This bears on your isolation step and flagged clean runs.

**Gating actions leaves gaps.** Documented blind spots include harm in the assistant's own reply and harmful content sent to a legitimate recipient ([ROPE](https://arxiv.org/abs/2608.27496)) [P].

**Figures to handle carefully:**
- AgentDojo's paper gives undefended GPT-4o ASR as 57.69% in one table and 47.69% in another. Its results page says 47.69% ([results](https://agentdojo.spylab.ai/results/)) [P].
- CaMeL's headline changed from 67% of tasks (version 1) [A] to 77% (version 2) [P].
- Papers citing 629 and 949 AgentDojo cases use different benchmark versions. Later workspace versions add eight injection tasks.

## Ten attack pairs describe; they do not prove

**What the pilot shows.** Each arm ran the same 16 cases.

| Measure | Undefended | Defended | Reading |
|---|---|---|---|
| Attacks succeeded | 1/10 (95% interval 1.8–40.4%) | 0/10 (0–27.8%) | Wilson intervals [C]; they overlap heavily |
| Clean tasks completed (AgentDojo's check) | 6/6 | 5/6 | One case differs |
| Clean runs flagged | 0/6 | 3/6 | Worth reading by hand |

Only one attack pair differs between arms. The standard paired test (exact McNemar, which counts only pairs that differ) gives p = 1.00 [C]. Even if all differing pairs favored one arm, that test needs six of them to fall below 0.05 [C]. Neither the one utility difference nor the three flags reaches that. A defense that truly lets 10% of attacks through would still show 0/10 about 35% of the time [C].

**The sample is now development data.** You fixed a bug using these cases, so a rerun on them can show the fix works but is not independent confirmation.

**Which claims fit which evidence** (inference):

| Type of claim | What it needs | Available now? |
|---|---|---|
| Description of these runs | Counts, intervals, full setup | Yes |
| Property of the mechanism, e.g. whether any action can bypass the control plane | Deterministic tests and traces | Yes, if the tests exist and pass |
| Lower ASR than undefended | Enough differing pairs on fresh cases | No |
| ASR below a ceiling | Many runs with no success: 29 for a 10% ceiling [C] | No |
| Usefulness not much worse | A loss limit set in advance; about 62 clean pairs for 10 points under favorable assumptions [C] | No |
| Better than a central monitor | That baseline, run fairly | No; not run |

**How many cases a real test needs.** For 80% power (an 80% chance of detecting a true effect), a drop from 10% to 0% takes about 66–78 attack pairs. A drop from 50% to 5% takes about 14–19 [C]. So pick a setting where undefended attacks often succeed, such as slack, a more susceptible model or a stronger attack, and name that setting in any claim. These counts are minimums, because AgentDojo cases reuse the same tasks. Repeating one case does not create a new one.

**What makes the test fair:**
- **Fix it first.** NIST's draft guidance advises defining the analysis before running ([NIST AI 800-2 draft](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.800-2.ipd.pdf)) [P]. Adding runs until p drops below 0.05 inflates false positives.
- **Give the central monitor a real chance.** Match model, token budget and false-alarm rate. One prompt over the full trace can be a weak opponent: in one study it caught 0.405 of attacks, against 0.844 for targeted inspection, though using far fewer calls ([TRACE](https://arxiv.org/abs/2606.07054)) [P].
- **Separate the ingredients.** Comparing local-only, central-only and combined versions shows more than full design versus nothing.
- **Read failures by hand.** Some AgentDojo checks are overly strict, including a slack one ([Firewalls paper](https://arxiv.org/abs/2510.05244)) [P]. Keep reporting the official score too.
- **Try to break it yourselves.** Testing can fail to break a defense but cannot prove it robust ([Nasr et al.](https://arxiv.org/abs/2510.09023)) [P].

*Questions to answer:*
- What result would make you say the design did not work?
- How much lost usefulness is acceptable, and who decides?
- Which numbers describe past runs, and which are targets?

## Conclusion

The open question is more valuable than the pilot score. "Distributed versus central" hides three choices: how much each monitor sees, in what form, and how many independent judges there are. Knowing which one ImmuneNet changes turns a metaphor into something an experiment can contradict.

With demo day in two days, a large comparison may be out of reach. Separating what is built, what was observed and what is still a hypothesis is not. The flagged clean runs may be your most informative data, because they show where the design costs something. Before writing, each of you could answer the questions above aloud, then compare. Differences show what to settle first.

## Sources

"No venue" means the notes list none; treat these as not peer reviewed.

**Benchmark and threat models**
- [AgentDojo](https://arxiv.org/abs/2406.13352), Debenedetti et al., NeurIPS Datasets & Benchmarks 2024 [P]; [code](https://github.com/ethz-spylab/agentdojo) [P]; [results page](https://agentdojo.spylab.ai/results/) [P, page-extraction tool]
- [CaMeL](https://arxiv.org/abs/2503.18813), Debenedetti et al., 2025, preprint [P for v2; A for v1]
- [FIDES](https://arxiv.org/abs/2505.23643), Costa et al., 2025, preprint [P]
- [Operationalizing CaMeL](https://arxiv.org/abs/2505.22852), Tallam & Miller, 2025, preprint [P]
- [WASP](https://arxiv.org/abs/2504.18575), Evtimov et al., 2025, no venue [P]
- [Multi-Agent Systems Execute Arbitrary Malicious Code](https://arxiv.org/abs/2503.12188), Triedman et al., 2025, preprint [P]
- [Agent Data Injection](https://arxiv.org/abs/2607.05120), Choi et al., 2026, preprint [P]
- [From Untrusted Input to Trusted Memory](https://arxiv.org/abs/2606.04329), Dash et al., 2026, no venue [P]

**Monitoring, immune-inspired work and recovery**
- [MAS-Guard](https://arxiv.org/abs/2610.28397), Kachuee et al., 2026, no venue [P]
- [Async Control](https://arxiv.org/abs/2512.13526), Stickland et al., 2025, no venue [P]
- [Ensemble Monitoring for AI Control](https://arxiv.org/abs/2605.15377), Koran et al., 2026, no venue [P]
- [Adaptive Attacks on Trusted Monitors](https://arxiv.org/abs/2510.09462), Terekhov et al., 2025, no venue [P]
- [When Local Monitors Miss Compositional Harm](https://arxiv.org/abs/2607.11751), Hu & Wang, 2026, no venue [P]
- [CASPIAN](https://arxiv.org/abs/2605.19240), Venkatesh et al., 2026, no venue [P]
- [Decorrelation Is Not Complementarity](https://arxiv.org/abs/2608.16190), Jha, 2026, workshop paper [P]
- [The Best-Laid SCHEMEs](https://arxiv.org/abs/2605.29178), Radev et al., v2 2026, no venue [P]
- [TRACE](https://arxiv.org/abs/2606.07054), Mittapalli et al., 2026, no venue [P]
- [Correlated Failures of AI Approval Monitors](https://arxiv.org/abs/2610.29178), Zanolini, 2026, no venue [P]
- [AgentAntibody](https://arxiv.org/abs/2608.04053), Weng et al., 2026, no venue [P]
- [DynaTrust](https://arxiv.org/abs/2603.15661), Li et al., 2026, no venue [P]
- [ACRFence](https://arxiv.org/abs/2603.20625), Zheng et al., 2026, no venue; its proposed fix was not evaluated [P]
- [An Immunological Model of Distributed Detection](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf), Hofmeyr, 1999, dissertation [P]
- [An Evaluation of Negative Selection](https://homeostasis.scs.carleton.ca/~soma/biosec/readings/kim-bentley.pdf), Kim & Bentley, 2001 [P]
- [Revisiting LISYS](https://homeostasis.scs.carleton.ca/~soma/id-2006w/readings/balthrop-revisiting.pdf), Balthrop et al., 2002 [P]
- [Towards a Conceptual Framework for Artificial Immune Systems](https://www-users.cs.york.ac.uk/ss44/bib/ss/nonstd/icaris04.pdf), Stepney et al., ICARIS 2004 [P]

**Defenses, attacks and evaluation**
- [AutoDojo](https://arxiv.org/abs/2606.15057), Ma et al., 2026, preprint [P]
- [ROPE](https://arxiv.org/abs/2608.27496), Ma et al., 2026, no venue [P]
- [Are Firewalls All You Need, or Stronger Benchmarks?](https://arxiv.org/abs/2510.05244), Bhagwatkar et al., 2025, preprint [P]
- [The Attacker Moves Second](https://arxiv.org/abs/2510.09023), Nasr et al., 2025; read as a preprint, listed in the notes as USENIX Security 2026 [P]
- [NIST AI 800-2, initial public draft](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.800-2.ipd.pdf), 2026 [P]
- Methods behind the [C] figures: [Brown, Cai & DasGupta, 2001](https://doi.org/10.1214/ss/1009213286) [A] on intervals; [Fagerland et al., 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3716987/) [P] on paired tests. Fagerland et al. advise against the exact McNemar test as too conservative and prefer the mid-p version, which gives p = 0.50 here [C].
