"""Tests for the 4-stage Event Sync reconciliation engine."""

from __future__ import annotations

from backend.reconciliation import reconcile_from_files


def test_summary_counts() -> None:
    result = reconcile_from_files()
    s = result.summary

    assert s.total_raw_crm_records == 20
    assert s.total_raw_calendar_records == 22
    assert s.total_unified_meetings == 24
    assert s.matched_clean_count == 12
    assert s.conflict_count == 5
    assert s.crm_only_count == 3
    assert s.calendar_only_count == 4
    assert s.intra_source_duplicates_count == 1
    assert s.total_warnings_count >= 7


def test_exact_pairings_and_single_source_records() -> None:
    result = reconcile_from_files()

    matched_map = {
        m.crm_id: m.calendar_ids
        for m in result.meetings
        if m.crm_id is not None and m.calendar_ids
    }

    expected_pairs = {
        "CRM-1001": ["CAL-A1"],
        "CRM-1002": ["CAL-A2"],
        "CRM-1004": ["CAL-A4"],
        "CRM-1005": ["CAL-A5", "CAL-A6"],
        "CRM-1006": ["CAL-A7"],
        "CRM-1007": ["CAL-A8"],
        "CRM-1008": ["CAL-A9"],
        "CRM-1009": ["CAL-A10"],
        "CRM-1011": ["CAL-A12"],
        "CRM-1012": ["CAL-A13"],
        "CRM-1013": ["CAL-A14"],
        "CRM-1014": ["CAL-A15"],
        "CRM-1015": ["CAL-A16"],
        "CRM-1016": ["CAL-A17"],
        "CRM-1017": ["CAL-A20"],
        "CRM-1018": ["CAL-A21"],
        "CRM-1019": ["CAL-A22"],
    }
    assert matched_map == expected_pairs

    crm_only_ids = sorted(
        m.crm_id for m in result.meetings if m.match_category == "crm_only" and m.crm_id
    )
    assert crm_only_ids == ["CRM-1003", "CRM-1010", "CRM-1020"]

    cal_only_ids = sorted(
        m.calendar_ids[0]
        for m in result.meetings
        if m.match_category == "calendar_only" and m.calendar_ids
    )
    assert cal_only_ids == ["CAL-A11", "CAL-A18", "CAL-A19", "CAL-A3"]


def test_five_conflict_meetings() -> None:
    result = reconcile_from_files()
    by_crm = {m.crm_id: m for m in result.meetings if m.crm_id}

    conflict_crm_ids = sorted(
        m.crm_id for m in result.meetings if m.has_conflicts and m.crm_id
    )
    assert conflict_crm_ids == [
        "CRM-1002",
        "CRM-1005",
        "CRM-1009",
        "CRM-1013",
        "CRM-1016",
    ]

    # 1. CRM-1002 vs CAL-A2: Location & Modality conflict (In-Person vs Zoom)
    m_1002 = by_crm["CRM-1002"]
    assert m_1002.conflicts[0].field == "location"
    assert m_1002.location.value == "NYC Office - 30th Floor"
    assert m_1002.location.source == "crm"

    # 2. CRM-1005 vs CAL-A5 & CAL-A6: Intra-source duplicate + Start Time conflict
    m_1005 = by_crm["CRM-1005"]
    assert m_1005.has_duplicate_source_records is True
    assert m_1005.duplicate_info is not None
    assert m_1005.duplicate_info.primary_record_id == "CAL-A6"
    assert m_1005.duplicate_info.duplicate_record_ids == ["CAL-A5"]
    assert m_1005.start_time.value == "11:30"
    assert m_1005.location.value == "Boston Office - Room 301"
    assert "sandra.mills@pinnaclegp.com" in (m_1005.attendees.value or [])

    # 3. CRM-1009 vs CAL-A10: Status conflict (Cancelled vs Confirmed)
    m_1009 = by_crm["CRM-1009"]
    assert m_1009.conflicts[0].field == "status"
    assert m_1009.status.value == "Cancelled"
    assert m_1009.status.source == "crm"

    # 4. CRM-1013 vs CAL-A14: Owner vs Organizer conflict (Sarah Chen vs Priya Sharma)
    m_1013 = by_crm["CRM-1013"]
    assert m_1013.conflicts[0].field == "owner_organizer"
    assert m_1013.relationship_owner.value == "Sarah Chen"
    assert "priya.sharma@firma.com" in (m_1013.organizer.value or "")

    # 5. CRM-1016 vs CAL-A17: Start Time conflict (13:00 vs 15:00)
    m_1016 = by_crm["CRM-1016"]
    assert m_1016.conflicts[0].field == "start_time"
    assert m_1016.start_time.value == "15:00"
    assert m_1016.start_time.source == "calendar"


def test_normalizations_and_enrichments() -> None:
    result = reconcile_from_files()
    by_crm = {m.crm_id: m for m in result.meetings if m.crm_id}
    by_cal = {
        cal_id: m
        for m in result.meetings
        for cal_id in m.calendar_ids
    }

    # Malformed date "03-15/2025" in CRM-1008 normalized to "2025-03-15"
    m_1008 = by_crm["CRM-1008"]
    assert m_1008.meeting_date.value == "2025-03-15"
    assert m_1008.has_conflicts is False
    assert m_1008.has_data_warnings is True

    # Timezone UTC 'Z' in CAL-A4 ("2025-03-13T19:00:00Z") normalized to "14:00" matching CRM-1004
    m_1004 = by_crm["CRM-1004"]
    assert m_1004.start_time.value == "14:00"
    assert m_1004.start_time.source == "both"
    assert m_1004.has_conflicts is False

    # Missing meeting_time and location in CRM-1007 filled from CAL-A8
    m_1007 = by_crm["CRM-1007"]
    assert m_1007.start_time.value == "15:00"
    assert m_1007.start_time.source == "calendar"
    assert m_1007.location.value == "Zoom"
    assert m_1007.location.source == "calendar"
    assert m_1007.status.value == "Confirmed"

    # Malformed email "raj.patel[at]atlasvc.com" in CAL-A16 sanitized
    m_1015 = by_crm["CRM-1015"]
    assert "raj.patel@atlasvc.com" in (m_1015.attendees.value or [])

    # Placeholder attendee "external-guests" in CAL-A20 separated into unstructured_attendees
    m_1017 = by_crm["CRM-1017"]
    assert "external-guests" not in (m_1017.attendees.value or [])
    assert m_1017.unstructured_attendees.value == ["external-guests"]

    # Truncated timestamp "2025-03-14T20:00" in CAL-A11 normalized to "20:00"
    m_a11 = by_cal["CAL-A11"]
    assert m_a11.end_time.value == "20:00"
    assert m_a11.has_data_warnings is True
