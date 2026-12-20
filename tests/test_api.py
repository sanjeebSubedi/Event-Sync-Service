"""Tests for the FastAPI REST API endpoints in backend/main.py."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from backend.main import get_meeting, health_check, list_meetings, resync_sources


def test_health_check() -> None:
    resp = health_check()
    assert resp == {"status": "ok", "service": "event-sync-service"}


def test_list_meetings_and_category_filters() -> None:
    all_resp = list_meetings(category="all", owner=None, status=None, search=None)
    assert all_resp.summary.total_unified_meetings == 24
    assert all_resp.total_filtered == 24
    assert len(all_resp.meetings) == 24

    conflict_resp = list_meetings(
        category="conflict", owner=None, status=None, search=None
    )
    assert conflict_resp.total_filtered == 5
    assert all(m.has_conflicts for m in conflict_resp.meetings)

    clean_resp = list_meetings(
        category="matched_clean", owner=None, status=None, search=None
    )
    assert clean_resp.total_filtered == 12

    crm_only_resp = list_meetings(
        category="crm_only", owner=None, status=None, search=None
    )
    assert crm_only_resp.total_filtered == 3

    cal_only_resp = list_meetings(
        category="calendar_only", owner=None, status=None, search=None
    )
    assert cal_only_resp.total_filtered == 4

    dup_resp = list_meetings(
        category="duplicates", owner=None, status=None, search=None
    )
    assert dup_resp.total_filtered == 1
    assert dup_resp.meetings[0].crm_id == "CRM-1005"

    warn_resp = list_meetings(
        category="warnings", owner=None, status=None, search=None
    )
    assert warn_resp.total_filtered == all_resp.summary.meetings_with_warnings_count


def test_owner_status_and_search_filters() -> None:
    priya_resp = list_meetings(
        category="all", owner="Priya Sharma", status=None, search=None
    )
    assert priya_resp.total_filtered == 2  # CAL-A11 and CRM-1013/CAL-A14

    cancelled_resp = list_meetings(
        category="all", owner=None, status="Cancelled", search=None
    )
    assert cancelled_resp.total_filtered == 1
    assert cancelled_resp.meetings[0].crm_id == "CRM-1009"

    search_resp = list_meetings(
        category="all", owner=None, status=None, search="Pinnacle Group"
    )
    assert search_resp.total_filtered == 1
    assert search_resp.meetings[0].crm_id == "CRM-1005"

    attendee_search_resp = list_meetings(
        category="all", owner=None, status=None, search="pinnaclegp.com"
    )
    assert attendee_search_resp.total_filtered == 2


def test_get_meeting_by_unified_or_source_id() -> None:
    m_by_unified = get_meeting("MTG-01")
    assert m_by_unified.id == "MTG-01"
    assert m_by_unified.crm_id == "CRM-1001"

    m_by_crm = get_meeting("CRM-1002")
    assert m_by_crm.crm_id == "CRM-1002"
    assert m_by_crm.calendar_ids == ["CAL-A2"]

    m_by_cal = get_meeting("CAL-A5")
    assert m_by_cal.crm_id == "CRM-1005"
    assert m_by_cal.calendar_ids == ["CAL-A5", "CAL-A6"]

    with pytest.raises(HTTPException) as exc_info:
        get_meeting("NON-EXISTENT-ID")
    assert exc_info.value.status_code == 404


def test_resync_sources() -> None:
    resp = resync_sources()
    assert resp.summary.total_unified_meetings == 24
    assert resp.total_filtered == 24
