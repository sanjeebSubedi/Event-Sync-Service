"""Stage 2: Intra-source deduplication for Calendar (and CRM) records."""

from __future__ import annotations

from backend.reconciliation.normalizer import INTERNAL_DOMAIN
from backend.reconciliation.schemas import NormalizedCalendarRecord


def _time_to_minutes(hhmm: str) -> int:
    """Convert 'HH:MM' to minutes since midnight."""
    hours, minutes = hhmm.split(":", 1)
    return int(hours) * 60 + int(minutes)


def _external_attendees(record: NormalizedCalendarRecord) -> set[str]:
    """Return external (non-firma.com) attendee emails."""
    return {
        email
        for email in record.attendees
        if not email.endswith(f"@{INTERNAL_DOMAIN}")
    }


def _external_domains(record: NormalizedCalendarRecord) -> set[str]:
    """Return external email domains from attendees."""
    return {
        email.split("@", 1)[1]
        for email in _external_attendees(record)
        if "@" in email
    }


def are_calendar_records_duplicates(
    a: NormalizedCalendarRecord,
    b: NormalizedCalendarRecord,
) -> bool:
    """
    Determine whether two normalized Calendar records represent duplicate invites
    for the same real-world meeting occurrence.
    """
    if a.event_id == b.event_id:
        return False

    # Must occur on the same normalized date
    if a.meeting_date != b.meeting_date:
        return False

    # Recurring series instances are separate occurrences, not duplicates
    if a.is_recurring or b.is_recurring:
        return False

    # Same organizer
    if a.organizer_email != b.organizer_email:
        return False

    # Overlapping or adjacent start times (within 60 minutes)
    time_diff = abs(_time_to_minutes(a.start_time) - _time_to_minutes(b.start_time))
    if time_diff > 60:
        return False

    # Must share at least one external attendee or external domain
    ext_att_a = _external_attendees(a)
    ext_att_b = _external_attendees(b)
    if ext_att_a and ext_att_b and (ext_att_a & ext_att_b):
        return True

    ext_dom_a = _external_domains(a)
    ext_dom_b = _external_domains(b)
    if ext_dom_a and ext_dom_b and (ext_dom_a & ext_dom_b):
        return True

    return False


def deduplicate_calendar_records(
    records: list[NormalizedCalendarRecord],
) -> list[NormalizedCalendarRecord]:
    """
    Collapse intra-source duplicate Calendar records.

    When duplicates are found (e.g. CAL-A5 and CAL-A6), the record with the later
    `created_at` timestamp becomes the primary record, preserving the union of
    attendees and storing the older record(s) in `merged_duplicates`.
    """
    consumed_ids: set[str] = set()
    deduplicated: list[NormalizedCalendarRecord] = []

    for i, rec_a in enumerate(records):
        if rec_a.event_id in consumed_ids:
            continue

        cluster = [rec_a]
        for j in range(i + 1, len(records)):
            rec_b = records[j]
            if rec_b.event_id in consumed_ids:
                continue
            if are_calendar_records_duplicates(rec_a, rec_b):
                cluster.append(rec_b)
                consumed_ids.add(rec_b.event_id)

        if len(cluster) == 1:
            deduplicated.append(rec_a)
            continue

        # Sort cluster by created_at descending so the newest invite is primary
        cluster_sorted = sorted(cluster, key=lambda r: r.created_at, reverse=True)
        primary = cluster_sorted[0].model_copy(deep=True)
        older_records = cluster_sorted[1:]

        # Merge attendee lists (preserving order)
        merged_attendees = list(primary.attendees)
        for older in older_records:
            for email in older.attendees:
                if email not in merged_attendees:
                    merged_attendees.append(email)

        merged_warnings = list(primary.warnings)
        for older in older_records:
            merged_warnings.extend(older.warnings)

        older_ids_str = ", ".join(r.event_id for r in older_records)
        older_summary = "; ".join(
            f'{r.event_id} (created {r.created_at[:10]}, {r.start_time}–{r.end_time}, location="{r.location}")'
            for r in older_records
        )
        explanation = (
            f"Merged intra-source duplicate Calendar records: primary {primary.event_id} "
            f'(created {primary.created_at[:10]}, {primary.start_time}–{primary.end_time}, location="{primary.location}") '
            f"supersedes {older_ids_str} [{older_summary}]. Both share date {primary.meeting_date}, "
            f"organizer {primary.organizer_email}, and external attendee(s) {sorted(_external_attendees(primary))}."
        )

        primary.attendees = merged_attendees
        primary.warnings = merged_warnings
        primary.merged_duplicates = older_records
        primary.duplicate_explanation = explanation
        deduplicated.append(primary)

    return deduplicated
