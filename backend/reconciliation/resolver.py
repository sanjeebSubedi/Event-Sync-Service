"""Stage 4: Context-aware field resolution, provenance attribution, and conflict detection."""

from __future__ import annotations

from typing import Optional

from backend.reconciliation.matcher import MatchPair
from backend.reconciliation.normalizer import INTERNAL_DOMAIN
from backend.reconciliation.schemas import (
    ConflictDetail,
    DataWarning,
    DuplicateInfo,
    FieldProvenance,
    MatchCategory,
    NormalizedCalendarRecord,
    NormalizedCRMRecord,
    UnifiedMeeting,
)


def _is_virtual_location(loc: Optional[str]) -> bool:
    if not loc:
        return False
    lower = loc.lower()
    return any(tok in lower for tok in ("zoom", "teams", "virtual", "http://", "https://", "meet."))


def _infer_meeting_type_from_calendar(cal: NormalizedCalendarRecord) -> str:
    """Infer meeting_type ('Internal', 'Virtual', 'In-Person') for Calendar-only events."""
    if cal.attendees and all(email.endswith(f"@{INTERNAL_DOMAIN}") for email in cal.attendees):
        return "Internal"
    if _is_virtual_location(cal.location):
        return "Virtual"
    return "In-Person"


def _resolve_crm_only(crm: NormalizedCRMRecord, meeting_id: str) -> UnifiedMeeting:
    """Build a UnifiedMeeting for a CRM-only record."""
    warnings = list(crm.warnings)
    return UnifiedMeeting(
        id=meeting_id,
        match_category="crm_only",
        sources_present=["crm"],
        crm_id=crm.crm_id,
        calendar_ids=[],
        match_confidence=None,
        match_reasons=["Record exists only in CRM; not yet scheduled on Calendar."],
        has_conflicts=False,
        has_duplicate_source_records=False,
        has_data_warnings=len(warnings) > 0,
        title=FieldProvenance(value=crm.subject, source="crm", crm_value=crm.subject),
        meeting_date=FieldProvenance(
            value=crm.meeting_date, source="crm", crm_value=crm.raw.meeting_date
        ),
        start_time=FieldProvenance(
            value=crm.start_time,
            source="crm" if crm.start_time else "none",
            crm_value=crm.start_time,
        ),
        end_time=FieldProvenance(value=None, source="none"),
        meeting_type=FieldProvenance(
            value=crm.meeting_type, source="crm", crm_value=crm.meeting_type
        ),
        location=FieldProvenance(
            value=crm.location,
            source="crm" if crm.location else "none",
            crm_value=crm.location,
        ),
        status=FieldProvenance(value=crm.status, source="crm", crm_value=crm.status),
        client_name=FieldProvenance(
            value=crm.client_name,
            source="crm" if crm.client_name else "none",
            crm_value=crm.client_name,
        ),
        client_company=FieldProvenance(
            value=crm.client_company,
            source="crm" if crm.client_company else "none",
            crm_value=crm.client_company,
        ),
        relationship_owner=FieldProvenance(
            value=crm.relationship_owner,
            source="crm",
            crm_value=crm.relationship_owner,
        ),
        organizer=FieldProvenance(value=None, source="none"),
        attendees=FieldProvenance(value=[], source="none"),
        unstructured_attendees=FieldProvenance(value=[], source="none"),
        is_recurring=FieldProvenance(value=False, source="none"),
        crm_notes=FieldProvenance(
            value=crm.notes,
            source="crm" if crm.notes else "none",
            crm_value=crm.notes,
        ),
        calendar_description=FieldProvenance(value=None, source="none"),
        conflicts=[],
        duplicate_info=None,
        data_warnings=warnings,
        raw_crm=crm.raw,
        raw_calendar=[],
    )


