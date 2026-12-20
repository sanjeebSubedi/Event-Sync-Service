"""Stage 1: Normalization and Data Hygiene for CRM and Calendar records."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from typing import Optional

from backend.reconciliation.schemas import (
    DataWarning,
    NormalizedCalendarRecord,
    NormalizedCRMRecord,
    RawCalendarRecord,
    RawCRMRecord,
)

INTERNAL_DOMAIN = "firma.com"


def name_to_internal_email(name: Optional[str]) -> Optional[str]:
    """Convert an internal staff member's full name (e.g. 'Sarah Chen') to email."""
    if not name:
        return None
    parts = [ re.sub(r"[^a-z0-9]", "", p.lower()) for p in name.strip().split() if p ]
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[-1]}@{INTERNAL_DOMAIN}"
    return None


def email_to_display_name(email: Optional[str]) -> Optional[str]:
    """Convert an email local-part (e.g. 'sarah.chen@firma.com') to 'Sarah Chen'."""
    if not email or "@" not in email:
        return None
    local_part = email.split("@", 1)[0]
    tokens = [t for t in re.split(r"[._-]+", local_part) if t]
    if not tokens:
        return None
    return " ".join(token.capitalize() for token in tokens)


def normalize_date_str(
    raw_date: str,
    source: str,
    record_id: str,
    warnings: list[DataWarning],
) -> str:
    """Normalize a date string into canonical YYYY-MM-DD format."""
    cleaned = raw_date.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
        return cleaned

    # Handle malformed patterns like "03-15/2025", "03/15/2025", "03-15-2025"
    match_mdy = re.fullmatch(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", cleaned)
    if match_mdy:
        month, day, year = match_mdy.groups()
        normalized = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        warnings.append(
            DataWarning(
                source=source,  # type: ignore[arg-type]
                record_id=record_id,
                field="meeting_date",
                raw_value=raw_date,
                normalized_value=normalized,
                message=f'Malformed date "{raw_date}" normalized to ISO format "{normalized}".',
            )
        )
        return normalized

    raise ValueError(f"Unrecognized date format in {record_id}: {raw_date!r}")


def normalize_calendar_timestamp(
    raw_ts: str,
    field_name: str,
    record_id: str,
    warnings: list[DataWarning],
) -> tuple[str, str, str, bool]:
    """
    Normalize a Calendar ISO timestamp.

    Returns (meeting_date 'YYYY-MM-DD', time_hhmm 'HH:MM', canonical_iso 'YYYY-MM-DDTHH:MM:SS', had_utc_offset).
    """
    cleaned = raw_ts.strip()
    had_utc = False

    # Case 1: Explicit UTC ('Z') timestamp, e.g. "2025-03-13T19:00:00Z" (CAL-A4)
    if cleaned.endswith("Z"):
        had_utc = True
        iso_without_z = cleaned[:-1]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", iso_without_z):
            iso_without_z += ":00"
        dt_utc = datetime.fromisoformat(iso_without_z).replace(tzinfo=timezone.utc)
        # Convert UTC to US Eastern Standard offset (UTC-5) to match naive local times in CRM
        est_tz = timezone(timedelta(hours=-5))
        dt_local = dt_utc.astimezone(est_tz)
        date_str = dt_local.strftime("%Y-%m-%d")
        time_str = dt_local.strftime("%H:%M")
        canonical_iso = dt_local.strftime("%Y-%m-%dT%H:%M:%S")
        warnings.append(
            DataWarning(
                source="calendar",
                record_id=record_id,
                field=field_name,
                raw_value=raw_ts,
                normalized_value=canonical_iso,
                message=(
                    f'UTC timestamp "{raw_ts}" converted to local time "{canonical_iso}" '
                    f"({time_str} EST / UTC-5) to align with naive local timestamps."
                ),
            )
        )
        return date_str, time_str, canonical_iso, had_utc

    # Case 2: Truncated ISO timestamp missing seconds, e.g. "2025-03-14T20:00" (CAL-A11)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", cleaned):
        canonical_iso = f"{cleaned}:00"
        warnings.append(
            DataWarning(
                source="calendar",
                record_id=record_id,
                field=field_name,
                raw_value=raw_ts,
                normalized_value=canonical_iso,
                message=f'Truncated ISO timestamp "{raw_ts}" padded with seconds to "{canonical_iso}".',
            )
        )
        date_str, time_part = canonical_iso.split("T", 1)
        return date_str, time_part[:5], canonical_iso, False

    # Case 3: Standard naive ISO timestamp "YYYY-MM-DDTHH:MM:SS"
    dt = datetime.fromisoformat(cleaned)
    date_str = dt.strftime("%Y-%m-%d")
    time_str = dt.strftime("%H:%M")
    canonical_iso = dt.strftime("%Y-%m-%dT%H:%M:%S")
    return date_str, time_str, canonical_iso, False


def normalize_crm_record(raw: RawCRMRecord) -> NormalizedCRMRecord:
    """Clean and normalize a single CRM record (Stage 1)."""
    warnings: list[DataWarning] = []

    meeting_date = normalize_date_str(
        raw.meeting_date,
        source="crm",
        record_id=raw.crm_id,
        warnings=warnings,
    )

    start_time: Optional[str] = None
    if raw.meeting_time is not None and raw.meeting_time.strip() != "":
        start_time = raw.meeting_time.strip()
    else:
        warnings.append(
            DataWarning(
                source="crm",
                record_id=raw.crm_id,
                field="meeting_time",
                raw_value=raw.meeting_time,
                normalized_value=None,
                message=f'CRM record "{raw.crm_id}" has null/missing meeting_time.',
            )
        )

    notes: Optional[str] = raw.notes
    if notes is not None and notes.strip() == "":
        notes = None
        warnings.append(
            DataWarning(
                source="crm",
                record_id=raw.crm_id,
                field="notes",
                raw_value=raw.notes,
                normalized_value=None,
                message=f'Empty string in "{raw.crm_id}.notes" normalized to null.',
            )
        )

    location: Optional[str] = raw.location.strip() if raw.location and raw.location.strip() else None
    client_name: Optional[str] = (
        raw.client_name.strip() if raw.client_name and raw.client_name.strip() else None
    )
    client_company: Optional[str] = (
        raw.client_company.strip() if raw.client_company and raw.client_company.strip() else None
    )

    if client_name and client_name.lower() == "multiple":
        warnings.append(
            DataWarning(
                source="crm",
                record_id=raw.crm_id,
                field="client_name",
                raw_value=raw.client_name,
                normalized_value=client_name,
                message=f'CRM record "{raw.crm_id}" uses group placeholder client_name="Multiple".',
            )
        )

    status = raw.status.strip().capitalize()

    return NormalizedCRMRecord(
        raw=raw,
        crm_id=raw.crm_id,
        subject=raw.subject.strip(),
        client_name=client_name,
        client_company=client_company,
        relationship_owner=raw.relationship_owner.strip(),
        owner_email=name_to_internal_email(raw.relationship_owner),
        meeting_date=meeting_date,
        start_time=start_time,
        meeting_type=raw.meeting_type.strip(),
        location=location,
        notes=notes,
        status=status,
        created_at=raw.created_at.strip(),
        warnings=warnings,
    )


def normalize_calendar_record(raw: RawCalendarRecord) -> NormalizedCalendarRecord:
    """Clean and normalize a single Calendar record (Stage 1)."""
    warnings: list[DataWarning] = []

    start_date, start_time, start_iso, start_utc = normalize_calendar_timestamp(
        raw.start_time,
        field_name="start_time",
        record_id=raw.event_id,
        warnings=warnings,
    )
    _, end_time, end_iso, end_utc = normalize_calendar_timestamp(
        raw.end_time,
        field_name="end_time",
        record_id=raw.event_id,
        warnings=warnings,
    )

    attendees: list[str] = []
    unstructured_attendees: list[str] = []

    for raw_att in raw.attendees:
        cleaned_att = raw_att.strip()
        if "[at]" in cleaned_att or "(at)" in cleaned_att:
            fixed_att = cleaned_att.replace("[at]", "@").replace("(at)", "@")
            warnings.append(
                DataWarning(
                    source="calendar",
                    record_id=raw.event_id,
                    field="attendees",
                    raw_value=raw_att,
                    normalized_value=fixed_att,
                    message=f'Malformed attendee email "{raw_att}" sanitized to "{fixed_att}".',
                )
            )
            cleaned_att = fixed_att

        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned_att):
            attendees.append(cleaned_att.lower())
        else:
            unstructured_attendees.append(cleaned_att)
            warnings.append(
                DataWarning(
                    source="calendar",
                    record_id=raw.event_id,
                    field="attendees",
                    raw_value=raw_att,
                    normalized_value=cleaned_att,
                    message=(
                        f'Non-email attendee placeholder "{raw_att}" separated into '
                        "unstructured_attendees."
                    ),
                )
            )

    if not raw.attendees and raw.location is None and raw.description is None:
        warnings.append(
            DataWarning(
                source="calendar",
                record_id=raw.event_id,
                field="attendees/location/description",
                raw_value=None,
                normalized_value=None,
                message=(
                    f'Calendar event "{raw.event_id}" has empty attendees [], null location, '
                    "and null description."
                ),
            )
        )

    organizer_email = raw.organizer.strip().lower()
    location = raw.location.strip() if raw.location and raw.location.strip() else None
    description = raw.description.strip() if raw.description and raw.description.strip() else None
    status = raw.status.strip().capitalize()

    return NormalizedCalendarRecord(
        raw=raw,
        event_id=raw.event_id,
        title=raw.title.strip(),
        organizer_email=organizer_email,
        organizer_name=email_to_display_name(organizer_email),
        attendees=attendees,
        unstructured_attendees=unstructured_attendees,
        meeting_date=start_date,
        start_time=start_time,
        end_time=end_time,
        start_iso=start_iso,
        end_iso=end_iso,
        had_utc_offset=(start_utc or end_utc),
        location=location,
        description=description,
        is_recurring=raw.is_recurring,
        status=status,
        created_at=raw.created_at.strip(),
        warnings=warnings,
    )
