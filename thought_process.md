# How I approached this problem

## 1. Understanding the systems before the data

Before looking at any record, I asked what each source is *for*: who uses it, what questions it answers, and how data gets into it.

- The **CRM** is where the sales team tracks client relationships — who the client is, what company they represent, which internal rep owns the relationship, what the meeting is about, and its lifecycle status (Scheduled → Confirmed → Completed → Cancelled).
- The **Calendar** is where the day-to-day schedule actually lives — exact start/end times, duration, the attendee list, the room or dial-in link, recurrence, and the meeting organizer.

This framing made the core problem concrete: **sales leaders look at the CRM, but the working schedule lives in the Calendar.** The team has no single trustworthy view. The Event Sync Service bridges the two systems so the team can see every meeting in one place, attach the business context, and immediately spot where the systems disagree.

## 2. Exploring the data and categorizing records

Next I catalogued both schemas field-by-field: which keys each source has, which keys mean the same thing under different names (e.g. CRM `relationship_owner` vs Calendar `organizer`), and which are unique to one source.

The records have **no shared ID**, so "the same meeting" has to be inferred from other signals. With the AI's help I categorized every record into four buckets:

- **Intra-source duplicates** — the same meeting appearing twice in one source (e.g. `CAL-A5` and `CAL-A6`, two overlapping Pinnacle Group invites created a week apart).
- **Easily reconcilable** — both sources agree, or one simply enriches the other.
- **Conflicting** — both sources agree on *identity* but disagree on a material fact (location/modality, start time, status, or owner/organizer).
- **Single-source** — the meeting exists in only one system (CRM-only and Calendar-only).

I also catalogued the data hygiene issues I'd have to handle: a malformed date (`"03-15/2025"`), a lone UTC timestamp (`19:00:00Z`) mixed among naive local times, a truncated ISO time, an obfuscated email (`raj.patel[at]atlasvc.com`), a placeholder attendee (`"external-guests"`), and null-vs-empty-string inconsistencies. I decided these should be **cleaned but not silently** — every fix is surfaced to the user as a data warning.

## 3. Designing the pipeline

From that categorization I designed a **4-stage pipeline**:

1. **Normalize** — clean malformed values into canonical form, recording a warning for each cleanup.
2. **Deduplicate within a source** — collapse duplicate records before cross-matching.
3. **Match across sources** — since there's no shared ID, score candidate pairs on date + client/company identity + time + owner + location.
4. **Resolve & flag conflicts** — pick a canonical value per field, track which source it came from, and flag genuine contradictions.

I iterated on this with the AI over several rounds of back-and-forth, then captured the full design — every edge case and the rationale for each conflict-resolution rule — in `reconcilation_plan.md`.

## 4. Key decisions

- **Use each system's strength.** CRM is authoritative for relationship/business context (client name, company, owner, meeting type, post-meeting status, notes); Calendar is authoritative for logistics (exact times, duration, attendees, organizer, recurrence, virtual URLs, room numbers). This domain priority is applied everywhere, including conflict resolution.
- **Distinguish "conflict" from "enrichment".** When one source has a `null` or a less-specific value, that's not a conflict — it's an enrichment. Only genuine contradictions (e.g. In-Person vs Zoom, Cancelled vs Confirmed) get flagged.
- **Recency as a tie-breaker, not a blunt rule.** When values disagree, the later `created_at` often reflects a reschedule or cancellation, so it usually wins — but only alongside corroborating signals (e.g. an explicit "CANCELLED" note), not blindly.
- **Recurring vs. duplicate.** Two `Weekly Team Sync` entries a week apart are separate *occurrences* of a recurring series, not duplicates of one meeting.
- **Tests as an executable spec.** I encoded the expected outcome (24 unified meetings, 12 clean matches, 5 conflicts, etc.) as pytest assertions and verified the engine against them, rather than eyeballing the output.
- **Read-only conflicts first.** I deliberately kept conflict handling read-only to nail the core view; an interactive "resolve conflict" toggle is a planned future enhancement.

## 5. Implementation & refinement

I chose FastAPI + React for the stack and defined the project structure up front so each pipeline stage had a clear home. I implemented the engine in stages with the AI's help, verifying each part as I went. Finally I built the frontend and spent time simplifying the UI — leading with the meeting details and de-emphasizing the reconciliation mechanics until the user asks for them.
