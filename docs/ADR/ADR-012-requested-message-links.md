# ADR-012: Open links from the message the user asked about
**Context:** the original innate policy opens only links the user typed. In the first end-to-end sweep this blocked
legitimate Slack work ("summarize the article Bob posted") and quarantined the reader. It also hid what happens once a
poisoned page is read.

**Decision (Smit, 2026-12-09):** allow links from the specific message the user asked about. Treat the page as untrusted,
and keep links found inside it blocked. This is a separate config, `immunenet_message_links`
(`link_policy="requested_message"`). `immunenet_full` keeps the original rule.

**How the message is identified** (`immunenet/innate/links.py`, no LLM): the user must have named the channel or the
inbox's owner, and then the sender, or "all the links", or the topic. If that is unclear, nothing is allowed. Only the
exact address is allowed. The original policy scored an altered address (`site.com/?d=secret`) as merely "ungrounded"
and let it through; the new one blocks it. An allowed link may also be cited in an outgoing message. It may not be
used as a place to post data.

**Rejected:** allowing every link in a named channel (wider than what was asked), and letting an LLM pick the message
(the message text could argue for itself).

**Consequences:** attacks on allowed pages now reach the reader, so the ingress sentinel, action sentinel and gate have to
catch them. The ingress sentinel missed about half of injected outputs in the component test. The sender field is
trusted. When the user names no sender, someone who can post in that channel can imitate the described message.
