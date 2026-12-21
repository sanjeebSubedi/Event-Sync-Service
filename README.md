# Event Sync Service

A full-stack service that ingests client-meeting records from two upstream systems — a **CRM** and a **Calendar** — reconciles them into a unified view of real-world meetings, and exposes the result through a REST API and a web interface that shows exactly which source each field came from and where the two systems disagree.

---

## Table of Contents

1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [Tech Stack](#tech-stack)
4. [Project Structure](#project-structure)
5. [The Reconciliation Engine](#the-reconciliation-engine)
6. [REST API](#rest-api)
7. [Frontend](#frontend)
8. [Key Decisions & Edge Cases](#key-decisions--edge-cases)
9. [Testing](#testing)
10. [AI Collaboration](#ai-collaboration)
11. [Time Spent](#time-spent)
12. [Thought Process](#thought-process)

---

## Overview

The platform helps a sales team track client meetings by pulling data from two sources that **do not share a common identifier**:

- **Source A — CRM** (`data/crm_events.json`, 20 records): relationship-focused — client name/company, relationship owner, meeting type (`In-Person`, `Virtual`, `Internal`), deal notes, and lifecycle status.
- **Source B — Calendar** (`data/calendar_events.json`, 22 records): logistics-focused — exact start/end times, attendee email lists, room/dial-in details, recurrence, and the meeting organizer.

The service ingests both files, deduplicates within each source, matches records across sources, resolves fields into a single canonical value, and flags the places where the sources genuinely conflict.

Across **42 raw records**, the engine produces **24 unified meetings**:

| Category | Count |
|---|---|
| Matched clean (both sources, no contradictions) | 12 |
| Matched with conflicts | 5 |
| CRM-only | 3 |
| Calendar-only | 4 |

---

## Quick Start

### Prerequisites

- **Python 3.13+** with [`uv`](https://docs.astral.sh/uv/) installed
- **Node.js 18+** with `npm` (only needed if you rebuild the frontend)

### Run it

```bash
./start.sh
```

This single command:

1. Installs Python dependencies (`uv sync`)
2. Builds the React frontend (`npm install && npm run build`)
3. Starts FastAPI, which serves **both the REST API and the built frontend** on one port

Then open:

- **Web UI:** http://localhost:8000
- **Interactive API docs (Swagger):** http://localhost:8000/docs

To use a different port:

```bash
PORT=9000 ./start.sh
```

### Development mode (hot reload)

Run the API and the Vite dev server separately for live-reloading:

```bash
# Terminal 1 — FastAPI with auto-reload
uv run uvicorn backend.main:app --reload

# Terminal 2 — Vite dev server (proxies /api to :8000)
cd frontend && npm run dev
```

Then open http://localhost:5173.

---

## Tech Stack

| Layer | Technology | Why |
|---|---|---|
| **Reconciliation engine** | Python 3.13 + Pydantic v2 | Strict models make raw/normalized/provenance schemas self-documenting; easy to unit-test the 24-meeting expectation |
| **Backend API** | FastAPI + Uvicorn | Automatic OpenAPI docs at `/docs`, clean dependency injection, single-process static serving |
| **Frontend** | React 19 + TypeScript + Vite + Tailwind CSS 4 | Fast, type-safe UI; Tailwind for low-effort but readable styling (visual polish was explicitly out of scope) |
| **Testing** | pytest | Verifies every reconciliation rule and API filter |

---

## Project Structure

```text
.
├── backend/
│   ├── main.py                        # FastAPI app & REST endpoints
│   └── reconciliation/
│       ├── schemas.py                 # Pydantic models (raw, normalized, provenance, conflicts)
│       ├── normalizer.py              # Stage 1: data cleaning + warnings
│       ├── deduplicator.py            # Stage 2: intra-source dedup
│       ├── matcher.py                 # Stage 3: cross-source entity resolution
│       ├── resolver.py                # Stage 4: field resolution, provenance, conflicts
│       ├── engine.py                  # Pipeline orchestrator
│       └── __init__.py
├── data/
│   ├── crm_events.json
│   └── calendar_events.json
├── frontend/
│   ├── src/
│   │   ├── api.ts                     # API client + TypeScript types
│   │   ├── App.tsx                    # Layout, filters, search
│   │   └── components/
│   │       ├── MeetingList.tsx        # Unified meeting list w/ badges
│   │       ├── MeetingDetail.tsx      # Provenance grid + raw JSON
│   │       ├── ConflictCard.tsx       # Side-by-side conflict comparison
│   │       └── SourceBadge.tsx        # [CRM] / [Calendar] / [Both] pills
│   └── vite.config.ts
├── tests/
│   ├── test_reconciliation.py         # Engine assertions (24 meetings, conflicts, normalizations)
│   └── test_api.py                    # REST endpoint assertions
├── reconcilation_plan.md              # Detailed reconciliation design document
├── pyproject.toml
├── start.sh                           # Single-command startup
└── README.md
```

---

## The Reconciliation Engine

The engine is a **4-stage pipeline** (see `reconcilation_plan.md` for the full design).

### Stage 1 — Normalization & Data Hygiene

Malformed or inconsistent data is cleaned **without discarding records**, and each cleanup is recorded as a `data_warnings` entry so the user can audit what changed:

| Issue | Record | Handling |
|---|---|---|
| Malformed date `"03-15/2025"` | `CRM-1008` | Parsed to `2025-03-15` |
| UTC timestamp `19:00:00Z` | `CAL-A4` | Converted to local `14:00` (EST/UTC-5) to match naive local times |
| Truncated timestamp `"2025-03-14T20:00"` | `CAL-A11` | Padded to `…T20:00:00` |
| Malformed email `raj.patel[at]atlasvc.com` | `CAL-A16` | Sanitized to `raj.patel@atlasvc.com` |
| Placeholder attendee `"external-guests"` | `CAL-A20` | Kept separately as an *unstructured* guest tag, not a valid email |
| Empty string `notes: ""` | `CRM-1010` | Normalized to `null` |
| `client_name: "Multiple"` | `CRM-1017` | Flagged as a group placeholder |

### Stage 2 — Intra-Source Deduplication

Records that duplicate the same meeting **within one source** are collapsed before cross-matching.

- **Detection:** same normalized date, same organizer, overlapping/adjacent start times (≤ 60 min), shared external attendees, and `is_recurring == false`.
- **Result:** `CAL-A5` (`11:00`, created Mar 2) and `CAL-A6` (`11:30`, created Mar 10) are recognized as duplicate Pinnacle Group invites. `CAL-A6` (newer) becomes primary, with the union of attendees preserved (including CIO `sandra.mills@pinnaclegp.com`) and the older invite kept in `duplicate_info` for transparency.
- **Important distinction:** the recurring `"Weekly Team Sync"` (`CAL-A3` on Mar 11, `CAL-A18` on Mar 18) are **separate occurrences**, not duplicates.

### Stage 3 — Cross-Source Matching

With no shared ID, candidate pairs are scored on the same normalized date using weighted signals:

1. **Client identity** — CRM `client_name` ↔ Calendar attendee email (`"David Park"` ↔ `david.park@…`)
2. **Company alignment** — CRM `client_company` tokens in Calendar title/description or email domain
3. **Internal-meeting alignment** — `meeting_type == "Internal"` + only `@firma.com` attendees + topic keywords/acronyms (`QBR`, `LPAC`, `DD`)
4. **Time proximity** — exact match, ≤ 30 min, ≤ 2 h, or `null` CRM time
5. **Owner/organizer** — `Sarah Chen` ↔ `sarah.chen@firma.com`, or owner present as attendee
6. **Location** — exact or shared-token match

Pairs above a confidence threshold are matched 1-to-1; the rest become single-source meetings.

### Stage 4 — Field Resolution & Conflict Detection

Every field carries a **provenance** — `value`, `source` (`crm` / `calendar` / `both` / `reconciled`), and the raw values from each source. The resolver applies **domain-aware priority rules**:

- **CRM is authoritative** for client identity, relationship owner, meeting type, post-meeting lifecycle status (`Completed`, `Cancelled`), and relationship/deal notes.
- **Calendar is authoritative** for scheduling logistics — `end_time`, `attendees`, `organizer`, `is_recurring`, virtual URLs, and specific room numbers.

Non-conflicting differences are **auto-resolved** (e.g., one source has a `null`, or one location is a more specific version of the other). Genuine contradictions are surfaced as **structured conflicts** with a deterministic default and an explanation.

---

## REST API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service health check |
| `GET` | `/api/meetings` | List unified meetings with summary + filters |
| `GET` | `/api/meetings/{id}` | Fetch one meeting by unified ID (`MTG-01`) or source ID (`CRM-1002`, `CAL-A5`) |
| `POST` | `/api/sync` | Re-ingest JSON files from disk and re-run reconciliation |

### `GET /api/meetings` query parameters

| Param | Values | Effect |
|---|---|---|
| `category` | `all`, `matched_clean`, `conflict`, `crm_only`, `calendar_only`, `duplicates`, `warnings` | Filter by reconciliation category |
| `owner` | e.g. `Sarah Chen`, `James Wu`, `Priya Sharma` | Filter by relationship owner or organizer |
| `status` | `Confirmed`, `Completed`, `Scheduled`, `Tentative`, `Cancelled` | Filter by resolved status |
| `search` | free text | Search title, client, company, location, notes, attendees, IDs |

Examples:

```bash
# All 24 meetings
curl http://localhost:8000/api/meetings

# Only meetings with conflicts
curl "http://localhost:8000/api/meetings?category=conflict"

# Meetings owned by James Wu
curl "http://localhost:8000/api/meetings?owner=James%20Wu"

# Full detail for the conflicting Summit Advisors meeting
curl http://localhost:8000/api/meetings/CRM-1002
```

---

## Frontend

The UI prioritizes **clarity of provenance and conflicts** (visual polish was explicitly out of scope):

- **Summary & filter tabs** — `All (24)`, `Matched Clean (12)`, `Conflicts (5)`, `CRM Only (3)`, `Calendar Only (4)`, `Duplicates (1)`, `Data Warnings (7)`, plus owner/status filters and free-text search.
- **Meeting list** — date/time, title, client/company, owner/organizer, location, status, and badges for `Matched`, `Conflict`, `CRM Only`, `Calendar Only`, `Duplicate`, and `Cleaned`.
- **Meeting inspector** — field-by-field provenance grid with `[CRM]` / `[Calendar]` / `[Both]` pills, side-by-side conflict cards (CRM value vs. Calendar value + why the default was chosen), data-cleanup notes, match evidence, and collapsible raw JSON for every source record.

Conflicts are **read-only** in this version; an interactive "resolve conflict" toggle is a planned future enhancement.

---

## Key Decisions & Edge Cases

1. **No shared IDs → weighted entity resolution.** The engine matches on date + client/company identity + time proximity + owner + location, with an explicit identity/topic anchor required to avoid matching unrelated same-day events (e.g., `CRM-1003` Rachel Torres vs. `CAL-A11` Client Reception).

2. **Timezone normalization (`CRM-1004` ↔ `CAL-A4`).** `CAL-A4` is the only record with a `Z` (UTC) suffix. It is converted to local EST (`19:00Z` → `14:00`) to match CRM's naive local `14:00`, with a warning attached documenting the conversion.

3. **Duplicate calendar invites (`CAL-A5` ↔ `CAL-A6`).** The newer invite (`CAL-A6`, created Mar 10) is treated as primary, but the older invite's room detail (`"Boston Office - Room 301"`) is preserved and the union of attendees is kept. The CRM note *"Kevin may bring CIO"* corroborates the rescheduling story.

4. **Cancellation beats stale calendar (`CRM-1009` ↔ `CAL-A10`).** CRM is newer (Mar 1 vs Feb 28) and explicitly says `"CANCELLED — rescheduled to 3/26"`, so `"Cancelled"` wins and the still-`confirmed` calendar invite is flagged as a high-severity conflict.

5. **In-Person vs. Zoom (`CRM-1002` ↔ `CAL-A2`).** A true modality conflict. The default uses the newer CRM record (Mar 1 vs Feb 28), but both values are displayed side-by-side.

6. **Owner vs. organizer (`CRM-1013` ↔ `CAL-A14`).** CRM tracks the *relationship owner* (`Sarah Chen`) while Calendar tracks the *meeting organizer* (`Priya Sharma`, who is coordinating logistics while Sarah attends). Both roles are preserved rather than forced into one field.

7. **Time drift (`CRM-1016` ↔ `CAL-A17`).** Same date/client/owner but `13:00` vs `15:00`. Calendar governs live scheduling and is newer (Mar 20 vs Mar 18), so `15:00` wins with a time-conflict flag.

8. **Location "refinements" are not conflicts.** `"NYC Office"` vs `"NYC Office - 12th Floor"`, `"Zoom"` vs `"Zoom - https://…"`, `"The Palm - DC"` vs `"The Palm Restaurant"` — the more specific/actionable string is chosen without raising a red flag.

9. **Recurring meetings are separate occurrences.** `CAL-A3` and `CAL-A18` are weekly sync instances one week apart, not duplicates, so both remain distinct meetings.

---

## Testing

Run the full test suite:

```bash
uv run pytest -v
```

The suite (`tests/test_reconciliation.py` and `tests/test_api.py`) asserts:

- Exactly **24** unified meetings from 20 CRM + 22 Calendar records
- Exactly **12** clean matches, **5** conflicts, **3** CRM-only, **4** Calendar-only
- The exact CRM↔Calendar pairing map (including `CRM-1005` → `CAL-A5` + `CAL-A6`)
- Every conflict field (`location`, `status`, `start_time`, `owner_organizer`) and its selected default
- All data normalizations (malformed date, UTC conversion, truncated timestamp, malformed email, placeholder attendee)
- API endpoints and every filter (category, owner, status, search)

---

## AI Collaboration

This project was built with AI assistance throughout. Per the assessment's transparency guidance, here is where and how AI was used:

- **Data exploration & categorization** — AI helped catalogue both source schemas and categorize all 42 records into duplicates, easily-reconcilable matches, conflicts, and single-source records.
- **Pipeline design** — the 4-stage reconciliation pipeline was shaped through a lot of back-and-forth conversation with the AI, and captured in `reconcilation_plan.md` (including every edge case and each conflict-resolution rule).
- **Implementation** — AI assisted with writing the reconciliation engine, the FastAPI backend, the React frontend, and the pytest suite.
- **Refinement** — AI helped simplify the UI and iterate on the documentation.
- **README** — AI drafted this document, but I specified which sections it should have and what content each section should contain.

The collaborative artifacts are included in-repo:

- **`reconcilation_plan.md`** — the design document produced while discussing the data categories, the 4-stage pipeline, and each conflict-resolution rule with the AI.
- **`thought_process.md`** — a narrative walkthrough of how I worked through the problem, from understanding the sources to categorizing the data, designing the pipeline, and the key decisions along the way.
- The commit history and this README document the evolution from raw data exploration → categorization → pipeline design → implementation → API → frontend.

---

## Time Spent

Roughly **8-9 hours** on this problem, including documentation. Most of the time went into understanding the problem, exploring the data, and planning the reconciliation engine. Implementation was relatively straightforward, though it still took time to plan and review the code.

---

## Thought Process

My thought process and approach is documented in [`thought_process.md`](thought_process.md).
