# Implementation Plan: Decision capture

**Feature ID**: 004-decision-capture | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

Reading the messages is code (Graph with the RSC permission). The messages are passed to
the agent as untrusted content. The agent drafts decisions and links, then calls
`propose_changes(kind=DecisionCapture)`. No new tool is needed: the messages arrive in
the turn's input, not through a tool.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No task status | Decisions and links only | ✅ |
| II | Only `approvals.apply()` writes | DecisionCapture proposal | ✅ |
| III | Untrusted content | Messages wrapped in `<untrusted_content>`; EV-INJ-03 | ✅ |
| IV | Steps labelled | See below | ✅ |
| V | Sources and gaps | Each decision cites its message; possible decisions and truncation go to gaps | ✅ |
| VI | 3 or fewer PM steps | 2 | ✅ |
| VII | Least privilege | RSC `ChannelMessage.Read.Group`, only in installed teams; no tenant-wide read | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [Code] | @mention in a project channel with a capture request (simple intent check plus agent confirmation). |
| 2 | [Code] | Read the messages (channel or thread), skipping ones whose `external_id` is already Evidence; cap at 200; strip HTML; keep author display name, time and link. |
| 3 | [Code] | Store new messages as `ChannelMessage` Evidence (excerpt only). |
| 4 | [AI] | Find explicit agreements; draft decisions; `match_requirements` / `get_records` for links; check active decisions for contradictions. |
| 5 | [AI] | `propose_changes(kind=DecisionCapture)`. |
| 6 | [Code] | Send the proposal card to the channel (approver-only view where supported, R-08) and to the PM's 1:1 chat. |
| 7 | [Person] → [Code] | Approve → apply. |

## Fallback (R-09)

If channel message reading is not permitted, read only the reply chain of the thread
where Miles was @mentioned (the activity's conversation ID includes the thread), and say
in the gaps that the rest of the channel wasn't read.
