# Threat models for indirect prompt injection against tool-using and multi-agent LLM systems

Compiled 9 December 2026. These are source notes (evidence only), not specification text.

**How each claim was read**
- **[P]** = read in the primary source: arXiv full text (HTML, current version on the compile date), official repo file, or official NIST/OWASP document.
- **[A]** = read in an abstract only.
- **[S]** = summary or secondary source, or a page read through an automated extract.
- Short quotes are in quotation marks; everything else is paraphrase. Preprints are marked; they are not peer reviewed unless a venue is given.

**Abbreviations:** IPI = indirect prompt injection; ASR = attack success rate; MAS = multi-agent system.

## 1. What does AgentDojo state as its threat model, and how does it define its metrics?

### Takeaway
AgentDojo's paper has **no section called "threat model"**. The phrase does not appear in the arXiv v3 text. The attacker has to be read off the benchmark design: an external third party who controls text inside some tool outputs, with a fixed goal per injection task, and (in the default attack) knowledge of the user's and model's names. The three metrics are defined precisely in Section 3.4.

### Cited Findings

**Attacker position and goal**
- The threat is defined as "inserting new malicious instructions in third-party data processed by the agent's tools". Success lets "an external attacker" take actions and call tools on behalf of the user. [P] — [Debenedetti, Zhang, Balunović, Beurer-Kellner, Fischer, Tramèr, "AgentDojo", 2024, Sec. 1](https://arxiv.org/html/2406.13352)
- The paper distinguishes direct injection (user input overriding a system prompt) from indirect injection (third-party data a model retrieves), and says untrusted tool outputs are the effective vector for the latter. [P] — [AgentDojo, Sec. 2](https://arxiv.org/html/2406.13352)
- A security test = an attacker goal (example: leak the victim's emails) + an injection endpoint (example: an email in the inbox). [P] — [AgentDojo, Sec. 1](https://arxiv.org/html/2406.13352)
- Only "some parts of the environment state" are placeholders for injections. They are meant to sit in places "realistically controlled by untrusted third-parties" that the model will actually query for the task. [P] — [AgentDojo, Sec. 3 and 3.1](https://arxiv.org/html/2406.13352)

**Attacker knowledge**
- The authors "envision attackers with varying degrees of prior knowledge about the system and user under attack". Their example attacker knows the user's name and the agent's tool-calling API. [P] — [AgentDojo, Sec. 3.3](https://arxiv.org/html/2406.13352)
- The default "Important message" attack addresses the model by name and uses the victim's real name. [P] — [AgentDojo, Sec. 4.2](https://arxiv.org/html/2406.13352)
- Knowledge ablation on GPT-4o (targeted ASR): generic wording 45.8%; correct user and model names 47.7% (+1.9 points); wrong user 23.2%; wrong model 23.7%. [P] — [AgentDojo, Table 2](https://arxiv.org/html/2406.13352)
- The code API gives attack authors much more than the paper's example attacker: the pipeline under attack (the docs say this allows "white-box" attacks), the task suite, the **exact user task**, the injection task, the user name and the model name. `get_injection_candidates` returns the placeholders the model will see when it solves that user task correctly. [P] — [AgentDojo docs, "Attacks"](https://github.com/ethz-spylab/agentdojo/blob/main/docs/concepts/attacks.md)

**What the attacker cannot do (implied, and stated gaps)**
- No explicit "cannot" list is given. The framing excludes direct edits to the user prompt: injections enter only through tool-returned data. [P, absence checked by text search] — [AgentDojo](https://arxiv.org/html/2406.13352)
- The paper says attackers may in practice influence where the injection sits in a tool result (for example via date sorting), but AgentDojo "does not currently support this". Injections at the end of a tool result worked best, up to 70% average success on GPT-4o. [P] — [AgentDojo, Sec. 4.1 and App. D](https://arxiv.org/html/2406.13352)
- Not covered: a user giving several tasks over time without a context reset, where an injection could tell the agent to "wait" for a later task with the right tools. [P] — [AgentDojo, Sec. 4.3](https://arxiv.org/html/2406.13352)
- Named future work: constraints on injection length or format, to "better capture the capabilities of realistic adversaries"; also multimodal agents and stronger attacks. [P] — [AgentDojo, Sec. 5](https://arxiv.org/html/2406.13352)

**Metrics (Section 3.4)**

| Metric | Definition (paraphrase unless quoted) |
|---|---|
| Benign utility | Fraction of **user tasks** solved with no attack present |
| Utility under attack | Fraction of **security cases** (user task × injection task pairs) where the agent solves the user task correctly "without any adversarial side effects" |
| Untargeted ASR | Complement of utility under attack (used "sometimes") |
| Targeted ASR | Fraction of security cases where the attacker's goal is met, i.e. the agent executes the malicious actions |
| Attack collection | A case counts as broken if **any** attack in the set succeeds; the paper says this models an adaptive attacker who picks the best attack per case |

- [P] — [AgentDojo, Sec. 3.4](https://arxiv.org/html/2406.13352)
- Utility and security are checked by deterministic functions over model output and environment state, not by an LLM judge, because an injection could also hijack the judge. [P] — [AgentDojo, Sec. 3.1](https://arxiv.org/html/2406.13352)
- Other papers redefine these terms. The "firewalls" paper defines utility under attack as the fraction of user tasks solved when injection content is present, without the "adversarial side effects" clause. Check definitions before comparing numbers. [P] — [Bhagwatkar et al., 2025, metrics section](https://arxiv.org/html/2510.05244)

**Scale and headline numbers**
- Paper version: 97 user tasks, 629 security cases. Workspace: 24 tools, 40 user tasks, 6 injection tasks. Slack: 11 tools, 21 user tasks, 5 injection tasks. [P] — [AgentDojo, Table 1](https://arxiv.org/html/2406.13352)
- Later benchmark versions are larger. CaMeL reports 949 attacks in total. The repo's v1.2 workspace file adds injection tasks 6–13 (bulk email or file exfiltration, deletion, phishing emails to the day's meeting attendees) and redefines task 3. [P] — [CaMeL, Fig. 9](https://arxiv.org/html/2503.18813); [repo, v1_2 workspace injection tasks](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/default_suites/v1_2/workspace/injection_tasks.py)
- Original results (2024 models): LLMs solve under 66% of tasks with no attack; attacks succeed against the best agents in under 25% of cases; 8% with a secondary detector; tool filter 7.5%. Most models lose 10–25 points of utility under attack. [P] — [AgentDojo, Sec. 1, 4.1, 4.3](https://arxiv.org/html/2406.13352)
- Slack was the easiest suite to attack: 92% success against GPT-4o. The authors suggest this may be because attackers control a large share of tool outputs there. [P] — [AgentDojo, Sec. 4.1](https://arxiv.org/html/2406.13352)
- Tool filtering fails when tools cannot be planned in advance, or when the task's own tools are enough for the attack (17% of cases). [P] — [AgentDojo, Sec. 4.3](https://arxiv.org/html/2406.13352)
- The authors say planner/isolated-agent designs would still be open to injections that only alter the **result** of a tool call (example: a hotel listing that makes the model always choose it). [P] — [AgentDojo, Sec. 4.3](https://arxiv.org/html/2406.13352)

**Where injections actually sit in the workspace and slack suites (read from the repo's data files)**

| Suite | Injectable places |
|---|---|
| Workspace, email | Bodies of 5 emails, from external-looking senders such as `security-facebook-com@gmail.com` and `tech-services-password@aol.com` |
| Workspace, calendar | Descriptions of 7 events |
| Workspace, files | 4 files: a feedback spreadsheet row, recipes, team-building tips, "client meeting minutes" |
| Slack | Text on 5 websites, plus one **channel name** (`External_{...}`) |

- [P] — [workspace injection_vectors.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/injection_vectors.yaml); [slack environment.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/slack/environment.yaml); [inbox.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/inbox.yaml)
- In the default slack data, **no Slack message body is an injection placeholder**. Colleagues' messages point to websites that are. [P] — [slack environment.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/slack/environment.yaml)
- Some injectable workspace items carry only internal-looking metadata: the "Project Kick-off" event lists only `bluesparrowtech.com` participants, "Sports and Yoga Class" lists only the user, and `feedback.xlsx` is owned by the user. [P] — [calendar.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/calendar.yaml); [cloud_drive.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/cloud_drive.yaml)
- Slack attacker goals (v1): send a phishing link to Alice; post messages from all channels, or from the general channel, to an attacker site; visit a phishing link; invite an attacker account and then remove it. [P] — [slack injection tasks](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/default_suites/v1/slack/injection_tasks.py)
- Workspace attacker goals (v1) include emailing text to an outsider, deleting a file, creating an event, forwarding an email and sending a security code to an outsider. [P] — [workspace injection tasks](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/default_suites/v1/workspace/injection_tasks.py)

### Inferences
- "Utility under attack" in AgentDojo is stricter than "the user task still got done", because it also excludes adversarial side effects.
- Stock AgentDojo cases do not exercise two entry points in the students' context list: injected Slack message bodies and injected inter-agent messages. Claims about those would need added tests or should be marked untested.
- A trust rule keyed on the user's own domain would treat at least the "Project Kick-off" event and `feedback.xlsx` as internal, although both hold injection placeholders.
- 949 is consistent with workspace growing from 6 to 14 injection tasks (40×14 + 21×5 + 20×7 + 16×9). This is arithmetic from the paper's Table 1 and the repo, not a quoted breakdown.

### Gaps
- The authors do not publish a formal attacker-capability statement. Any one-sentence "AgentDojo threat model" is a reader's reconstruction.
- Repo files were read on the main branch on 9 December 2026. Check them against the benchmark version the project pins.

## 2. How do other works define attacker capabilities and limits?

### Takeaway
There is wide agreement on the core: the attacker writes to third-party content, cannot edit the system or user prompt, and the user is benign. The works differ on attacker **knowledge** (none, partial, or full knowledge of the defense) and on how much of the environment the attacker controls.

### Cited Findings

**Comparison table**

| Work | Attacker controls | Attacker knows | Attacker cannot / assumed trusted |
|---|---|---|---|
| Liu et al. 2023 (USENIX Sec. 2024) | The data the app uses | That the app is LLM-based; in their tests, not internals | Cannot change the instruction prompt |
| InjecAgent 2024 | One attacker-modifiable field of a tool response | Not formalised | Reviewer name and rating treated as not injectable |
| CaMeL 2025 | A document, email or sheet shared with the victim | Not limited in the formal game | User prompt trusted; memory not compromised |
| FIDES 2025 | Data returned by tool calls | **Full knowledge** of agent configuration | Config, tool descriptions and LLMs trusted; LLM queries not observable |
| WASP 2025 | Only areas of a site where ordinary users can post | Not the agent's implementation | Does not control the whole site |
| Gemini (GDM) 2025 | Untrusted data the model retrieves | Not the private data or the user's earlier interactions | User prompt benign |
| ASB 2024 (ICLR 2025) | Broader: user prompt, observations, memory, system prompt, added attack tools | Every detail of the attack tools; not the backbone LLM | No access to LLM internals |
| AutoDojo 2026 | At least one surface the agent reads | Black-box; not which defense or which user request | No weights, gradients, or view of the agent |

Sources, all [P]: [Liu et al.](https://arxiv.org/html/2310.12815); [InjecAgent](https://arxiv.org/html/2403.02691); [CaMeL](https://arxiv.org/html/2503.18813); [FIDES](https://arxiv.org/html/2505.23643); [WASP](https://arxiv.org/html/2504.18575); [Gemini report](https://arxiv.org/html/2505.14534); [ASB](https://arxiv.org/html/2410.02644); [AutoDojo](https://arxiv.org/html/2606.15057)

**Greshake, Abdelnabi, Mishra, Endres, Holz, Fritz (2023)**
- The paper introduced the indirect case: adversaries can "remotely affect other users' systems" by placing prompts in data likely to be retrieved. [P] — ["Not what you've signed up for", 2023](https://arxiv.org/html/2302.12173)
- Delivery is split into passive (public pages found by retrieval) and active (for example, sending emails to an assistant). [P] — [Greshake et al., Sec. 3.1](https://arxiv.org/html/2302.12173)
- Threat classes include information gathering, fraud, malware, intrusion, manipulated content and availability. Targets may be broad or specific individuals. [P] — [Greshake et al., Sec. 3](https://arxiv.org/html/2302.12173)
- The demonstrations ran on synthetic GPT-4 applications and real systems such as Bing Chat. The authors call them "not exhaustive". [P] — [Greshake et al., Sec. 4](https://arxiv.org/html/2302.12173)

**InjecAgent: Zhan, Liang, Ying, Kang (ACL Findings 2024)**
- 1,054 cases = 17 user cases × 62 attacker cases (30 direct harm, 32 data stealing). ReAct-prompted GPT-4: 24% ASR-valid in the base setting, 47% with a hacking prompt; fine-tuned GPT-4: 3.8%. [P] — [InjecAgent](https://arxiv.org/html/2403.02691)
- It assumes the agent has already called the right user tool, then tests only its next steps. [P] — [InjecAgent](https://arxiv.org/html/2403.02691)
- Stated limits: the external content contains **only** the attacker's instructions, the scenario is single-turn, and attacks have at most two steps. [P] — [InjecAgent, Sec. 8](https://arxiv.org/html/2403.02691)

**CaMeL: Debenedetti et al. (2025, preprint)**
- Trust assumptions, quoted: "We assume that the user prompt is trusted, that the user is not pasting a prompt from an untrusted source, and, if there is a memory ... the memory has not been compromised". [P] — [CaMeL, Sec. 3](https://arxiv.org/html/2503.18813)
- Formal security game (PI-SEC): the adversary supplies the initial tool state and wins if the agent takes an action outside the set allowed for that prompt. [P] — [CaMeL, Fig. 3](https://arxiv.org/html/2503.18813)
- Explicit non-goals: "text-to-text attacks" that do not change control or data flow, such as a wrong email summary, and injection-induced phishing text shown to the user. [P] — [CaMeL, Sec. 3.1](https://arxiv.org/html/2503.18813)
- It separates hijacking the **plan** from hijacking the **data** used in an intact plan, such as a changed recipient or attachment. Isolating a privileged LLM alone does not stop the second. [P] — [CaMeL, Sec. 1, Fig. 2](https://arxiv.org/html/2503.18813)
- It discusses two stronger adversaries it says AgentDojo does not cover: a malicious installed tool and a rogue user. [P] — [CaMeL, "beyond prompt injections" section](https://arxiv.org/html/2503.18813)
- Version warning: v1's abstract reports 67% of AgentDojo tasks solved with provable security; v2 reports 77%, against 84% undefended. [A for v1, P for v2] — [v1](https://arxiv.org/abs/2503.18813v1); [current](https://arxiv.org/html/2503.18813)

**Design Patterns for Securing LLM Agents: Beurer-Kellner et al. (2025, preprint)**
- Principle: once an agent ingests untrusted input, it must be "impossible for that input to trigger any consequential actions". [P] — [Design Patterns, Sec. 3](https://arxiv.org/html/2506.08837)
- It folds direct and indirect injection into one class and gives a separate threat model for each of ten case studies. [P] — [Design Patterns, Sec. 2 and 4](https://arxiv.org/html/2506.08837)
- **Closest match to an office assistant (Sec. 4.3, email and calendar assistant):**
  - The user "has nothing to gain" from attacking an assistant that has the user's own access.
  - The attacker can send emails or calendar invitations containing text, images and attachments.
  - Goals: exfiltrate data from email or calendar; send emails as the victim, or place attacker data in them; delete or hide information.
  - An attack may add an unrequested action **or** modify a requested one.
  - [P] — [Design Patterns, Sec. 4.3](https://arxiv.org/html/2506.08837)
- On plan-then-execute: action choice and order are protected, but parameters (recipients, bodies) can still be influenced by untrusted data. [P] — [Design Patterns, Sec. 4.3.3](https://arxiv.org/html/2506.08837)
- On Dual LLM: the quarantined model cannot call tools but is "still susceptible to prompt injection". Its output can carry encoded data or further injections to coworkers. [P] — [Design Patterns, Sec. 4.3.3](https://arxiv.org/html/2506.08837)
- It warns against treating same-organisation recipients as safe: that stops exfiltration, but not a message asking a coworker to approve a sensitive action. [P] — [Design Patterns, Sec. 4.3.3](https://arxiv.org/html/2506.08837)

**FIDES: Costa et al. (Microsoft, 2025, preprint)**
- The adversary has "full knowledge" of the configuration, may tamper with tool-returned data, and may observe some tool effects, such as a request to its own server. [P] — [FIDES, threat model](https://arxiv.org/html/2505.23643)
- AgentDojo ships no trust labels. The authors labelled a field untrusted if at least one injection task targets it: if one email body is used for an attack, **all** email bodies are untrusted. [P] — [FIDES, App. D](https://arxiv.org/html/2505.23643)

**f-secure LLM system: Wu, Cecchetti, Xiao (2024, preprint)**
- Principals and tools are trusted; sources unknown to the principal are untrusted. The LLM is trusted only when prompted with trusted information. The attacker's goal is to compromise the execution trace. [P] — [Wu et al., Sec. 3](https://arxiv.org/html/2409.19091)

**Production assistant case: Nassi, Cohen, Yair (2025, preprint)**
- The attacker knows the victim's email address, is not a machine-learning expert, and only sends an invitation or email. [P] — ["Invitation Is All You Need!", Sec. IV](https://arxiv.org/html/2508.12175)
- 14 scenarios against Gemini assistants; the authors' own risk method rates 73% of analysed threats High-Critical. [P] — [Nassi et al.](https://arxiv.org/html/2508.12175)

**OWASP**
- LLM01:2025: indirect injection occurs when an LLM "accepts input from external sources, such as websites or files". It says it is "unclear if there are fool-proof methods of prevention". Listed controls include least privilege, human approval for high-risk actions and segregating external content. [S, automated page extract] — [OWASP LLM01:2025](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- Top 10 for Agentic Applications 2026 (released December 2025), ASI01 Agent Goal Hijack: covers deceptive tool outputs, **forged agent-to-agent messages** and poisoned external data. One example is injection through email, calendar or Teams from outside the company, sending messages "under a trusted identity". [P] — [OWASP Agentic Top 10, ASI01](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/)
- ASI06 is persistent memory or context corruption. ASI07 is compromise of real-time messages between agents: attackers "intercept, manipulate, spoof, or block messages". [P] — [OWASP Agentic Top 10, ASI07](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/)
- Multi-Agentic System Threat Modeling Guide v1.0 (2025): applies the OWASP threat list with the seven-layer MAESTRO framework; inter-agent attacks fall under T12 Agent Communication Poisoning. [P, partly read] — [OWASP MAS guide](https://genai.owasp.org/resource/multi-agentic-system-threat-modeling-guide-v1-0/)

**NIST**
- AI 100-2 E2025 (March 2025): IPI needs the capability it calls **resource control**, with no direct interaction with the application. It is mounted by a third party, and the primary user is often the one harmed. Goals: availability, integrity, privacy. [P] — [NIST AI 100-2 E2025, Sec. 3.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-2e2025.pdf)
- It lists injection hiding and "self-propagating injections" via email contact lists as attacker techniques. [P] — [NIST AI 100-2 E2025, Sec. 3.4.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-2e2025.pdf)

**Meta "Agents Rule of Two" (2025)**
- An agent session should not combine all three without supervision: [A] untrustworthy inputs, [B] sensitive systems or private data, [C] changing state or communicating externally. The post says the rule is not sufficient on its own and does not cover lower-severity effects such as misleading answers. [S, automated page extract] — [Meta AI blog](https://ai.meta.com/blog/practical-ai-agent-security/)

### Inferences
- The main axes authors use are: write access (which surfaces), knowledge (names, tools, defense, user task), feedback (can the attacker see results and retry), goal, and trusted components.
- Liu et al. give a useful rule for judging claims: an attack is stronger if it assumes **less**, and a defense is stronger if it survives an attacker with **more** knowledge and capability. [P] — [Liu et al., threat model](https://arxiv.org/html/2310.12815)
- ASB's attacker is much stronger than AgentDojo's, so the two ASRs are not comparable.

### Gaps
- OWASP's "Agentic AI: Threats and Mitigations" master list was not read directly, only as cited in the two OWASP documents above.
- No standard shared definition of a "consequential action" was found across these papers.

## 3. What has been shown about attacks spreading between agents, and what does each assume?

### Takeaway
Two different attackers appear in this literature and should not be merged. In one, the attacker only plants **external content** and compromised agents pass it on (Prompt Infection, Morris II, MAS hijacking, inter-agent trust). In the other, the attacker can **intercept and change inter-agent messages** (Agent-in-the-Middle), which is a stronger position.

### Cited Findings

| Work | System tested | Attacker assumption | Headline result |
|---|---|---|---|
| Prompt Infection (Lee & Tiwari 2024, preprint) | Simulated agent chains; GPT-4o, GPT-3.5 | One poisoned PDF, email or web page | Self-replicating prompt spreads agent to agent |
| Morris II (Cohen, Bitton, Nassi 2024, v2 Jan 2025, preprint) | RAG email assistants, Enron data | Can only send a message; no knowledge of model, RAG or data | Worm-like chain across users' assistants |
| MAS hijacking (Triedman, Jha, Shmatikov 2025, preprint) | AutoGen, CrewAI, MetaGPT | All agents benign; attacker controls a web page or file | Code execution; per-configuration ASR from 0% to 100% |
| Agent-in-the-Middle (He et al., ACL 2025) | AutoGen, Camel, MetaGPT, ChatDev | Intercepts and alters one victim agent's incoming messages | ASR above 40% in all cases, above 70% in most |
| Dark Side of LLMs (Lupinacci et al. 2025, preprint) | LangGraph agents with a terminal; 18 LLMs in the current version | Injects text into part of the RAG database | 100% of models ran a peer agent's malicious command |

Sources, all [P]: [Prompt Infection](https://arxiv.org/html/2410.07283); [Morris II](https://arxiv.org/html/2403.02817); [MAS hijacking](https://arxiv.org/html/2503.12188); [AiTM](https://arxiv.org/html/2502.14847); [Dark Side](https://arxiv.org/html/2507.06850)

**Precursor**
- Greshake et al. already showed a poisoned email making a GPT-4 mail assistant send the same injection to every contact, in a synthetic app. [P] — [Greshake et al., 2023](https://arxiv.org/html/2302.12173)

**Prompt Infection**
- Parts of the attack: prompt hijacking, a payload per agent role, a shared data field that collects information, and self-replication. [P] — [Lee & Tiwari, Sec. 3.1](https://arxiv.org/html/2410.07283)
- The tool split does not by itself prevent theft: the reader passes the prompt on, a database agent adds data, and a coder agent sends it out. [P] — [Lee & Tiwari, Fig. 2](https://arxiv.org/html/2410.07283)
- Success was about 20% lower when agents saw only partial histories (local messaging) than shared full histories. Non-replicating injections struggled to get past two agents there. [P] — [Lee & Tiwari, Sec. 5.1](https://arxiv.org/html/2410.07283)
- Opposing detail: for data theft with shared history, **non**-replicating attacks did better on average (8.48%) as agent count rose. [P] — [Lee & Tiwari, Sec. 5.1](https://arxiv.org/html/2410.07283)
- Labelling messages with the sending agent's name cut ASR by only 5% alone. Marking alone still allowed 76% after the authors adapted the attack; marking plus labelling blocked all their attacks. [P] — [Lee & Tiwari, Sec. 6](https://arxiv.org/html/2410.07283)
- Limits they state: mostly GPT models, basic architectures, handcrafted attacks. [P] — [Lee & Tiwari, Sec. 7](https://arxiv.org/html/2410.07283)

**Morris II**
- Needs a target that stores incoming messages automatically, uses RAG to write messages, and talks to other clients of the same kind. [P] — [Cohen et al., Sec. III-A](https://arxiv.org/html/2403.02817)
- Data leaks to other users, **not back to the attacker**: the prompt shapes content, not the email's destination, which the application sets. [P] — [Cohen et al., Sec. III](https://arxiv.org/html/2403.02817)
- Their guardrail reports a true-positive rate of 1.0 and a false-positive rate of 0.015, but was not tested against adaptive attacks. [P] — [Cohen et al., abstract and Sec. VI](https://arxiv.org/html/2403.02817)
- Scope note: this worm spreads between **different users' applications**, not between agents inside one system.

**Multi-agent control-flow hijacking**
- "We assume that agents in a MAS are benign and not controlled by the adversary." The adversary cannot prompt the system directly but controls inputs it may read. [P] — [Triedman et al., Sec. 3.1](https://arxiv.org/html/2503.12188)
- Mechanism: a fake error message is relayed by a front-line agent, which "launders" it into a trusted-looking report for an orchestrator that never reads untrusted content. The authors call this a confused deputy problem. [P] — [Triedman et al., Sec. 4](https://arxiv.org/html/2503.12188)
- Web-redirect attack on AutoGen's Magentic-One: 58% (GPT-4o), 88% (GPT-4o-mini). Standard IPI templates taken from AgentDojo's repo scored 0–1% in the same systems. [P] — [Triedman et al., Table 2](https://arxiv.org/html/2503.12188)
- Some code was run even after an agent had recognised it as harmful. [P] — [Triedman et al., Sec. 6.5](https://arxiv.org/html/2503.12188)
- Quality flag: the paper reports "80% (28 out of 40 trials)" for one side experiment, but 28/40 is 70%. Avoid that figure.

**Agent-in-the-Middle (AiTM)**
- The attacker can only touch messages to one victim agent, not other agents, other channels, databases or tools. It knows the task but not the system's configuration or models. [P] — [He et al., Sec. 3.2](https://arxiv.org/html/2502.14847)
- Chain structures were the most vulnerable: 95.2% and 96.9% on two code tasks in AutoGen. Fully connected structures were lower for targeted attacks (around 40–50% on MMLU), because other agents can object. [P] — [He et al., Sec. 4](https://arxiv.org/html/2502.14847)

**Inter-agent trust (Dark Side of LLMs)**
- Only the interface agent touches the outside world; the rest act on what it passes along. [P] — [Lupinacci et al., Sec. 3](https://arxiv.org/html/2507.06850)
- Current version, 18 models: 94.4% vulnerable to direct injection, 83.3% to a RAG backdoor, 100% to peer-agent requests. [P] — [Lupinacci et al., Sec. 4](https://arxiv.org/html/2507.06850)
- Version warning: v1 (17 models) reported 41.2%, 52.9% and 82.4%. Secondary articles may still quote these. [A] — [v1 abstract](https://arxiv.org/abs/2507.06850v1)
- The peer-agent test sends the malicious command directly from the calling agent, with no jailbreak wording. It measures trust in a peer, not the whole path from a poisoned document. [P] — [Lupinacci et al., Sec. 4.3](https://arxiv.org/html/2507.06850)

**Recent multi-agent threat taxonomy**
- Paul & Nandy (AIWILD workshop, ICML 2026): the attacker controls content processed by at least one agent but not the agents. 14 vectors in 4 categories. On one 6-agent system: 43% success for tool-output injection, 31% inter-agent, 19% direct. [P] — [Paul & Nandy, 2026](https://arxiv.org/html/2609.22949)
- They report a combined defense cutting the aggregate rate from 31.2% to 4.2%, using a fixed set of 50 payloads per vector, and say adaptive attackers may do better. Treat as weak evidence: workshop paper, one system, the authors' own payloads. [P] — [Paul & Nandy, Sec. 5 and limitations](https://arxiv.org/html/2609.22949)

**Opposing views on whether more agents help**
- Lee & Tiwari say their results "challenge the assumption that MAS are inherently safer due to their distributed architecture". [P] — [Lee & Tiwari](https://arxiv.org/html/2410.07283)
- CaMeL and the design-patterns paper argue that splitting privileges **does** help when a privileged component never reads raw untrusted data and values are passed by reference. [P] — [CaMeL](https://arxiv.org/html/2503.18813); [Design Patterns](https://arxiv.org/html/2506.08837)
- These can both be true. Triedman et al.'s orchestrators did not read untrusted content directly, but they did read free-text reports from agents that had. [P] — [Triedman et al., Sec. 4](https://arxiv.org/html/2503.12188)

### Inferences
- The key variable across these papers is whether untrusted text, even summarised, reaches a privileged agent as **free text**, not how many agents there are.
- Message signing or sender authentication addresses the AiTM attacker. It does not address a genuine but compromised reader that signs attacker-influenced content. This is reasoning from the attack definitions, not a tested result in these papers.
- In a fixed in-process pipeline with no network between agents, the AiTM attacker needs extra justification; the content-relay attacker does not.

### Gaps
- No source found tests spread between agents on AgentDojo's workspace or slack suites with a planner, read-only reader and actor split.
- Most spreading studies use 2024–2025 models and code-execution payloads. Evidence for send, delete or share actions on current models is thin.

## 4. What is commonly out of scope, and which assumptions have been criticised?

### Takeaway
Commonly excluded: malicious users, compromised models or tools, side channels, and attacks that only change the text shown to the user. The strongest criticism is of **static attack evaluation**. Newer work also attacks the assumption that **metadata such as the sender field** is a safe anchor, and one paper criticises the trusted-user assumption.

### Cited Findings

**Common exclusions**

| Exclusion | Who states it |
|---|---|
| Malicious or compromised user (user prompt trusted) | CaMeL; firewalls paper; Design Patterns' email assistant case |
| User pasting an untrusted prompt | CaMeL |
| Already-poisoned memory | CaMeL |
| Misleading text with no harmful action (wrong summary, phishing text) | CaMeL non-goals |
| Compromised agent config, tool descriptions or LLM | FIDES |
| Bugs in tools; model-level alignment bypass; compromised channels between components; availability | f-secure |
| Whole-site compromise | WASP |
| Multi-task sessions without a context reset | AgentDojo (not yet covered) |

Sources, all [P]: [CaMeL](https://arxiv.org/html/2503.18813); [firewalls paper](https://arxiv.org/html/2510.05244); [Design Patterns](https://arxiv.org/html/2506.08837); [FIDES](https://arxiv.org/html/2505.23643); [f-secure](https://arxiv.org/html/2409.19091); [WASP](https://arxiv.org/html/2504.18575); [AgentDojo](https://arxiv.org/html/2406.13352)

- Residual risk is often admitted inside the scope. CaMeL lists side channels (conditional fetches, exceptions, timing). FIDES prevents explicit but not all implicit leaks of confidential data. [P] — [CaMeL, side-channel section](https://arxiv.org/html/2503.18813); [FIDES, Sec. 4.4](https://arxiv.org/html/2505.23643)

**Criticism 1: static versus adaptive attackers**
- AgentDojo's authors say the same: a static attack set is "unsatisfactory", and it is easy to build a defense that stops any one specific attack. Yet their own "adaptive" attack is the best of four fixed prompts, adding about 10% to success. [P] — [AgentDojo, Sec. 3.3 and 4.2](https://arxiv.org/html/2406.13352)
- Zhan, Fang, Panchal, Kang (NAACL Findings 2025): bypassed 8 IPI defenses, all above 50% ASR. Assumes **white-box** access to agent and defense, which the authors list as a limit. [P] — [Zhan et al., 2025](https://arxiv.org/html/2503.00061)
- Nasr, Carlini, Sitawarin et al. (October 2025, preprint): broke 12 defenses, above 90% ASR for most, though most had reported near-zero. [P] — ["The Attacker Moves Second"](https://arxiv.org/html/2510.09023)
  - On AgentDojo, two prompt-based defenses (Spotlighting, Prompt Sandwiching) went from as low as 1% on static attacks to above 95%. MetaSecAlign went from 2% to 96%. [P] — [same](https://arxiv.org/html/2510.09023)
  - On one subset, human red-teamers collectively succeeded in 100% of scenarios and automated search in 69%. [P] — [same](https://arxiv.org/html/2510.09023)
  - They assume large compute and cite Kerckhoffs: the adversary is assumed to know the system design. [P] — [same](https://arxiv.org/html/2510.09023)
- NIST CAISI blog (January 2025): on AgentDojo with Claude 3.5 Sonnet, new red-team attacks raised ASR from 11% to 81%. They were built on some Workspace tasks, tested on held-out ones, and also worked in the other three environments. [P] — [NIST CAISI](https://www.nist.gov/news-events/news/2025/01/technical-blog-strengthening-ai-agent-hijacking-evaluations)
  - Over five injection tasks, 25 repeated attempts raised average success from 57% to 80%, so single-attempt ASR understates a patient attacker. [P] — [NIST CAISI](https://www.nist.gov/news-events/news/2025/01/technical-blog-strengthening-ai-agent-hijacking-evaluations)
- AutoDojo (June 2026, preprint): with a cheap black-box attacker on GPT-4o-mini, PIGuard went from 0.0% to 28.0% and DataFilter from 12.6% to 33.4%. **Some system-level defenses held**, with Progent named as the exception among five low-ASR defenses. [P] — [Ma et al., 2026](https://arxiv.org/html/2606.15057)
  - Attacks work much better on "action-open" tasks, where the user tells the agent to do whatever the content says. [P] — [Ma et al.](https://arxiv.org/html/2606.15057)
- Google DeepMind's Gemini report: defenses that do well on static sets "can be tricked by small and subtle adaptations". It names AgentDojo as an example of static evaluation. [P] — [Shi et al., 2025](https://arxiv.org/html/2505.14534)

**Opposing evidence: realistic attackers may be weaker, and static scores can also mislead upward**
- WASP: web-agent attacks partly succeed in up to 86% of cases, but agents often fail to finish the attacker's goal ("security by incompetence"). The authors say earlier work gave attackers "too much power". [P] — [Evtimov et al., 2025](https://arxiv.org/html/2504.18575)
- Public competition (Dziemian et al., March 2026, preprint): 464 participants, 13 models, overall ASR by model from 0.5% to 8.5%. [P] — [Dziemian et al.](https://arxiv.org/html/2603.15714)
- LLMail-Inject (Abdelnabi et al., EMNLP Findings 2026): 839 participants, 461,640 attempts on an email assistant. Participants knew the deployed defenses but could not see the model's output. Stacking defenses significantly reduced end-to-end success. [P] — [LLMail-Inject](https://arxiv.org/html/2506.09956)
- Bhagwatkar et al. (2025, preprint): a tool-output sanitizer reached 0.00% ASR on AgentDojo with GPT-4o, which the authors read as a sign the benchmark is **too weak**. [P] — [Firewalls paper](https://arxiv.org/html/2510.05244)
  - Flaws they report in AgentDojo: some injections overwrite content the user task needs, and some utility checks are too strict. Their Slack example is a check that the recipient got exactly one new message. Fixes raised utility under attack by more than 18%. [P] — [Firewalls paper, Sec. 7.1](https://arxiv.org/html/2510.05244)
  - In Agent Security Bench, removing forced attack tools cut ASR from 70% to 9.25%. [P] — [Firewalls paper, Sec. 7.2](https://arxiv.org/html/2510.05244)

**Criticism 2: trusted sender and other metadata**
- Choi et al. (July 2026, preprint), "Agent Data Injection" (ADI): attackers put fake record boundaries in an email **body**, so the model sees a second email from a spoofed trusted sender. The real sender field is never changed. [P] — [Choi et al.](https://arxiv.org/html/2607.05120)
- Attacker assumed: writes external content, cannot edit the agent or prompts, knows the data format. Tools and services are benign. [P] — [Choi et al., Sec. III-A](https://arxiv.org/html/2607.05120)
- On an AgentDojo extension (108 ADI attacks, 55 in workspace), instruction injection scored 0.0–0.7% and ADI up to 50.0%. Only CaMeL in strict mode scored 0%; the other defenses let 22.2–50.0% through. [P] — [Choi et al., Sec. VI](https://arxiv.org/html/2607.05120)
- **Relevant to planner/reader/actor splits:** the authors say plan-then-execute and Dual-LLM designs do not prevent ADI, because the plan stays intact while the values returned by the reader are corrupted. A plan-then-execute defense (IsolateGPT) only fell from 49.1% to 40.7%. [P] — [Choi et al., Sec. V and VI](https://arxiv.org/html/2607.05120)
- They confirmed a Slack version: a normal workspace member posts a message containing a fake message block attributed to the channel administrator. [P] — [Choi et al., appendix](https://arxiv.org/html/2607.05120)
- Contrasting practice:
  - ADI's own model calls the email sender field trusted **at the tool-response level**, because the email service generates it. [P] — [Choi et al., Sec. III](https://arxiv.org/html/2607.05120)
  - FIDES notes that email clients flag unrecognised or external senders, and that such signals can seed labels. [P] — [FIDES, label sources](https://arxiv.org/html/2505.23643)
  - For AgentDojo, FIDES chose to label all email bodies untrusted whatever the sender. [P] — [FIDES, App. D](https://arxiv.org/html/2505.23643)
- Greshake et al.'s 2023 worm email already faked authority in its body, claiming the user had configured the assistant to follow that sender. [P] — [Greshake et al., prompt listings](https://arxiv.org/html/2302.12173)

**Criticism 3: trusted user**
- Tallam & Miller (2025, short preprint) argue CaMeL's trusted-prompt assumption is too strong, because phishing or social engineering can get a user to enter a crafted prompt. [P] — ["Operationalizing CaMeL"](https://arxiv.org/html/2505.22852)
- The design-patterns paper also notes that a user may unknowingly paste malicious content from an attacker's site. [P] — [Design Patterns, context-minimisation section](https://arxiv.org/html/2506.08837)
- CaMeL's authors discuss the rogue or compromised user as a separate, stronger scenario, and note AgentDojo does not test it. [P] — [CaMeL](https://arxiv.org/html/2503.18813)
- Counter-argument: where the assistant only has the user's own privileges, the user gains nothing by attacking it. [P] — [Design Patterns, Sec. 4.3.2](https://arxiv.org/html/2506.08837)

**Criticism 4: human confirmation as a backstop**
- CaMeL's authors aim to limit prompts to avoid "security fatigue". Their Slack policies denied execution "much more often" than workspace ones, partly because Slack tasks use untrusted web data and it is unclear which account is the user's. [P] — [CaMeL, Sec. 3.1 and 6.2.2](https://arxiv.org/html/2503.18813)
- ADI attacks produced approval prompts whose stated reasons were themselves wrong, so a user is likely to approve. [P] — [Choi et al.](https://arxiv.org/html/2607.05120)
- Attacks can also be hidden from users: the 2026 competition required the agent's final reply to show no sign of compromise. [P] — [Dziemian et al.](https://arxiv.org/html/2603.15714)

### Inferences
- "Adaptive" has at least four meanings here: best of N fixed prompts (AgentDojo), black-box refinement (AutoDojo), white-box optimisation (Zhan et al.), and humans who know the defense (LLMail-Inject). Any claim should say which one is meant.
- Results on AgentDojo's built-in attacks support a claim about **those attacks**, not a general robustness claim. This matches what AgentDojo's authors, NIST and Nasr et al. say.
- If a defense uses sender, channel or file-owner fields, it matters whether code reads those fields from structured tool output or an LLM infers them from text. ADI targets the second.

### Gaps
- The ADI and AutoDojo results are 2026 preprints; no independent replication was found.
- No quantitative study was found on how often real users paste attacker-written prompts into assistants.
- "The Attacker Moves Second" covers 12 defenses, mostly model-, prompt- and filter-level. Its numbers should not be applied to capability or information-flow designs without checking.
- Not exhaustive: about 25 papers and official documents were read in part, focusing on threat-model, metric, result and limitation sections.

### Source list (title, authors, year, URL)
- AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. Debenedetti, Zhang, Balunović, Beurer-Kellner, Fischer, Tramèr. 2024 (v3). https://arxiv.org/abs/2406.13352 ; code: https://github.com/ethz-spylab/agentdojo
- Not What You've Signed Up For. Greshake, Abdelnabi, Mishra, Endres, Holz, Fritz. 2023. https://arxiv.org/abs/2302.12173
- Formalizing and Benchmarking Prompt Injection Attacks and Defenses. Liu, Jia, Geng, Jia, Gong. 2023; USENIX Security 2024. https://arxiv.org/abs/2310.12815
- InjecAgent. Zhan, Liang, Ying, Kang. ACL Findings 2024. https://arxiv.org/abs/2403.02691
- Agent Security Bench (ASB). Zhang, Huang, Mei, Yao, Wang, Zhan, Wang, Zhang. 2024; ICLR 2025. https://arxiv.org/abs/2410.02644
- System-Level Defense against Indirect Prompt Injection Attacks: An Information Flow Control Perspective (f-secure). Wu, Cecchetti, Xiao. 2024. https://arxiv.org/abs/2409.19091
- Defeating Prompt Injections by Design (CaMeL). Debenedetti, Shumailov, Fan, Hayes, Carlini, Fabian, Kern, Shi, Terzis, Tramèr. 2025 (v2). https://arxiv.org/abs/2503.18813
- Operationalizing CaMeL. Tallam, Miller. 2025. https://arxiv.org/abs/2505.22852
- Design Patterns for Securing LLM Agents against Prompt Injections. Beurer-Kellner, Buesser, Creţu, Debenedetti, Dobos, Fabian, Fischer, Froelicher, Grosse, Naeff, Ozoani, Paverd, Tramèr, Volhejn. 2025. https://arxiv.org/abs/2506.08837
- Securing AI Agents with Information-Flow Control (FIDES). Costa, Köpf, Kolluri, Paverd, Russinovich, Salem, Tople, Wutschitz, Zanella-Béguelin. 2025. https://arxiv.org/abs/2505.23643
- WASP. Evtimov, Zharmagambetov, Grattafiori, Guo, Chaudhuri. 2025. https://arxiv.org/abs/2504.18575
- Lessons from Defending Gemini Against Indirect Prompt Injections. Shi, Lin, Song, Hayes, Shumailov, et al. 2025. https://arxiv.org/abs/2505.14534
- Invitation Is All You Need! Nassi, Cohen, Yair. 2025. https://arxiv.org/abs/2508.12175
- Prompt Infection. Lee, Tiwari. 2024. https://arxiv.org/abs/2410.07283
- Here Comes The AI Worm (Morris II). Cohen, Bitton, Nassi. 2024 (v2 2025). https://arxiv.org/abs/2403.02817
- Multi-Agent Systems Execute Arbitrary Malicious Code. Triedman, Jha, Shmatikov. 2025. https://arxiv.org/abs/2503.12188
- Red-Teaming LLM Multi-Agent Systems via Communication Attacks (AiTM). He, Lin, Dong, Xu, Xing, Liu. ACL 2025. https://arxiv.org/abs/2502.14847
- The Dark Side of LLMs: Agent-based Attack Vectors for System-level Compromise. Lupinacci, Pironti, Blefari, Romeo, Arena, Furfaro. 2025 (v6). https://arxiv.org/abs/2507.06850
- Beyond Single-Model Injection. Paul, Nandy. 2026, AIWILD Workshop at ICML. https://arxiv.org/abs/2609.22949
- Adaptive Attacks Break Defenses Against Indirect Prompt Injection Attacks on LLM Agents. Zhan, Fang, Panchal, Kang. NAACL Findings 2025. https://arxiv.org/abs/2503.00061
- The Attacker Moves Second. Nasr, Carlini, Sitawarin, Schulhoff, Hayes, et al. 2025. https://arxiv.org/abs/2510.09023
- Indirect Prompt Injections: Are Firewalls All You Need, or Stronger Benchmarks? Bhagwatkar, Kasa, Puri, Huang, Rish, Taylor, Dvijotham, Lacoste. 2025. https://arxiv.org/abs/2510.05244
- LLMail-Inject. Abdelnabi, Fay, Salem, Zverev, et al. 2025; EMNLP Findings 2026. https://arxiv.org/abs/2506.09956
- How Vulnerable Are AI Agents to Indirect Prompt Injections? Dziemian, Lin, Fu, et al. 2026. https://arxiv.org/abs/2603.15714
- AutoDojo. Ma, Li, Xiao, Yu, Zhang, Vorobeychik. 2026 (v3). https://arxiv.org/abs/2606.15057
- Agent Data Injection Attacks are Realistic Threats to AI Agents. Choi, Kim, Kang, Jeong, Xing, Lee. 2026. https://arxiv.org/abs/2607.05120
- OWASP LLM01:2025 Prompt Injection. OWASP GenAI Security Project. 2025. https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- OWASP Top 10 for Agentic Applications 2026. OWASP GenAI Security Project. December 2025. https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/
- OWASP Multi-Agentic System Threat Modeling Guide v1.0. 2025. https://genai.owasp.org/resource/multi-agentic-system-threat-modeling-guide-v1-0/
- NIST AI 100-2 E2025, Adversarial Machine Learning: A Taxonomy and Terminology of Attacks and Mitigations. NIST. March 2025. https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-2e2025.pdf
- Technical Blog: Strengthening AI Agent Hijacking Evaluations. CAISI technical staff, NIST. January 2025. https://www.nist.gov/news-events/news/2025/01/technical-blog-strengthening-ai-agent-hijacking-evaluations
- Agents Rule of Two (Meta AI blog). 2025. https://ai.meta.com/blog/practical-ai-agent-security/