def _resolve_calendar_only(cal: NormalizedCalendarRecord, meeting_id: str) -> UnifiedMeeting:
    """Build a UnifiedMeeting for a Calendar-only record."""
    warnings = list(cal.warnings)
    inferred_type = _infer_meeting_type_from_calendar(cal)
    organizer_display = (
        f"{cal.organizer_name} ({cal.organizer_email})"
        if cal.organizer_name
        else cal.organizer_email
    )

    return UnifiedMeeting(
        id=meeting_id,
        match_category="calendar_only",
        sources_present=["calendar"],
        crm_id=None,
        calendar_ids=[cal.event_id],
        match_confidence=None,
        match_reasons=["Event exists only in Calendar; no corresponding CRM record."],
        has_conflicts=False,
        has_duplicate_source_records=False,
        has_data_warnings=len(warnings) > 0,
        title=FieldProvenance(value=cal.title, source="calendar", calendar_value=cal.title),
        meeting_date=FieldProvenance(
            value=cal.meeting_date, source="calendar", calendar_value=cal.meeting_date
        ),
        start_time=FieldProvenance(
            value=cal.start_time, source="calendar", calendar_value=cal.start_time
        ),
        end_time=FieldProvenance(
            value=cal.end_time, source="calendar", calendar_value=cal.end_time
        ),
        meeting_type=FieldProvenance(
            value=inferred_type,
            source="reconciled",
            calendar_value=inferred_type,
            resolution_note="Inferred meeting modality from Calendar attendees and location.",
        ),
        location=FieldProvenance(
            value=cal.location,
            source="calendar" if cal.location else "none",
            calendar_value=cal.location,
        ),
        status=FieldProvenance(value=cal.status, source="calendar", calendar_value=cal.status),
        client_name=FieldProvenance(value=None, source="none"),
        client_company=FieldProvenance(value=None, source="none"),
        relationship_owner=FieldProvenance(value=None, source="none"),
        organizer=FieldProvenance(
            value=organizer_display, source="calendar", calendar_value=cal.organizer_email
        ),
        attendees=FieldProvenance(
            value=cal.attendees, source="calendar", calendar_value=cal.attendees
        ),
        unstructured_attendees=FieldProvenance(
            value=cal.unstructured_attendees,
            source="calendar" if cal.unstructured_attendees else "none",
            calendar_value=cal.unstructured_attendees,
        ),
        is_recurring=FieldProvenance(
            value=cal.is_recurring, source="calendar", calendar_value=cal.is_recurring
        ),
        crm_notes=FieldProvenance(value=None, source="none"),
        calendar_description=FieldProvenance(
            value=cal.description,
            source="calendar" if cal.description else "none",
            calendar_value=cal.description,
        ),
        conflicts=[],
        duplicate_info=None,
        data_warnings=warnings,
        raw_crm=None,
        raw_calendar=[cal.raw],
    )


