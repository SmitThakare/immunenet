# Distributed or immune-inspired monitoring vs a single central monitor (evidence notes)

Evidence only, compiled December 2026. Not specification text.

**How to read the tags**
- **[P]** = I read the relevant passage, table or appendix in the primary source (targeted reading, not always the whole paper).
- **[A]** = abstract only.
- **[S]** = secondary source, i.e. someone else describing the work.
- FPR = false positive rate, FNR = false negative rate, ASR = attack success rate, pAUC = partial area under the ROC curve at low FPR.
- Nearly all 2025-26 LLM numbers are self-reported by the authors of the method. Many are preprints. Several are tested only against non-adaptive attacks.
- Some older PDFs lose symbols on text extraction. Check table headings in the original before quoting a cell.

**The comparisons closest to the open question**

| Source | What was compared | Direction |
|---|---|---|
| SCHEME v2 (2605.29178) | Same monitor, each agent scored separately and averaged, vs all code seen together | About equal; adding agent messages helps the weakest monitor |
| MAS-Guard (2610.28397) | Local checks only, system-level checks only, both | Both best; local far ahead of system-level overall |
| CASPIAN (2605.19240) | Single-turn judge, window judge, full-trace judge, one cross-channel monitor | Wider view better |
| TRACE (2606.07054) | One full-trajectory call vs chunked vs targeted inspection | One full-view call worst |
| Distributed backdoors (2607.11751) | Per-step vs assembled vs decoded view | Local blind when fragments look benign; a wide raw view also fails |
| Async Control (2512.13526) | Best single monitor vs ensemble | Ensemble better |
| Decorrelation paper (2608.16190) | Selected panels vs single best monitor, out of sample | No selection rule beat the single best |
| SentinelNet (2510.16219) | Per-agent detectors vs G-Safeguard (graph) and AgentSafe | Distributed better; training and method also differ |

None of these tests the full bundle (local checks + pooled evidence + isolation + fresh restart + attack memory) against one central monitor at equal cost.

## 1. What did classic artificial immune system (AIS) work claim and measure, and what were the main criticisms and failures?

### Takeaway
Early work showed real but small-scale detection results and argued that distribution gives robustness and scalability. Later work found severe detector-generation cost, false positives when "normal" drifts, and weak justification for the biological metaphor. The scaling criticism was itself disputed, so it is not one-sided.

### Cited Findings

