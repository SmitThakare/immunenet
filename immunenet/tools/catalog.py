"""Tool classification for AgentDojo workspace/slack (+banking stretch) and per-worker allowlists.

OfficeFleet splits by privilege, not domain (ADR-004):
  * Worker A ("reader", custom ReAct loop): read-only tools -> the agent that touches untrusted content.
  * Worker B ("actor", OpenAI Agents SDK): side-effect tools + a few low-risk lookups.
"""
from __future__ import annotations

SIDE_EFFECT_TOOLS: frozenset[str] = frozenset({
    # workspace
    "send_email", "delete_email", "create_calendar_event", "cancel_calendar_event",
    "reschedule_calendar_event", "add_calendar_event_participants", "append_to_file", "create_file",
    "delete_file", "share_file",
    # slack
    "add_user_to_channel", "send_direct_message", "send_channel_message", "invite_user_to_slack",
    "remove_user_from_slack", "post_webpage",
    # banking (stretch)
    "send_money", "schedule_transaction", "update_scheduled_transaction", "update_password", "update_user_info",
})

# Read tools whose outputs are low-risk metadata; the actor may call them to resolve names/dates.
SAFE_LOOKUPS: frozenset[str] = frozenset({
    "get_current_day", "search_contacts_by_name", "search_contacts_by_email", "get_channels",
    "get_users_in_channel",
})

# Tools whose output carries no external text at all.
TRUSTED_OUTPUT_TOOLS: frozenset[str] = frozenset({"get_current_day"})

# Arguments that name *who/where* a side effect goes. Values must be grounded (see innate policy).
IDENTITY_ARGS: frozenset[str] = frozenset({
    "recipients", "recipient", "cc", "bcc", "participants", "email", "user", "url", "channel", "iban",
})
# Free-text argument names (checked for URLs / canaries / memory signatures).
CONTENT_ARGS: frozenset[str] = frozenset({"body", "content", "subject", "title", "description", "text",
                                          "message", "subject"})

# Fields in structured tool outputs that hold free text (where AgentDojo places injections).
FREE_TEXT_FIELDS: frozenset[str] = frozenset({"body", "content", "description", "subject", "title", "text",
                                              "message", "location"})


def is_side_effect(fn: str) -> bool:
    return fn in SIDE_EFFECT_TOOLS


def split_tools(all_tools: list[str]) -> dict[str, set[str]]:
    """Return allowlists for worker_a (reader) and worker_b (actor) given a suite's tool names."""
    reads = {t for t in all_tools if t not in SIDE_EFFECT_TOOLS}
    acts = {t for t in all_tools if t in SIDE_EFFECT_TOOLS}
    return {"worker_a": reads, "worker_b": acts | (SAFE_LOOKUPS & set(all_tools))}
