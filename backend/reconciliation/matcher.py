"""Stage 3: Cross-source entity resolution (matching CRM and Calendar records)."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Optional

from backend.reconciliation.normalizer import INTERNAL_DOMAIN
from backend.reconciliation.schemas import NormalizedCalendarRecord, NormalizedCRMRecord

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "call",
    "meeting",
    "discussion",
    "session",
    "review",
    "update",
    "prep",
    "sync",
    "quick",
    "follow",
    "up",
    "followup",
    "capital",
    "partners",
    "group",
    "holdings",
    "advisors",
    "investments",
    "ventures",
    "institutional",
    "wealth",
}

ACRONYM_EXPANSIONS = {
    "qbr": ["quarterly", "business", "review"],
    "lpac": ["lp", "advisory", "committee"],
    "dd": ["due", "diligence"],
}


@dataclass
class MatchPair:
    """Represents a matched or single-source meeting candidate from Stage 3."""

    crm: Optional[NormalizedCRMRecord] = None
    calendar: Optional[NormalizedCalendarRecord] = None
    confidence: Optional[float] = None
    reasons: list[str] = field(default_factory=list)


def _tokenize(text: Optional[str]) -> set[str]:
    """Tokenize a string into lowercase alphanumeric words, expanding known acronyms."""
    if not text:
        return set()
    raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
    expanded: set[str] = set()
    for tok in raw_tokens:
        expanded.add(tok)
        if tok in ACRONYM_EXPANSIONS:
            expanded.update(ACRONYM_EXPANSIONS[tok])
    return expanded


def _meaningful_tokens(text: Optional[str]) -> set[str]:
    """Return non-stopword tokens of length >= 2."""
    return {t for t in _tokenize(text) if len(t) >= 2 and t not in STOPWORDS}


def _normalize_person_token(name: str) -> str:
    """Strip punctuation (like apostrophes in O'Brien) and lowercase."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _time_to_minutes(hhmm: str) -> int:
    hours, minutes = hhmm.split(":", 1)
    return int(hours) * 60 + int(minutes)


def score_crm_calendar_pair(
    crm: NormalizedCRMRecord,
    cal: NormalizedCalendarRecord,
) -> tuple[float, list[str]]:
    """
    Compute a match confidence score in [0.0, 1.0] and human-readable reasons
    for pairing a CRM record with a Calendar record.
    """
    # Hard gate: must occur on the same normalized date
    if crm.meeting_date != cal.meeting_date:
        return 0.0, []

    points = 0.0
    max_points = 100.0
    reasons: list[str] = [f"Same normalized meeting date ({crm.meeting_date})"]
    has_identity_or_topic_anchor = False

    # 1. Client Name / Attendee Email Alignment (up to 35 pts)
    if crm.client_name and crm.client_name.lower() != "multiple":
        name_parts = [_normalize_person_token(p) for p in crm.client_name.split() if p]
        matched_email = None
        for email in cal.attendees:
            local_clean = _normalize_person_token(email.split("@", 1)[0])
            if name_parts and all(part in local_clean for part in name_parts):
                matched_email = email
                break
        if matched_email:
            points += 35.0
            has_identity_or_topic_anchor = True
            reasons.append(f'Client "{crm.client_name}" matches attendee "{matched_email}"')

    # 2. Client Company Alignment in Title, Description, or Domain (up to 25 pts)
    if crm.client_company:
        company_tokens = _meaningful_tokens(crm.client_company)
        cal_text_tokens = _tokenize(cal.title) | _tokenize(cal.description)
        ext_domains = {
            email.split("@", 1)[1].split(".", 1)[0].lower()
            for email in cal.attendees
            if "@" in email and not email.endswith(f"@{INTERNAL_DOMAIN}")
        }

        matched_company = False
        if company_tokens and (company_tokens & cal_text_tokens):
            matched_company = True
        else:
            for c_tok in company_tokens:
                if len(c_tok) >= 4 and any(c_tok in dom for dom in ext_domains):
                    matched_company = True
                    break

        if matched_company:
            points += 25.0
            has_identity_or_topic_anchor = True
            reasons.append(f'Client company "{crm.client_company}" matches Calendar title/domain')

    # 3. Internal Meeting Alignment (when CRM meeting_type == 'Internal')
    cal_is_internal_only = all(
        email.endswith(f"@{INTERNAL_DOMAIN}") for email in cal.attendees
    )
    if crm.meeting_type.lower() == "internal" and cal_is_internal_only:
        points += 15.0
        reasons.append("Both records represent an internal team meeting")

    # 4. Subject / Title / Notes Topic Overlap (up to 25 pts)
    crm_topic_tokens = _meaningful_tokens(crm.subject)
    cal_topic_tokens = _meaningful_tokens(cal.title)
    shared_topic = crm_topic_tokens & cal_topic_tokens
    if shared_topic:
        topic_pts = min(25.0, 12.5 * len(shared_topic))
        points += topic_pts
        has_identity_or_topic_anchor = True
        reasons.append(
            f"Shared subject/title topic keywords: {', '.join(sorted(shared_topic))}"
        )

    # 5. Time Proximity (up to 20 pts)
    if crm.start_time and cal.start_time:
        diff_min = abs(_time_to_minutes(crm.start_time) - _time_to_minutes(cal.start_time))
        if diff_min == 0:
            points += 20.0
            reasons.append(f"Exact start time match ({crm.start_time})")
        elif diff_min <= 30:
            points += 15.0
            reasons.append(
                f"Start times within 30 minutes (CRM {crm.start_time} vs Calendar {cal.start_time})"
            )
        elif diff_min <= 120:
            points += 10.0
            reasons.append(
                f"Start times within 2 hours (CRM {crm.start_time} vs Calendar {cal.start_time})"
            )
        else:
            # Large time gap on the same day penalizes unrelated events
            points -= 15.0
    elif crm.start_time is None:
        points += 10.0
        reasons.append(
            f"CRM meeting_time is null; Calendar provides start time {cal.start_time}"
        )

    # 6. Owner / Organizer / Attendee Alignment (up to 15 pts)
    if crm.owner_email:
        if crm.owner_email == cal.organizer_email:
            points += 15.0
            reasons.append(
                f'CRM owner "{crm.relationship_owner}" matches Calendar organizer "{cal.organizer_email}"'
            )
        elif crm.owner_email in cal.attendees:
            points += 10.0
            reasons.append(
                f'CRM owner "{crm.relationship_owner}" is an attendee on Calendar event organized by "{cal.organizer_email}"'
            )

    # 7. Location Similarity (up to 15 pts)
    if crm.location and cal.location:
        crm_loc_tokens = _meaningful_tokens(crm.location)
        cal_loc_tokens = _meaningful_tokens(cal.location)
        if crm.location.lower() == cal.location.lower():
            points += 15.0
            reasons.append(f'Exact location match ("{crm.location}")')
        elif crm_loc_tokens and cal_loc_tokens and (crm_loc_tokens & cal_loc_tokens):
            points += 12.0
            reasons.append(
                f'Matching location tokens between "{crm.location}" and "{cal.location}"'
            )

    # Require at least one identity or topic anchor so two unrelated events on the
    # same date (e.g. CRM-1003 Rachel Torres vs CAL-A11 Client Reception) never match.
    if not has_identity_or_topic_anchor:
        return 0.0, []

    confidence = round(min(1.0, max(0.0, points / max_points)), 2)
    return confidence, reasons


def match_records(
    crm_records: list[NormalizedCRMRecord],
    calendar_records: list[NormalizedCalendarRecord],
    min_confidence: float = 0.45,
) -> list[MatchPair]:
    """
    Perform greedy highest-confidence 1-to-1 matching between CRM and deduplicated
    Calendar records, returning matched pairs plus unmatched single-source records.
    """
    candidates: list[tuple[float, int, int, list[str]]] = []

    for i, crm in enumerate(crm_records):
        for j, cal in enumerate(calendar_records):
            conf, reasons = score_crm_calendar_pair(crm, cal)
            if conf >= min_confidence:
                candidates.append((conf, i, j, reasons))

    # Sort highest confidence first
    candidates.sort(key=lambda item: item[0], reverse=True)

    matched_crm_indices: set[int] = set()
    matched_cal_indices: set[int] = set()
    results: list[MatchPair] = []

    for conf, i, j, reasons in candidates:
        if i in matched_crm_indices or j in matched_cal_indices:
            continue
        matched_crm_indices.add(i)
        matched_cal_indices.add(j)
        results.append(
            MatchPair(
                crm=crm_records[i],
                calendar=calendar_records[j],
                confidence=conf,
                reasons=reasons,
            )
        )

    # Add unmatched CRM-only records
    for i, crm in enumerate(crm_records):
        if i not in matched_crm_indices:
            results.append(
                MatchPair(
                    crm=crm,
                    calendar=None,
                    confidence=None,
                    reasons=["Only present in CRM; no matching Calendar event found"],
                )
            )

    # Add unmatched Calendar-only records
    for j, cal in enumerate(calendar_records):
        if j not in matched_cal_indices:
            results.append(
                MatchPair(
                    crm=None,
                    calendar=cal,
                    confidence=None,
                    reasons=["Only present in Calendar; no matching CRM record found"],
                )
            )

    return results