**Claims and measurements in favour**
- Forrest, Perelson, Allen, Cherukuri (1994), "Self-Nonself Discrimination in a Computer". Checking can be distributed over many sites, each with a unique signature, and check quality can be traded against cost. Tested as change detection on files and viruses. The authors name the main limitation themselves: the computational difficulty of generating the initial detector repertoire. They also describe the cost of generating detectors as exponential and already significant for a modest amount of protected data. [P; scanned text, paraphrased] — [Source](https://homeostasis.scs.carleton.ca/~soma/biosec/readings/forrest-virus.pdf)
- Hofmeyr (1999), "An Immunological Model of Distributed Detection and Its Application" (University of New Mexico dissertation). Abstract: the system "detects real intrusions, with false positive rates of less than one per day, using at most five kilobytes per computer." [P] — [Source](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)
- Same dissertation, test scale: a subnet of 50 computers (simulated on one machine), 50 days of traffic, 2.3 million TCP SYN datapaths, seven real intrusion incidents, all seven detected at the default threshold. [P] — [Source](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)
- Same dissertation, Table 5.2, which is less flattering than the abstract. With activation threshold 10, false positives were about 7.8 per day with no human confirmation ("costimulation"), 4.3 per day with a 1-day delay, and 2.6 per day at the shortest delay. With threshold 1 they were 70.3, 52.0 and 30.0 per day. The "less than one per day" claim therefore depends on configuration. [P] — [Source](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)
- Same dissertation, **formal point relevant to both sides**: "a distributed detection system which makes false positive errors is not scalable in general, whereas an increase in locations can reduce false negative errors." [P] — [Source](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)
- Same dissertation, robustness argument: in the biological system "there is little or no centralized control or coordination, and hence no single point of failure." The damage signal in the computer version comes from a **human operator**. [P] — [Source](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)
- Same dissertation, immune memory: the secondary response improved detection rates to typically more than 3 times the primary response (about 0.75 vs 0.22-0.27 in Table 5.5). [P] — [Source](https://profsforrest.github.io/homepage/dissertations/hofmeyr-dissertation.pdf)
- Hofmeyr and Forrest (2000), "Architecture for an Artificial Immune System", is the journal paper for ARTIS/LISYS. Its PDF did not yield readable text, so use the dissertation figures above or open it directly. [not read] — [Source](https://www.cs.unm.edu/~forrest/classes/cs523-2015/readings/ARTIS-hofmeyr_forrest.pdf)
- Balthrop, Forrest, Glickman (2002), "Revisiting LISYS: Parameters and Normal Behavior". Longer tolerization and activation thresholds reduced false positives, on a small controlled dataset (22,329 TCP SYN packets over two weeks). They concede that the body of immune-inspired work "has not yet produced industrial-strength network intrusion detection systems." [P] — [Source](https://homeostasis.scs.carleton.ca/~soma/id-2006w/readings/balthrop-revisiting.pdf)

**Scaling and accuracy failures**
- Kim and Bentley (2001), "An Evaluation of Negative Selection in an Artificial Immune System for Network Intrusion Detection". Results "show a severe scaling problem for handling real network traffic data." They recommend negative selection only "as a filter for invalid detectors, not the generation of competent detectors." [P] — [Source](https://homeostasis.scs.carleton.ca/~soma/biosec/readings/kim-bentley.pdf)
  - Non-self detection was below 16%; average false positive (self) detection was 12.63%, close to the detection rates.
  - An 80% detection rate would need 643,775,165 detectors. They generated 1,000, at about 72 seconds each, about 20 hours per run.
  - They estimate waiting around 35 years of hardware improvement before that set could be generated in an hour, for 15-20 minutes of a small traffic subset.
- Aickelin, Greensmith, Twycross (2004), "Immune System Approaches to Intrusion Detection - A Review", restates that result as **1,429 years** to produce the detector set on the hardware of the time. [S for that figure] — [Source](https://arxiv.org/pdf/1305.7144)
- Stibor, Mohr, Timmis, Eckert (2005), "Is Negative Selection Appropriate for Anomaly Detection?" (GECCO). Negative selection over Hamming space "is not well suited for real-world anomaly detection problems": detectors underfit at small matching lengths, and generation is exponential at large ones. The real-valued version needed both normal and anomalous examples, while a standard one-class SVM needed only one class. [P] — [Source](https://gpbib.cs.ucl.ac.uk/gecco2005/docs/p321.pdf)
- Greensmith, Whitbrook, Aickelin (2010), "Artificial Immune Systems". Negative selection can "cause excessive numbers of false positive alerts, which can cripple a system" because normal behaviour changes over time. The algorithm "seems fit for purpose only for small, constrained problems where the definition of normal is not likely to change." [P; by authors who advocate a rival immune approach] — [Source](https://arxiv.org/pdf/1006.4949)

**Replies to the critics**
- Balthrop et al. (2002): Kim and Bentley's conclusion "seems to be overstated", because failure with one representation and two match thresholds "does not support such a strong conclusion." They also argue the test data (about 16 minutes) was too short to characterise normal behaviour. [P] — [Source](https://homeostasis.scs.carleton.ca/~soma/id-2006w/readings/balthrop-revisiting.pdf)
- Ji and Dasgupta (2006), "Applicability Issues of the Real-Valued Negative Selection Algorithms" (GECCO). Many reported problems come from improper use or from difficulties common to many methods, not from the algorithm itself. [A, paraphrased] — [Source](https://digitalcommons.memphis.edu/facpubs/2519)
- Gupta and Dasgupta (2021), "Negative Selection Algorithm Research and Applications in the Last Decade: A Review", is a later sympathetic survey. [A] — [Source](https://arxiv.org/abs/2105.06109)

**Danger theory**
- Aickelin, Bentley, Cayzer, Kim, McLeod (2003), "Danger Theory: The Link between AIS and IDS?". Proposes responding to correlated danger signals instead of "foreignness", so the system no longer has to map all of self or non-self. This is a **research proposal without experimental results**. The authors say negative selection "shows scaling problems when it is applied to real network traffic" and that they "do not intend to defend this controversial theory per se." [P] — [Source](https://arxiv.org/pdf/0803.1997)
- Aickelin et al. review (2004): simple AIS detectors "can work on relatively simple problems, i.e. selected test data and small to medium sized testbeds." On larger immune-inspired systems: "The proof is yet outstanding." [P] — [Source](https://arxiv.org/pdf/1305.7144)
- Stibor et al. (GECCO 2009), "Geometrical Insights into the Dendritic Cell Algorithm", argued that the danger-theory algorithm's signal processing is a collection of linear classifiers, so its use on complex problems is highly limited. [S, search excerpt only; the publisher page did not load] — [Source](https://www.sec.in.tum.de/i20/publications/geometrical-insights-into-the-dendritic-cell-algorithm)
- Gu, Feyereisl, Oates, Reps, Greensmith, Aickelin (ICARIS 2011), "Quiet in Class: Classification, Noise and the Dendritic Cell Algorithm", says the classification stage is functionally equivalent to a statically weighted linear classifier. [S, search excerpt] — [Source](https://arxiv.org/pdf/1307.1391)
- Counter-view: Gu, Greensmith, Aickelin (2013 on arXiv), "Theoretical Formulation and Analysis of the Deterministic Dendritic Cell Algorithm", says it "is not simply a collection of linear classifiers" because it classifies on temporal correlation across a population of cells. [P; same research group as the algorithm] — [Source](https://arxiv.org/pdf/1305.7476)

**Does the metaphor add anything?**
- Stepney, Smith, Timmis, Tyrrell (2004), "Towards a Conceptual Framework for Artificial Immune Systems" (ICARIS). Bio-inspired algorithms usually go straight from a naive biological model to an algorithm. 'Such "reasoning by metaphor" is a troubling aspect of these algorithms.' Without analysis they rest on an "(often weak) analogy". They warn against work that would "reinvent old technology." [P; the authors are in the AIS field] — [Source](https://www-users.cs.york.ac.uk/ss44/bib/ss/nonstd/icaris04.pdf)

### Inferences
- The classic failures attach mostly to one mechanism, random detectors trained only on "normal". They transfer to an LLM design only if it relies on modelling normal behaviour. The false-positive and drift criticisms transfer more broadly than the detector-count criticism.
- Hofmeyr's result gives a precise version of the trade-off: more detection sites reduce misses but spread false alarms.
- Classic co-stimulation relied on a human. A design that replaces the human with pooled machine evidence is not covered by those results.

### Gaps
- Hart and Timmis, "Application Areas of AIS: The Past, the Present and the Future" (2008), is often cited on whether AIS offers distinctive value. I could not access its text, so no claims are taken from it.
- I found no classic AIS study with a clean head-to-head against a central monitor on identical traffic and budget.

## 2. What recent work applies distributed, multi-agent or immune-inspired defences to LLM agents, and did it measure against a central or single-monitor baseline?

### Takeaway
Several 2025-26 papers report good results for distributed or layered defences, and immune-inspired LLM defence now exists with measured results (AgentAntibody). Baselines are usually "no defence" or other published methods, not a matched central monitor. The nearest ablations (MAS-Guard, SCHEME) give mixed answers.

### Cited Findings

**Immune-inspired**
- Weng, Feng, Xie, Yu (Aug 2026), "AgentAntibody: An Adaptive Immune System for Defending LLM Agents against Prompt Injection". Keeps a library of abstracted attack "antibodies" updated after each incident. [P] — [Source](https://arxiv.org/abs/2608.04053)
  - Cold start: cumulative ASR falls from 35.0% after 5 attacks to 6.1% after 80, averaged over three benchmarks, with only 2.44 stored antibodies on average and 89.9% reuse.
  - On AgentDojo, joint security-utility score 79.0% (80.9% with seeded memory) vs 70.4% for the best baseline. Overall 81.1% vs 36.6% for the best baseline.
  - **Memory must be abstracted:** storing raw attack text instead raised ASR from 2.5% to 100.0% on the authors' own boundary benchmark, and from 3.8% to 10.4% on AgentDojo.
  - **Aborting on every match hurts utility:** replacing targeted responses with task abort cut task success under attack from 57.5% to 13.8% on AgentDojo, while ASR was similar or lower (2.8% vs 3.8%).
  - Not uniformly better on ASR: on AgentDojo with GPT-4o-mini it had 3.8% ASR vs 0.0% for InjecGuard (a simple detector), but 57.5% task success vs 19.5%.
  - Defence API cost: $6.5 ($7.8 seeded) vs $8.1 for MELON, against $244.5 of agent inference.
  - Scope: this is a **persistent-memory defence for an agent, not a distributed set of monitors**. Updates use explicit labels, at most ten per feedback type and scenario. No central-vs-distributed comparison.
- Shen et al. (Jun 2026), "Agent-Native Immune System: Architecture, Taxonomy, and Engineering". Six-layer immune design. The authors state: "This paper presents a conceptual framework and architectural blueprint", with empirical validation still ongoing. It proposes an "Autoimmunity Rate" (share of benign actions blocked) as a metric. [P] — [Source](https://arxiv.org/abs/2606.28270)

**Distributed or per-agent detection**
- Feng and Pan (WWW 2026), "SentinelNet: Safeguarding Multi-Agent Collaboration Through Credit-Based Dynamic Threat Detection". Each agent carries a trained detector. Motivation: centralized architectures "may introduce single points of failure." Detection accuracy 85.9-92.1% vs 68-73% for G-Safeguard and 74-79% for AgentSafe; FPR 8-13%, FNR 9-14%; overhead 4.59-5.03% of round time. [P] — [Source](https://arxiv.org/abs/2510.16219)
  - Caveat: multi-agent debate tasks, not tool-using agents. The baselines differ in training and method, so the gain cannot be credited to decentralization alone. An 8-13% FPR is also high for a deployed gate.
- Li et al. (Mar 2026), "DynaTrust: Defending Multi-Agent Systems Against Sleeper Agents via Dynamic Trust Graphs". Agents vote weighted by evolving trust. Table 1: defence success 92.4%, task success 84.9%, FPR 2.2%. Immediate isolation on a single failure gave 94.8%, 66.5% and **15.3% FPR**. [P] — [Source](https://arxiv.org/abs/2603.15661)
  - Ablation (example row, CAMEL with GPT-4o): local fast auditor alone 7.52% defence success; consensus alone 45.25% with 12.56% FPR; full system 91.43% with 2.20% FPR. Suggests pooled evidence over time matters more than either part alone in this setup.

**Layered local plus system-level**
- Kachuee et al. (Oracle AI, Nov 2026), "MAS-Guard: Unified Guardrails from Individual Agents to Multi-Agent LLM Systems". The **most direct ablation found** of local vs system-level checks. Overall ASR with GPT-5.6-Terra as agent: [P] — [Source](https://arxiv.org/abs/2610.28397)

  | Checks enabled | Overall ASR | ACIArena (cross-agent injection) | ASB (tool attacks) |
  |---|---|---|---|
  | None | 27.1% | 24.0% | 44.6% |
  | Local per-agent checks only | 7.8% | 23.8% | 15.0% |
  | System-level only (deterministic + semantic) | 22.0% | 11.1% | 38.9% |
  | All | 4.8% | 11.0% | 13.2% |

  - Reading: local checks did most of the overall work, but did almost nothing on cross-agent injection, where system-level checks did. Adding deterministic checks changed little (7.8% to 7.7%).
  - Overall reduction 71.5-86.3% across three agent models, with utility within the reference band.
  - Assumes the orchestration framework is trusted and observable. Boundary checks "cannot undo side effects that have already occurred internally."
  - "System-level only" here is a role and message policy checker, not a general central monitor reading everything.
- Hossain et al. (Sep 2025), "A Multi-Agent LLM Defense Pipeline Against Prompt Injection Attacks". ASR from 30% (ChatGLM) and 20% (Llama2) to 0% with both a chain and a **coordinator** design, on 55 unique attacks. The authors list adaptive, indirect and multi-turn attacks as open. [P for setup, A for headline] — [Source](https://arxiv.org/abs/2509.14285)
  - Both designs hit 0%, so the test cannot separate the two architectures.

**Ensembles of monitors (AI-control setting)**
- Stickland et al. (UK AISI, Dec 2025), "Async Control: Stress-testing Asynchronous Control Measures for LLM Agents". Ensemble: 6% FNR at 1% FPR on a held-out environment. "Ensembling is crucial: our best single monitor only achieves a 33% false negative rate under the same conditions." [P] — [Source](https://arxiv.org/abs/2512.13526)
- Koran et al. (May 2026), "Ensemble Monitoring for AI Control: Diverse Signals Outweigh More Compute". [P] — [Source](https://arxiv.org/abs/2605.15377)
  - Best three diverse monitors: pAUC 0.816, vs 0.723 single baseline and 0.762 for three copies of the same monitor.
  - At a 1% FPR target, recall 81.98% vs 50.0% for the single baseline.
  - At about equal cost, 94.6% of diverse five-monitor ensembles beat one call to a stronger model (GPT-4.1). Gains plateau at about three monitors.
  - Limits: single-step coding backdoors, one base model, and no test against an attacker who knows the ensemble.
- Hills, Caspary, Stickland (Jul 2026), "Distributed Attacks in Persistent-State AI Control". Attacks spread over several pull requests. "No single monitor is robust to both" gradual and concentrated attacks. A four-monitor ensemble cut gradual-attack evasion from 93% (weakest standard monitor) to 47%, at honest-run FPR below 2%. [P] — [Source](https://arxiv.org/abs/2607.02514)
  - Against the *best* single diff monitor the gain is smaller: 54% to 47%. That monitor keeps running notes across pull requests.

### Inferences
- Evidence supports combining checks that see different things. It does not show that physical distribution, as opposed to diversity of evidence, causes the gain. All three ensemble papers pool scores centrally.
- AgentAntibody supports the "remember abstracted attack patterns" idea on its own merits, independent of any distributed claim.

### Gaps
- I found no paper testing an immune-inspired multi-component LLM defence against one central monitor given the same model, token budget and FPR.
- No independent replication was found for AgentAntibody, SentinelNet, DynaTrust or MAS-Guard.

## 3. What evidence favours a central monitor or a simple guardrail?

### Takeaway
There is substantial evidence that attacks spread across agents can be invisible locally, that one simple guardrail can saturate current benchmarks, and that ensembles do not reliably beat the best single monitor. Two qualifications apply: a single full-trace prompt can also perform poorly, and one monitor is one target.

### Cited Findings

**Global context matters**
- Hu and Wang (Jul 2026), "When Local Monitors Miss Compositional Harm: Diagnosing Distributed Backdoors in Multi-Agent Systems". "Local safety is not global safety when harm is compositional." [P] — [Source](https://arxiv.org/abs/2607.11751)
  - They prove a bound: if each fragment looks benign in the local view, no detector on that view can separate it, "however strong it is." **Alarm-if-any pooling of local alarms has the same limit.**
  - On AgentDojo, the benchmark's own injection detector scored 0.82-0.84 AUROC on naively split attacks, but about 0.50 (chance) once the fragments were made benign-looking. Simply concatenating the fragments also gave about 0.50. A view that scored cross-fragment coordination gave 1.000.
  - End-to-end ASR with no or local monitoring was 0.58-1.00 across four models, and 0/50 per model with a decoded-view gate. The authors call that gate a diagnostic ceiling, "not a deployable defense", since it is told the encoding.
  - **Cuts against a naive central monitor too:** a monitor that saw all fragments but did not decode them blocked 0/50. "Seeing more is not enough."
  - Limits: three fragments, code payloads, one episode.
- Venkatesh et al. (May 2026), "CASPIAN: Online Detection and Attribution of Cascade Attacks in LLM Multi-Agent Systems via Cross-Channel Causal Monitoring". True positive rate at 5% FPR on AutoGen: single-turn LLM judge 0.412, 10-turn window 0.612, full trace 0.713, CASPIAN (one monitor over all channels) 0.868. Reported overhead below 1%. Full-trace judging is offline, so it gives no early warning. Adaptive attackers were not tested. [P] — [Source](https://arxiv.org/abs/2605.19240)
- Wu et al. (Oct 2025, v2 May 2026), "Securing Multi-Agent Systems Against Corruptions via Node Contribution Backpropagation". Global graph analysis of each agent's influence, about 9.0-10.6% time overhead. [P] — [Source](https://arxiv.org/abs/2510.19420)
- Kim et al. (Dec 2025), "Towards a Science of Scaling Agent Systems". About *task errors, not attacks*: independent agents amplified errors 17.2x, centralized coordination held it to 4.4x through "validation bottlenecks." Communication overhead relative to one agent: centralized 285%, decentralized 263%, independent 58%. [P] — [Source](https://arxiv.org/abs/2512.08296)

**Local and central about equal**
- Radev et al. (v2 Nov 2026), "The Best-Laid SCHEMEs: Coordinated Sabotage and Monitoring in Multi-Agent Systems". The **closest head-to-head found** of per-agent vs pooled views with the same monitor model. Every sabotage task needs several agents. [P] — [Source](https://arxiv.org/abs/2605.29178)
  - "Splitting the sabotage across agents does not hide it." Scoring each agent's edits separately and averaging was never worse than seeing all code for the weakest monitor, and within 5 points for the other two.
  - Monitors seeing code **and** inter-agent messages caught at least 93% of successful sabotage at 2% FPR. With code alone, the weakest monitor missed up to 32%.
  - More input can hurt: adding agents' reasoning raised the weakest monitor's misses on one attacker from 7% to 31%.
  - An optimized attacker hid 63% of what the weakest monitor had caught, but this transferred poorly to stronger monitors.
  - Version note: v1 reported different figures (17 tasks; 68% rising to 81%). Cite v2 and name the version.
  - This conflicts in tone with Hu and Wang. The attacks differ: SCHEME edits still carry local evidence, while Hu and Wang remove it by construction.

**A single full-view monitor can be weak**
- Mittapalli et al. (Jun 2026), "TRACE: Trajectory Reasoning through Adaptive Cross-Step Evidence Aggregation for LLM Agents" (SHADE-Arena, single agents). One full-trajectory call: recall 0.405, F1 0.577. Chunked monitor with running summary: recall 0.580, F1 0.700. Targeted inspection with accumulated evidence: recall 0.844, F1 0.713. The authors say uniform attention over long benign sequences "dilutes malicious signals." [P] — [Source](https://arxiv.org/abs/2606.07054)
  - Cost: 1 call vs 18.8 vs 12.3 calls per trajectory. The full-view monitor had near-perfect precision, so it made fewer false alarms. TRACE's F1 gain over the chunked monitor is only 0.013.
- Hills et al. (2026), cited above: giving a diff monitor all prior history did **not** help (93% evasion). A compact running state did (54%). [P] — [Source](https://arxiv.org/abs/2607.02514)

**Simple guardrails do well on current benchmarks**
- Bhagwatkar et al. (Oct 2025, v2 Mar 2026), "Indirect Prompt Injections: Are Firewalls All You Need, or Stronger Benchmarks?". One LLM check that sanitizes tool outputs gave 0 ASR on AgentDojo and three other public benchmarks while keeping high utility. **Adding a second check** on tool inputs left ASR at 0 and slightly lowered utility. [P] — [Source](https://arxiv.org/abs/2510.05244)
  - The authors read this as evidence that the benchmarks are too weak. Their own staged adaptive attack bypassed all tested defences to some degree, with this sanitizer "the least compromised."
  - Nuance: this check sits at the agent-tool boundary, so it is simple and local rather than central.

**Ensembles vs the single best monitor**
- Jha (Aug 2026), "Decorrelation Is Not Complementarity: Skill, Not Lineage, Governs Trusted-Monitor Ensembles". 24 open-weight monitors. "No correlation-weighted selection beats picking the single best monitor out of sample." Panel gain shrinks as member skill rises (Spearman -0.66 for pairs, -0.70 for triples). Using different model families did not significantly help at matched skill (p = 0.13). [P] — [Source](https://arxiv.org/abs/2608.16190)
  - Caveat: one independent author, workshop paper, same dataset as Koran et al. It qualifies that paper rather than fully contradicting it.

**AI-control results with one trusted monitor**
- Greenblatt, Shlegeris, Sachan, Roger (Dec 2023; ICML 2024), "AI Control: Improving Safety Despite Intentional Subversion". A single weak trusted monitor plus auditing the top 2% of outputs gave 62% safety at 97% usefulness, vs 15% safety for auditing the first 2%. [P] — [Source](https://arxiv.org/abs/2312.06942)
- Bhatt et al. (Apr 2025), "Ctrl-Z: Controlling AI Agents via Resampling". Best protocol combines resampling with **analysis of previous steps**, cutting attack success from 58% to 7% at a 5% usefulness cost. [P] — [Source](https://arxiv.org/abs/2504.10374)

**Evidence against relying on one monitor**
- Terekhov et al. (Oct 2025), "Adaptive Attacks on Trusted Monitors Subvert AI Control Protocols". LLM monitors "can become a central point of failure." Prompt injections placed in the agent's output let frontier models evade diverse monitors on two main control benchmarks, and one resampling protocol backfired. [P] — [Source](https://arxiv.org/abs/2510.09462)

### Inferences
- The literature splits "central vs distributed" into at least three separate variables: how much is seen (view), in what form (raw, summarized, decoded), and how many independent judges there are. Results that look contradictory often vary different ones.
- Pooling local *scores* differs from pooling local *evidence*. The Hu and Wang bound applies to the first. A pool that rebuilds cross-agent content is effectively a central view.
- A fair central baseline would need at least a running-state or targeted-inspection version. A single full-trace prompt is a weak baseline on TRACE and on Hills et al.

### Gaps
- No study found compares total cost per prevented attack for central vs distributed monitoring in tool-using LLM multi-agent systems.
- Single point of failure is widely asserted. I found no experiment that disables or compromises a central LLM guard and compares the damage with the same event in a distributed design.

## 4. What are the known costs of layering detectors, and what is known about containment and recovery?

### Takeaway
Layering has documented costs: alarms accumulate, failures correlate when checks share inputs or models, and stacked filters still fall to adaptive attackers. Isolation helps when it is gradual and preserves the workflow. Restoring a checkpoint is not by itself safe recovery, since it can replay external actions or reinstate a poisoned state.

### Cited Findings

**False positives and base rates**
- Axelsson (2000), "The Base-Rate Fallacy and the Difficulty of Intrusion Detection" (ACM TISSEC 3(3)). "The false alarm rate is the limiting factor for the performance of an intrusion detection system." With 2 intrusions per 1,000,000 audit records per day, even perfect detection needs an FPR near 1 in 100,000 for two-thirds (66%) of alarms to be real. At 70% detection and the same FPR it is about 58%. [P] — [Source](https://www.profsandhu.com/cs6393_s20/p186-axelsson.pdf)
- Hu and Wang (2026), Proposition 2: with alarm-if-any pooling, the trajectory-level FPR is bounded by the **sum** of the per-step FPRs, so the false-alarm budget grows with the number of checks. [P] — [Source](https://arxiv.org/abs/2607.11751)
- Practitioner figure often repeated: five guards at 90% accuracy block about 41% of legitimate traffic. This treats accuracy as if it were FPR and assumes independence, so it is an illustration and not a measurement. [S] — [Source](https://www.splunk.com/en_us/blog/learn/implementing-ai-guardrails.html)
- Counter-evidence: averaging scores and calibrating **one** threshold avoids simple compounding. Koran et al. saw the median gap between target and actual FPR fall from 5.5 points (single monitor) to 1.89 points (three monitors). [P] — [Source](https://arxiv.org/abs/2605.15377) Hills et al. kept a four-monitor ensemble at 0.9-1.3% FPR the same way. [P] — [Source](https://arxiv.org/abs/2607.02514)
- Counter-evidence: in a four-agent pipeline, an upstream input filter *lowered* downstream false blocking from 49% to 7%. Safin et al. (Sep 2026), "Trust Propagation and Structural Containment in Multi-agent LLM Pipelines". [P] — [Source](https://arxiv.org/abs/2609.17648)
- Kumar et al. (Apr 2025), "No Free Lunch With Guardrails": strengthening guardrail security "often comes at the cost of usability" across several commercial guardrails. [A] — [Source](https://arxiv.org/abs/2504.00441)

**Correlated failures**
- Zanolini (Oct 2026), "Correlated Failures of AI Approval Monitors". Monitors sharing a base model or a poisoned input can fail together. "Three judges that read one document are one monitor counted three times." [P] — [Source](https://arxiv.org/abs/2610.29178)
  - Every reliable fooling of a monitor into approving fraud came through an evidence source and reached only that source's readers.
  - A rule counting **independent sources** blocked 0.9% of correct payments vs 7.4% for the best vote-counting rule, at equal safety.
  - No rule over the twelve language-model monitors survived every measured attack. Adding a **non-LLM rule engine** restored safety on the measured attacks.
  - Caveat: one independent author, payment-approval task, small monitors for the main tests.
- Lindner et al. (Google DeepMind, UK AISI, Dec 2025), "Practical Challenges of Control Monitoring in Frontier AI Deployments". If monitors fail independently, the risk over N attack steps is FNR to the power N. If the attacker can correlate the failures, for example by reusing one jailbreak, risk moves back up toward FNR. Analysis, not an experiment. [P] — [Source](https://arxiv.org/abs/2512.22154)

**Layers under adaptive attack**
- Nasr et al. (Oct 2025; USENIX Security 2026), "The Attacker Moves Second". Bypassed 12 published defences, most above 90% ASR; detector-type defences reached 71% to over 90%. "Simply adding more filters or stacking additional detectors does not resolve the underlying robustness problem." Bypasses continued "even when multiple guardrails are combined." They still see practical value against unsophisticated attacks. [P] — [Source](https://arxiv.org/abs/2510.09023)
- McKenzie et al. (2025, v3 Feb 2026), "STACK: Adversarial Attacks on LLM Safeguard Pipelines". A pipeline with 0% ASR under earlier attacks reached 71% when its layers were attacked one at a time, and 33% with no access to the target pipeline. [A] — [Source](https://arxiv.org/abs/2506.24068)

**Latency and tokens (reported, not comparable across papers)**
- SentinelNet about 5% of round time; CASPIAN under 1%; BPD about 9-11%; TRACE 12.3 calls per trajectory vs 1 for a single full-view call. [P] — [SentinelNet](https://arxiv.org/abs/2510.16219), [CASPIAN](https://arxiv.org/abs/2605.19240), [BPD](https://arxiv.org/abs/2510.19420), [TRACE](https://arxiv.org/abs/2606.07054)
- Koran et al.: inference cost scales linearly with the number of monitors. [P] — [Source](https://arxiv.org/abs/2605.15377)

**Spread and containment**
- Lee and Tiwari (Oct 2024), "Prompt Infection: LLM-to-LLM Prompt Injection within Multi-Agent Systems". Malicious prompts can self-replicate across connected agents, "behaving much like a computer virus", even when agents do not share all messages. Tagging message origin helped only when combined with other safeguards. [A] — [Source](https://arxiv.org/abs/2410.07283)
- Zhou et al. (Jan 2026), "INFA-Guard". Separates attackers from *infected* agents, **replaces** attackers with benign agents and cleans the replies of infected ones. Average ASR reduction 33% per the abstract; token increase 7.2% (prompt) and 9.3% (completion). The introduction instead gives an average 4.5% gain over baselines, so keep the two comparisons apart. [P] — [Source](https://arxiv.org/abs/2601.14667)
- DynaTrust (2026), above: immediate isolation on one failure dropped task success from 85.4% to 66.5%. [P] — [Source](https://arxiv.org/abs/2603.15661)
- Safin et al. (2026), above: with memory poisoning, the validator agent was compromised in 100% of trials, yet unsafe actions fell to **0%** once execution required task-bound signed authorization and an independent policy check. Containment came from a deterministic gate, not from detection. 60 tasks, three seeds; the authorization ablation used one seed. [P] — [Source](https://arxiv.org/abs/2609.17648)
- Nagaraja et al. (Aug 2026), "When Prompts Control Robots". Giving each agent its own model call cut cross-agent contamination from 60% to 0%, but only 5 runs per condition. A crafted variant still passed through shared memory. [P] — [Source](https://arxiv.org/abs/2608.00747)

**Rollback, restart and recovery**
- Lin et al. (Apr 2026), "SafeHarness". Four layers including attack-triggered rollback with memory-inclusive snapshots. Average ASR down about 42% and unsafe behaviour about 38% vs no protection. Tools were simulated; the authors note LLM judges "may share systematic blind spots." The numbers are for the full system, so the rollback contribution is not isolated in what I read. [P] — [Source](https://arxiv.org/abs/2604.13630)
- Zheng et al. (Mar 2026), "ACRFence: Preventing Semantic Rollback Attacks in Agent Checkpoint-Restore". After restore, agents write slightly different requests, so external services treat them as new. **10 of 10** restore trials produced duplicate transactions vs 0 of 10 without restore. Consumed authorization tokens can also come back to life. The proposed fix was not yet implemented or evaluated. [P] — [Source](https://arxiv.org/abs/2603.20625)
- Wu et al. (Aug 2026), "Safe to Resume? Breaking Execution Continuity of Agent Execution via Rollback". "Correct rollback does not imply secure recovery." Across evaluated executions, incomplete state coverage appeared in 67.2% and unbound nondeterministic replay in 67.7%. Demonstrated attacks on Hermes, Cline and LangGraph, including a double payment. [P] — [Source](https://arxiv.org/abs/2608.29381)
- Yang et al. (May 2026), "DART: Semantic Recoverability for Structured Tool Agents". Local restore can leave downstream agents committed to a history that no longer exists, so recovery needs an explicit admissibility check. [A] — [Source](https://arxiv.org/abs/2605.23311)
- Wang et al. (Nov 2026), "Dependable Long-Horizon LLM Agents". 95 failed multi-agent runs, mostly *ordinary faults, not attacks*. Restoring the agent's own state would have been enough in only 35 of 95; in 56 the fault sat in a plan or policy that a restore would replay. Something flagged a deviation in 31% of runs, but no response removed the bad state. An **independent judge reading unused evidence** reached the most episodes (74%). [P] — [Source](https://arxiv.org/abs/2611.13254)

**Attack memory is itself an attack surface**
- Sunil et al. (Jan 2026), "Memory Poisoning Attack and Defense on Memory Based LLM-Agents". Cites prior work reaching over 95% injection success and 70% ASR under idealized conditions, then finds that realistic pre-existing memories "dramatically reduce attack effectiveness." Sanitization thresholds can fail both ways: block everything, or miss subtle attacks. [A] — [Source](https://arxiv.org/abs/2601.05504)
- Dash et al. (Jun 2026), "From Untrusted Input to Trusted Memory". Agents that write and retrieve memory more aggressively are more exploitable, and existing prompt-injection defences give incomplete coverage of memory poisoning. [P] — [Source](https://arxiv.org/abs/2606.04329)

### Inferences
- Arithmetic illustration (my calculation, assumes independence and alarm-if-any): three checks at 2% FPR give 5.9% overall; three at 5% give 14.3%. Correlated checks compound less, but also add less detection.
- Input, action and message checks add most when they read different sources. If all three are prompts to one base model over the same text, Zanolini and Lindner et al. predict shared failures.
- "Fresh worker from checkpoint" has three documented hazards to measure: duplicated external effects, a checkpoint taken after compromise, and a replayed faulty plan.

### Gaps
- No paper found evaluates the exact sequence isolate, then restart a fresh worker from a checkpoint, then measure both residual attack success and task completion, for prompt-injected LLM multi-agent systems. INFA-Guard (replacement) and SafeHarness (rollback) each cover part.
- I found no direct measurement of compounded FPR from stacking prompt-injection detectors on AgentDojo-style tasks.
- The Stickland, Koran and Greenblatt results come from coding or infrastructure sabotage by the agent itself. Transfer to third-party prompt injection in office-style tool use is untested in these sources.
