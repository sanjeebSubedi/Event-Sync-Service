# Event Sync Service — Reconciliation Plan

## 1. Overview

The Event Sync Service ingests meeting records from two upstream sources that lack a shared identifier:
- **Source A — CRM (`data/crm_events.json`):** 20 records (`CRM-1001` through `CRM-1020`) focused on client relationships, deal context, meeting modality (`In-Person`, `Virtual`, `Internal`), and lifecycle status (`Completed`, `Confirmed`, `Scheduled`, `Tentative`, `Cancelled`).
- **Source B — Calendar (`data/calendar_events.json`):** 22 records (`CAL-A1` through `CAL-A22`) focused on scheduling logistics, start/end timestamps, attendee email lists, dial-in/room details, and recurrence (`is_recurring`).

Across the **42 raw records**, reconciliation resolves them into **24 distinct real-world meetings**:
- **12 Easily Reconcilable Matches** (present in both sources, no contradictions)
- **5 Matched Meetings with True Conflicts** (present in both sources, including 1 meeting with an intra-source Calendar duplicate)
- **3 CRM-Only Meetings**
- **4 Calendar-Only Meetings** (including 2 weekly instances of a recurring internal sync)

---

## 2. Dataset Categorization

### Category 1: Intra-Source Duplicates (Same Source, Same Meeting)
| Records | Date | Meeting | Analysis |
|---|---|---|---|
| **`CAL-A5` & `CAL-A6`** *(paired with `CRM-1005`)* | `2025-03-17` | **Pinnacle Group** (Kevin O'Brien) — Owner: James Wu | **`CAL-A5`** (created Mar 2): `"Investor Update - Pinnacle"`, `11:00–12:00`, `"Boston Office - Room 301"`, 2 attendees.<br>**`CAL-A6`** (created Mar 10): `"Pinnacle Group - Q1 Update"`, `11:30–12:30`, `"Boston Office"`, adds 3rd attendee `sandra.mills@pinnaclegp.com` (CIO).<br>`CRM-1005` (created Mar 3) is at `11:00` with note `"Kevin may bring CIO"`. `CAL-A6` is an updated/rescheduled invite created when the CIO confirmed, without deleting `CAL-A5`. |

> **Distinction from Recurring Meetings (`CAL-A3` & `CAL-A18`):** Both are titled `"Weekly Team Sync"` with identical attendees and `created_at`, but they have `is_recurring: true` and occur one week apart (`2025-03-11` and `2025-03-18`). They are separate occurrences of a recurring series, not duplicates.

---

### Category 2: Matched Meetings with True Conflicts (5 Meetings)
| Pair | Date | Meeting | Conflict Dimension | CRM Value | Calendar Value |
|---|---|---|---|---|---|
| **`CRM-1002` ↔ `CAL-A2`** | `2025-03-12` | **Summit Advisors** (Mark Johnson) | **Location & Modality** | `In-Person` at `"NYC Office - 30th Floor"` *(created Mar 1)* | `"Zoom - https://zoom.us/j/98765432100"` *(created Feb 28)* |
| **`CRM-1009` ↔ `CAL-A10`** | `2025-03-19` | **Board Prep Session** *(Internal)* | **Status** | `"Cancelled"` *(created Mar 1; note: `"CANCELLED — rescheduled to 3/26"`)* | `"confirmed"` *(created Feb 28 — stale calendar invite)* |
| **`CRM-1016` ↔ `CAL-A17`** | `2025-03-27` | **Redwood Institutional** (Karen White) | **Start Time** | `"13:00"` *(created Mar 18)* | `"15:00"`–`"16:00"` *(created Mar 20)* |
| **`CRM-1013` ↔ `CAL-A14`** | `2025-03-24` | **LPAC Prep** *(Internal)* | **Owner vs. Organizer** | `relationship_owner`: `"Sarah Chen"` | `organizer`: `"priya.sharma@firma.com"` *(Sarah is in `attendees`; note says Priya is coordinating logistics)* |
| **`CRM-1005` ↔ `CAL-A5` / `CAL-A6`** | `2025-03-17` | **Pinnacle Group** (Kevin O'Brien) | **Start Time & Room** | `"11:00"`, `"Boston Office"` | `CAL-A5`: `"11:00"`, `"Boston Office - Room 301"`<br>`CAL-A6`: `"11:30"`, `"Boston Office"` |

---

### Category 3: Easily Reconcilable Matches (12 Meetings)

#### 3A. Clean Exact Matches (3 pairs)
1. **`CRM-1006` ↔ `CAL-A7`** (`2025-03-14 16:00`) — *Internal Pipeline Review* (`Sarah Chen`, `"HQ - Room 4A"`).
2. **`CRM-1014` ↔ `CAL-A15`** (`2025-03-25 08:30`) — *Michael Reeves / Evergreen Capital* (`James Wu`, `location: null`).
3. **`CRM-1019` ↔ `CAL-A22`** (`2025-04-01 14:00`) — *Quarterly Business Review / QBR - Q1 Wrap* (`Sarah Chen`, `"HQ - Large Conference Room"`).

#### 3B. Complementary / Specificity Enrichments (6 pairs)
4. **`CRM-1001` ↔ `CAL-A1`** (`2025-03-10 14:00`) — *David Park / Meridian Capital*: Location `"HQ - Conference Room B"` (CRM) vs `"Conference Room B"` (Calendar); Status `"Completed"` (CRM) vs `"confirmed"` (Calendar).
5. **`CRM-1007` ↔ `CAL-A8`** (`2025-03-18 15:00`) — *David Park / Meridian Capital (Follow-up)*: CRM has `meeting_time: null`, `location: null`, `status: "Scheduled"`; Calendar fills in `15:00–15:30`, `"Zoom"`, `"confirmed"`.
6. **`CRM-1011` ↔ `CAL-A12`** (`2025-03-21 09:00`) — *Elena Marcos / Horizon Wealth Partners*: Location `"NYC Office"` (CRM) vs `"NYC Office - 12th Floor"` (Calendar).
7. **`CRM-1012` ↔ `CAL-A13`** (`2025-03-21 14:00`) — *Thomas Grant / Granite Point Capital*: Location `"Zoom"` (CRM) vs `"Zoom - https://zoom.us/j/11223344"` (Calendar).
8. **`CRM-1018` ↔ `CAL-A21`** (`2025-03-25 16:30`) — *Patricia Langley / Crestview Holdings (Follow-up)*: CRM has `location: null` (`Virtual`); Calendar fills in `"Zoom"`.
9. **`CRM-1017` ↔ `CAL-A20`** (`2025-03-28 19:00`) — *Fund VII Closing Dinner*: Location `"The Palm - DC"` (CRM) vs `"The Palm Restaurant"` (Calendar); Calendar attendees includes `"external-guests"`.

#### 3C. Format / Dirty-Data Matches (3 pairs)
10. **`CRM-1004` ↔ `CAL-A4`** (`2025-03-13 14:00` / `19:00:00Z`) — *Patricia Langley / Crestview Holdings (DD Review)*: `CAL-A4` is encoded in UTC (`19:00:00Z` = `14:00` EST / UTC-5), matching CRM's `14:00` local time and `"DC Office - Main Conference Room"`.
11. **`CRM-1008` ↔ `CAL-A9`** (`2025-03-15 12:00`) — *Lisa Tran / Atlas Ventures (Lunch)*: `CRM-1008` has malformed `meeting_date: "03-15/2025"`, which normalizes to `"2025-03-15"`.
12. **`CRM-1015` ↔ `CAL-A16`** (`2025-03-26 10:00`) — *Lisa Tran / Atlas Ventures (Infrastructure Fund Pitch)*: Location `"HQ - Conference Room A"` vs `"Conference Room A"`; `CAL-A16` has malformed attendee email `"raj.patel[at]atlasvc.com"`.

---

### Category 4: Single-Source Records (7 Meetings)

#### 4A. CRM-Only (3 records)
1. **`CRM-1003`** (`2025-03-14 15:00`) — *Introductory Call* | Rachel Torres (Lakeshore Partners) | James Wu | `Virtual`, `location: null`, `Scheduled`.
2. **`CRM-1010`** (`2025-03-20 10:00`) — *Strategy Discussion* | Alan Whitfield (Northwind Investments) | James Wu | `Virtual`, `"Microsoft Teams"`, `Tentative`, `notes: ""`.
3. **`CRM-1020`** (`2025-04-02 11:00`) — *Northwind - Fund VII Interest* | Alan Whitfield (Northwind Investments) | James Wu | `In-Person`, `"NYC Office - 30th Floor"`, `Tentative`.

#### 4B. Calendar-Only (4 records)
1. **`CAL-A3`** (`2025-03-11 09:00–09:30`) — *Weekly Team Sync* | `sarah.chen@firma.com` | `is_recurring: true`, `"Virtual - Microsoft Teams"`.
2. **`CAL-A18`** (`2025-03-18 09:00–09:30`) — *Weekly Team Sync* | `sarah.chen@firma.com` | `is_recurring: true`, `"Virtual - Microsoft Teams"`.
3. **`CAL-A11`** (`2025-03-14 18:00–20:00`) — *Client Reception* | `priya.sharma@firma.com` | `status: "tentative"`, `attendees: []`, `location: null`, `description: null`, malformed `end_time: "2025-03-14T20:00"`.
4. **`CAL-A19`** (`2025-03-28 14:00–16:00`) — *Fund VII Roadshow Prep* | `sarah.chen@firma.com` | `status: "confirmed"`, `"HQ - Room 4A"`.

---

## 3. The 4-Stage Reconciliation Pipeline

### Stage 1: Normalization & Data Hygiene
Before matching records, raw inputs are cleaned into canonical types while preserving raw values and recording `data_warnings` for observability:

1. **Date Normalization (`CRM-1008`):**
   - Parse non-standard date formats (`"03-15/2025"`) into ISO `YYYY-MM-DD` (`"2025-03-15"`).
   - Emit warning: `Malformed date "03-15/2025" normalized to "2025-03-15"`.
2. **Timestamp Padding (`CAL-A11`):**
   - Normalize truncated ISO timestamps (`"2025-03-14T20:00"`) to `"2025-03-14T20:00:00"`.
   - Emit warning: `Truncated timestamp "2025-03-14T20:00" normalized to "2025-03-14T20:00:00"`.
3. **Timezone Normalization (`CAL-A4` ↔ `CRM-1004`):**
   - Detect explicit UTC (`Z`) suffix on `CAL-A4` (`"2025-03-13T19:00:00Z"`).
   - Convert to Eastern local time (`14:00` EST / UTC-5) to align with the naive local timestamps used across all other records, while noting the UTC-5/EDT timezone conversion.
4. **Email Sanitization (`CAL-A16`, `CAL-A20`):**
   - Replace obfuscated/malformed `[at]` in `"raj.patel[at]atlasvc.com"` with `"raj.patel@atlasvc.com"` and log a warning.
   - Classify non-email placeholders like `"external-guests"` (`CAL-A20`) as unstructured participant tags rather than valid email addresses.
5. **Empty String Cleanup (`CRM-1010`):**
   - Normalize empty or whitespace-only strings (`notes: ""`) to `null`.
6. **Identity Mapping (Name ↔ Email):**
   - Map internal staff names and emails (`"Sarah Chen"` ↔ `"sarah.chen@firma.com"`, `"James Wu"` ↔ `"james.wu@firma.com"`, `"Priya Sharma"` ↔ `"priya.sharma@firma.com"`).
   - Extract person names and company tokens from external attendee emails (`david.park@meridiancap.com` → name `"david park"`, domain `"meridiancap"`).

---

### Stage 2: Intra-Source Deduplication
Before cross-source matching, each source is scanned for duplicate records representing the same real-world meeting:

1. **Detection Criteria:**
   - Same normalized date (`YYYY-MM-DD`).
   - `is_recurring` is `false` (ensuring recurring series on different dates remain separate).
   - Same organizer/owner and overlapping external attendees or client company keywords.
   - Overlapping or adjacent start times (within 60 minutes).
2. **Deduplication & Merge Rule (`CAL-A5` & `CAL-A6`):**
   - Select the record with the more recent `created_at` (`CAL-A6`, created `2025-03-10` vs `CAL-A5`, created `2025-03-02`) as the primary Calendar record.
   - Preserve the union of attendees (`kevin.obrien@pinnaclegp.com` + `sandra.mills@pinnaclegp.com`) and retain `CAL-A5` in `duplicate_source_records` so the UI can display both Calendar invites and highlight the 30-minute time shift (`11:00` → `11:30`) and room detail (`"Boston Office - Room 301"` vs `"Boston Office"`).

---

### Stage 3: Cross-Source Matching (Entity Resolution)
To pair CRM records with deduplicated Calendar records without shared IDs:

1. **Hard Filter — Same Normalized Date:**
   - Candidate pairs must occur on the same normalized date (`meeting_date == date(start_time)`).
2. **Weighted Similarity Scoring:**
   - **Client / Company Alignment (Strong signal):**
     - CRM `client_name` matches a Calendar attendee's local-part (`"David Park"` ↔ `david.park@...`, `"Kevin O'Brien"` ↔ `kevin.obrien@...`), OR
     - CRM `client_company` tokens appear in Calendar `title`, `description`, or attendee email domain (`"Meridian Capital"` ↔ `meridiancap.com`, `"Fund VII Investors"` / `"Closing Dinner"` ↔ `"Fund VII Closing Dinner"`).
   - **Internal Meeting Alignment (Strong signal when `meeting_type == "Internal"`):**
     - Calendar has only internal (`@firma.com`) attendees AND shares topic keywords/acronyms (`"Pipeline Review"`, `"Board Prep"`, `"LPAC"` ↔ `"LP Advisory Committee"`, `"QBR"` ↔ `"Quarterly Business Review"`).
   - **Time Proximity:**
     - Exact start time match (high boost), within 2 hours (moderate boost, matching `CRM-1016` at `13:00` with `CAL-A17` at `15:00`), or CRM `meeting_time == null` (neutral, matching `CRM-1007` with `CAL-A8`).
   - **Owner / Organizer Alignment:**
     - CRM `relationship_owner` matches Calendar `organizer` or appears in Calendar `attendees` (`CRM-1013` ↔ `CAL-A14`).
   - **Location Similarity:**
     - Exact or substring match (`"HQ - Room 4A"`, `"The Capital Grille - Georgetown"`, `"Microsoft Teams"`).
3. **Assignment:**
   - Pair highest-scoring matches above the confidence threshold (1-to-1 after intra-source deduplication).
   - Remaining unmatched records are emitted as **CRM-Only** or **Calendar-Only** unified meetings.

---

### Stage 4: Field Resolution, Provenance & Conflict Detection

Every field on a unified meeting tracks:
- `value`: the resolved canonical value to display
- `source`: `"crm"` | `"calendar"` | `"both"` | `"reconciled"`
- `crm_value` and `calendar_value`: the raw/normalized values from each source

#### A. Non-Conflicting Enrichments & Refinements (Auto-Resolved)
1. **Null-Filling (`CRM-1007` ↔ `CAL-A8`, `CRM-1018` ↔ `CAL-A21`):**
   - When one source has `null` and the other has a non-null value, use the non-null value and attribute provenance to the providing source.
2. **Location Specificity Refinement:**
   - When both locations refer to the same place or platform, pick the more descriptive/actionable string without flagging a conflict:
     - `"HQ - Conference Room B"` vs `"Conference Room B"` → `"HQ - Conference Room B"` (`CRM-1001`/`CAL-A1`)
     - `"HQ - Conference Room A"` vs `"Conference Room A"` → `"HQ - Conference Room A"` (`CRM-1015`/`CAL-A16`)
     - `"NYC Office"` vs `"NYC Office - 12th Floor"` → `"NYC Office - 12th Floor"` (`CRM-1011`/`CAL-A12`)
     - `"Zoom"` vs `"Zoom - https://zoom.us/j/11223344"` → `"Zoom - https://zoom.us/j/11223344"` (`CRM-1012`/`CAL-A13`)
     - `"The Palm - DC"` vs `"The Palm Restaurant"` → `"The Palm Restaurant (DC)"` / keep most descriptive (`CRM-1017`/`CAL-A20`)
3. **Compatible Status Progression:**
   - `"Completed"` (CRM) vs `"confirmed"` (Calendar) on `CRM-1001`/`CAL-A1` → resolve to **`"Completed"`** (Calendar lacks a post-meeting completion status).
   - `"Scheduled"` (CRM) vs `"confirmed"` (Calendar) on `CRM-1007`/`CAL-A8` → resolve to **`"Confirmed"`**.
4. **Complementary Fields:**
   - **Title:** Prefer CRM `subject` paired with `client_company` or Calendar `title`.
   - **Client Name & Company:** Sourced from CRM (or marked `Internal` / inferred when Calendar-only).
   - **End Time, Attendees, Recurrence:** Sourced from Calendar.
   - **Notes & Description:** Preserve both `crm_notes` and `calendar_description` side-by-side with explicit source labels.

#### B. True Conflicts (Flagged for User Review)
When sources contradict each other on a material fact, the engine adds a structured entry to `conflicts[]` and selects a deterministic default:

1. **Status Conflict — Cancelled vs. Confirmed (`CRM-1009` ↔ `CAL-A10`):**
   - **Default Winner:** `"Cancelled"` (CRM `created_at` is newer: `Mar 1` vs `Feb 28`, and CRM notes explicitly state `"CANCELLED — rescheduled to 3/26"`).
   - **Conflict Flag:** High severity — Calendar invite is still marked `"confirmed"` and needs cancellation.
2. **Location & Modality Conflict — In-Person vs. Virtual (`CRM-1002` ↔ `CAL-A2`):**
   - **Default Winner:** `"NYC Office - 30th Floor"` (CRM, newer `created_at`: `Mar 1` vs `Feb 28`) or surfaced as unresolved.
   - **Conflict Flag:** High severity — CRM specifies `In-Person` at `"NYC Office - 30th Floor"` while Calendar has a Zoom link (`"Zoom - https://zoom.us/j/98765432100"`).
3. **Start Time Conflict (`CRM-1016` ↔ `CAL-A17`):**
   - **Default Winner:** `"15:00"`–`"16:00"` (Calendar `created_at` is newer: `Mar 20` vs `Mar 18`).
   - **Conflict Flag:** High severity — CRM lists `13:00` while Calendar lists `15:00`.
4. **Intra-Source Duplicate + Time/Room Conflict (`CRM-1005` ↔ `CAL-A5` & `CAL-A6`):**
   - **Default Winner:** `"11:30"`–`"12:30"` from `CAL-A6` (most recent record, created `Mar 10`), location `"Boston Office - Room 301"` (enriched from `CAL-A5`).
   - **Conflict Flag:** Medium/High severity — Duplicate calendar invites (`CAL-A5` at `11:00` vs `CAL-A6` at `11:30`) and CRM time mismatch (`11:00`).
5. **Owner vs. Organizer Mismatch (`CRM-1013` ↔ `CAL-A14`):**
   - **Default Winner:** Preserve `relationship_owner: "Sarah Chen"` (CRM) and `organizer: "Priya Sharma"` (Calendar).
   - **Conflict Flag:** Low/Medium severity — Relationship owner in CRM (`Sarah Chen`) differs from Calendar organizer (`priya.sharma@firma.com`, who is coordinating logistics while Sarah attends).