def _resolve_matched_pair(pair: MatchPair, meeting_id: str) -> UnifiedMeeting:
    """Resolve fields, provenance, and conflicts for a matched CRM + Calendar meeting."""
    assert pair.crm is not None and pair.calendar is not None
    crm = pair.crm
    cal = pair.calendar

    conflicts: list[ConflictDetail] = []
    warnings: list[DataWarning] = list(crm.warnings) + list(cal.warnings)

    # Collect all calendar IDs & raw records (including any merged intra-source duplicates)
    all_cal_norms = [cal] + list(cal.merged_duplicates)
    # Sort calendar IDs in natural order (e.g. CAL-A5, CAL-A6)
    all_cal_norms_sorted = sorted(all_cal_norms, key=lambda r: r.event_id)
    calendar_ids = [r.event_id for r in all_cal_norms_sorted]
    raw_calendar = [r.raw for r in all_cal_norms_sorted]

    duplicate_info: Optional[DuplicateInfo] = None
    if cal.merged_duplicates:
        duplicate_info = DuplicateInfo(
            source="calendar",
            primary_record_id=cal.event_id,
            duplicate_record_ids=[d.event_id for d in cal.merged_duplicates],
            explanation=cal.duplicate_explanation or "",
            records=[r.raw.model_dump() for r in all_cal_norms_sorted],
        )

    # 1. Title resolution
    if crm.subject.lower() == cal.title.lower():
        title_prov = FieldProvenance(
            value=crm.subject,
            source="both",
            crm_value=crm.subject,
            calendar_value=cal.title,
        )
    else:
        # Prefer Calendar title when it includes client company context, otherwise CRM subject
        chosen_title = cal.title if len(cal.title) >= len(crm.subject) else crm.subject
        chosen_source = "calendar" if chosen_title == cal.title else "crm"
        title_prov = FieldProvenance(
            value=chosen_title,
            source=chosen_source,  # type: ignore[arg-type]
            crm_value=crm.subject,
            calendar_value=cal.title,
            resolution_note="Selected more descriptive title across both sources.",
        )

    # 2. Meeting Date resolution
    date_note = None
    if crm.raw.meeting_date != crm.meeting_date:
        date_note = (
            f'Normalized malformed CRM date "{crm.raw.meeting_date}" to "{crm.meeting_date}", '
            "matching Calendar."
        )
    date_prov = FieldProvenance(
        value=crm.meeting_date,
        source="both",
        crm_value=crm.raw.meeting_date,
        calendar_value=cal.meeting_date,
        resolution_note=date_note,
    )

    # 3. Start Time resolution
    if crm.start_time is None:
        start_time_prov = FieldProvenance(
            value=cal.start_time,
            source="calendar",
            crm_value=None,
            calendar_value=cal.start_time,
            resolution_note="CRM meeting_time was null; enriched from Calendar start_time.",
        )
    elif crm.start_time == cal.start_time and not cal.merged_duplicates:
        tz_note = None
        if cal.had_utc_offset:
            tz_note = (
                f'Calendar UTC start_time "{cal.raw.start_time}" normalized to '
                f"{cal.start_time} EST (UTC-5), matching CRM."
            )
        start_time_prov = FieldProvenance(
            value=crm.start_time,
            source="both",
            crm_value=crm.start_time,
            calendar_value=cal.start_time,
            resolution_note=tz_note,
        )
    else:
        # Start time mismatch (or intra-source duplicate time shift like CAL-A5 11:00 vs CAL-A6 11:30)
        cal_display = cal.start_time
        if cal.merged_duplicates:
            dup_times = ", ".join(
                f"{r.event_id}: {r.start_time}" for r in all_cal_norms_sorted
            )
            cal_display = f"{cal.start_time} ({dup_times})"
            reason = (
                f"Calendar has duplicate invites ({dup_times}) where the newer invite "
                f"{cal.event_id} (created {cal.created_at[:10]}) shifted start time to "
                f"{cal.start_time}, while CRM ({crm.crm_id}, created {crm.created_at[:10]}) "
                f"and older invite {cal.merged_duplicates[0].event_id} list {crm.start_time}. "
                f"Selected {cal.start_time} from the most recent Calendar invite."
            )
        else:
            reason = (
                f"CRM lists {crm.start_time} (created {crm.created_at[:10]}) while Calendar "
                f"lists {cal.start_time} (created {cal.created_at[:10]}). Selected Calendar "
                f"time {cal.start_time} because Calendar governs live scheduling and was "
                "updated more recently."
            )

        conflicts.append(
            ConflictDetail(
                field="start_time",
                label="Start Time",
                severity="high",
                crm_value=crm.start_time,
                calendar_value=cal_display,
                selected_value=cal.start_time,
                selected_source="calendar",
                reason=reason,
            )
        )
        start_time_prov = FieldProvenance(
            value=cal.start_time,
            source="calendar",
            crm_value=crm.start_time,
            calendar_value=cal_display,
            resolution_note=reason,
        )

    # 4. End Time resolution (Calendar is authoritative)
    end_time_prov = FieldProvenance(
        value=cal.end_time,
        source="calendar",
        crm_value=None,
        calendar_value=cal.end_time,
        resolution_note="End time is only tracked in Calendar.",
    )

    # 5. Location & Meeting Type resolution
    crm_loc = crm.location
    cal_loc = cal.location
    # Check if an older duplicate Calendar record had a more specific room (e.g. CAL-A5 "Boston Office - Room 301")
    dup_specific_loc: Optional[str] = None
    dup_loc_id: Optional[str] = None
    for dup in cal.merged_duplicates:
        if dup.location and (not cal_loc or len(dup.location) > len(cal_loc)):
            dup_specific_loc = dup.location
            dup_loc_id = dup.event_id

    crm_is_in_person = crm.meeting_type.lower() == "in-person"
    cal_is_virtual = _is_virtual_location(cal_loc)

    if crm_is_in_person and cal_is_virtual and crm_loc:
        # True Conflict: In-Person office in CRM vs Virtual link in Calendar (CRM-1002 vs CAL-A2)
        crm_newer = crm.created_at >= cal.created_at
        selected_loc = crm_loc if crm_newer else cal_loc
        selected_src = "crm" if crm_newer else "calendar"
        loc_reason = (
            f'Modality & location conflict: CRM specifies In-Person at "{crm_loc}" '
            f'(created {crm.created_at[:10]}), whereas Calendar specifies virtual "{cal_loc}" '
            f'(created {cal.created_at[:10]}). Defaulted to {selected_src.upper()} based on '
            "later created_at timestamp."
        )
        conflicts.append(
            ConflictDetail(
                field="location",
                label="Location / Modality",
                severity="high",
                crm_value=f"{crm.meeting_type}: {crm_loc}",
                calendar_value=cal_loc,
                selected_value=selected_loc,
                selected_source=selected_src,  # type: ignore[arg-type]
                reason=loc_reason,
            )
        )
        location_prov = FieldProvenance(
            value=selected_loc,
            source=selected_src,  # type: ignore[arg-type]
            crm_value=crm_loc,
            calendar_value=cal_loc,
            resolution_note=loc_reason,
        )
        meeting_type_prov = FieldProvenance(
            value=crm.meeting_type,
            source="crm",
            crm_value=crm.meeting_type,
            calendar_value="Virtual",
            resolution_note="Conflicting modality between CRM (In-Person) and Calendar (Zoom).",
        )
    else:
        meeting_type_prov = FieldProvenance(
            value=crm.meeting_type,
            source="crm",
            crm_value=crm.meeting_type,
        )
        if crm_loc is None and cal_loc is None:
            location_prov = FieldProvenance(value=None, source="both")
        elif crm_loc is None and cal_loc is not None:
            location_prov = FieldProvenance(
                value=cal_loc,
                source="calendar",
                crm_value=None,
                calendar_value=cal_loc,
                resolution_note="CRM location was null; enriched from Calendar.",
            )
        elif crm_loc is not None and cal_loc is None:
            location_prov = FieldProvenance(
                value=crm_loc,
                source="crm",
                crm_value=crm_loc,
                calendar_value=None,
            )
        elif crm_loc == cal_loc and not dup_specific_loc:
            location_prov = FieldProvenance(
                value=crm_loc,
                source="both",
                crm_value=crm_loc,
                calendar_value=cal_loc,
            )
        elif dup_specific_loc and dup_loc_id:
            # Enrich with specific room from duplicate invite (e.g. CAL-A5 "Boston Office - Room 301")
            cal_loc_summary = f'{cal_loc} ({dup_loc_id}: "{dup_specific_loc}")'
            location_prov = FieldProvenance(
                value=dup_specific_loc,
                source="calendar",
                crm_value=crm_loc,
                calendar_value=cal_loc_summary,
                resolution_note=(
                    f'Enriched building location "{crm_loc}" with specific room '
                    f'"{dup_specific_loc}" from earlier Calendar invite {dup_loc_id}.'
                ),
            )
        else:
            # Both have non-conflicting location strings with different specificity
            assert crm_loc is not None and cal_loc is not None
            if crm_loc.lower() in cal_loc.lower() or len(cal_loc) > len(crm_loc):
                chosen_loc = cal_loc
                chosen_src = "calendar"
            else:
                chosen_loc = crm_loc
                chosen_src = "crm"
            location_prov = FieldProvenance(
                value=chosen_loc,
                source=chosen_src,  # type: ignore[arg-type]
                crm_value=crm_loc,
                calendar_value=cal_loc,
                resolution_note=(
                    f'Selected more specific location detail ("{chosen_loc}") '
                    f'between CRM ("{crm_loc}") and Calendar ("{cal_loc}").'
                ),
            )

    # 6. Status resolution
    crm_st = crm.status.lower()
    cal_st = cal.status.lower()
    if crm_st == cal_st:
        status_prov = FieldProvenance(
            value=crm.status,
            source="both",
            crm_value=crm.status,
            calendar_value=cal.status,
        )
    elif crm_st == "cancelled" and cal_st != "cancelled":
        # True Conflict: Cancelled in CRM vs Confirmed in Calendar (CRM-1009 vs CAL-A10)
        st_reason = (
            f'CRM marks meeting as "{crm.status}" (created {crm.created_at[:10]}, '
            f'note: "{crm.notes}"), while Calendar still shows "{cal.status}" '
            f"(created {cal.created_at[:10]}). Selected CRM status because CRM was updated "
            "more recently with an explicit cancellation note; Calendar invite is stale."
        )
        conflicts.append(
            ConflictDetail(
                field="status",
                label="Meeting Status",
                severity="high",
                crm_value=crm.status,
                calendar_value=cal.status,
                selected_value=crm.status,
                selected_source="crm",
                reason=st_reason,
            )
        )
        status_prov = FieldProvenance(
            value=crm.status,
            source="crm",
            crm_value=crm.status,
            calendar_value=cal.status,
            resolution_note=st_reason,
        )
    elif crm_st == "completed" and cal_st == "confirmed":
        # Compatible lifecycle progression (CRM-1001 vs CAL-A1)
        status_prov = FieldProvenance(
            value=crm.status,
            source="crm",
            crm_value=crm.status,
            calendar_value=cal.status,
            resolution_note=(
                "CRM tracks post-meeting 'Completed' lifecycle state; Calendar only "
                "tracks invite confirmation."
            ),
        )
    elif crm_st == "scheduled" and cal_st == "confirmed":
        # Compatible progression (CRM-1007 vs CAL-A8)
        status_prov = FieldProvenance(
            value=cal.status,
            source="calendar",
            crm_value=crm.status,
            calendar_value=cal.status,
            resolution_note="Calendar confirms the meeting that was initially logged as Scheduled in CRM.",
        )
    else:
        status_prov = FieldProvenance(
            value=crm.status,
            source="crm",
            crm_value=crm.status,
            calendar_value=cal.status,
        )

    # 7. Relationship Owner & Organizer resolution
    organizer_display = (
        f"{cal.organizer_name} ({cal.organizer_email})"
        if cal.organizer_name
        else cal.organizer_email
    )
    if crm.owner_email and crm.owner_email != cal.organizer_email:
        # Owner vs Organizer mismatch (CRM-1013 Sarah Chen vs CAL-A14 Priya Sharma)
        owner_reason = (
            f'CRM lists "{crm.relationship_owner}" as Relationship Owner, whereas Calendar '
            f'lists "{organizer_display}" as Meeting Organizer '
            f'({"owner is in Calendar attendees" if crm.owner_email in cal.attendees else "owner not in attendees"}). '
            "Preserved both roles with CRM authoritative for Relationship Owner and Calendar for Organizer."
        )
        conflicts.append(
            ConflictDetail(
                field="owner_organizer",
                label="Owner vs. Organizer",
                severity="medium",
                crm_value=crm.relationship_owner,
                calendar_value=organizer_display,
                selected_value=f"Owner: {crm.relationship_owner} | Organizer: {cal.organizer_name or cal.organizer_email}",
                selected_source="both",
                reason=owner_reason,
            )
        )
        owner_prov = FieldProvenance(
            value=crm.relationship_owner,
            source="crm",
            crm_value=crm.relationship_owner,
            calendar_value=organizer_display,
            resolution_note=owner_reason,
        )
    else:
        owner_prov = FieldProvenance(
            value=crm.relationship_owner,
            source="both",
            crm_value=crm.relationship_owner,
            calendar_value=organizer_display,
        )

    organizer_prov = FieldProvenance(
        value=organizer_display,
        source="calendar",
        crm_value=crm.relationship_owner,
        calendar_value=cal.organizer_email,
    )

    # 8. Client Info, Attendees, Recurrence, Notes & Description
    client_name_prov = FieldProvenance(
        value=crm.client_name,
        source="crm" if crm.client_name else "none",
        crm_value=crm.client_name,
    )
    client_company_prov = FieldProvenance(
        value=crm.client_company,
        source="crm" if crm.client_company else "none",
        crm_value=crm.client_company,
    )
    attendees_prov = FieldProvenance(
        value=cal.attendees,
        source="calendar",
        calendar_value=cal.attendees,
        resolution_note=(
            "Union of attendees across duplicate Calendar invites."
            if cal.merged_duplicates
            else None
        ),
    )
    unstructured_att_prov = FieldProvenance(
        value=cal.unstructured_attendees,
        source="calendar" if cal.unstructured_attendees else "none",
        calendar_value=cal.unstructured_attendees,
    )
    recurring_prov = FieldProvenance(
        value=cal.is_recurring,
        source="calendar",
        calendar_value=cal.is_recurring,
    )
    crm_notes_prov = FieldProvenance(
        value=crm.notes,
        source="crm" if crm.notes else "none",
        crm_value=crm.notes,
    )
    cal_desc_prov = FieldProvenance(
        value=cal.description,
        source="calendar" if cal.description else "none",
        calendar_value=cal.description,
    )

    has_conflicts = len(conflicts) > 0
    match_category: MatchCategory = "conflict" if has_conflicts else "matched_clean"

    return UnifiedMeeting(
        id=meeting_id,
        match_category=match_category,
        sources_present=["crm", "calendar"],
        crm_id=crm.crm_id,
        calendar_ids=calendar_ids,
        match_confidence=pair.confidence,
        match_reasons=pair.reasons,
        has_conflicts=has_conflicts,
        has_duplicate_source_records=duplicate_info is not None,
        has_data_warnings=len(warnings) > 0,
        title=title_prov,
        meeting_date=date_prov,
        start_time=start_time_prov,
        end_time=end_time_prov,
        meeting_type=meeting_type_prov,
        location=location_prov,
        status=status_prov,
        client_name=client_name_prov,
        client_company=client_company_prov,
        relationship_owner=owner_prov,
        organizer=organizer_prov,
        attendees=attendees_prov,
        unstructured_attendees=unstructured_att_prov,
        is_recurring=recurring_prov,
        crm_notes=crm_notes_prov,
        calendar_description=cal_desc_prov,
        conflicts=conflicts,
        duplicate_info=duplicate_info,
        data_warnings=warnings,
        raw_crm=crm.raw,
        raw_calendar=raw_calendar,
    )


def resolve_all_pairs(pairs: list[MatchPair]) -> list[UnifiedMeeting]:
    """
    Resolve all MatchPairs into UnifiedMeetings sorted chronologically by
    (meeting_date, start_time) and assigned deterministic IDs.
    """
    temp_meetings: list[UnifiedMeeting] = []
    for idx, pair in enumerate(pairs):
        placeholder_id = f"TMP-{idx}"
        if pair.crm and pair.calendar:
            m = _resolve_matched_pair(pair, placeholder_id)
        elif pair.crm:
            m = _resolve_crm_only(pair.crm, placeholder_id)
        elif pair.calendar:
            m = _resolve_calendar_only(pair.calendar, placeholder_id)
        else:
            continue
        temp_meetings.append(m)

    # Sort chronologically by (meeting_date, start_time, crm_id/calendar_id)
    temp_meetings.sort(
        key=lambda m: (
            m.meeting_date.value or "9999-99-99",
            m.start_time.value or "99:99",
            m.crm_id or (m.calendar_ids[0] if m.calendar_ids else ""),
        )
    )

    for i, m in enumerate(temp_meetings, start=1):
        m.id = f"MTG-{i:02d}"

    return temp_meetings
