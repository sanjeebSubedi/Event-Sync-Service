"""FastAPI REST API for the Event Sync Service."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.reconciliation import (
    ReconciliationResult,
    ReconciliationSummary,
    UnifiedMeeting,
    reconcile_from_files,
)

CategoryFilter = Literal[
    "all",
    "matched_clean",
    "conflict",
    "crm_only",
    "calendar_only",
    "duplicates",
    "warnings",
]


class MeetingsListResponse(BaseModel):
    """Response schema for GET /api/meetings."""

    summary: ReconciliationSummary
    total_filtered: int
    meetings: list[UnifiedMeeting]


app = FastAPI(
    title="Event Sync Service API",
    description=(
        "Ingests CRM and Calendar meeting records, reconciles them via a 4-stage "
        "pipeline, and exposes unified meetings with field-level provenance and conflicts."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache the latest reconciliation result in memory (refreshable via POST /api/sync)
_cached_result: Optional[ReconciliationResult] = None


def get_reconciliation_result(force_reload: bool = False) -> ReconciliationResult:
    """Return the reconciled meeting dataset, loading from disk on first access or reload."""
    global _cached_result
    if _cached_result is None or force_reload:
        _cached_result = reconcile_from_files()
    return _cached_result


def _matches_search(meeting: UnifiedMeeting, query: str) -> bool:
    """Check whether a meeting matches a free-text search query."""
    q = query.strip().lower()
    if not q:
        return True

    searchable_fields: list[Optional[str]] = [
        meeting.id,
        meeting.crm_id,
        " ".join(meeting.calendar_ids),
        meeting.title.value,
        meeting.title.crm_value,
        meeting.title.calendar_value,
        meeting.client_name.value,
        meeting.client_company.value,
        meeting.relationship_owner.value,
        meeting.organizer.value,
        meeting.location.value,
        meeting.location.crm_value,
        meeting.location.calendar_value,
        meeting.status.value,
        meeting.meeting_type.value,
        meeting.crm_notes.value,
        meeting.calendar_description.value,
        " ".join(meeting.attendees.value or []),
    ]
    return any(field and q in field.lower() for field in searchable_fields)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "service": "event-sync-service"}


@app.get("/api/meetings", response_model=MeetingsListResponse)
def list_meetings(
    category: CategoryFilter = Query(
        default="all",
        description="Filter by reconciliation category (all, matched_clean, conflict, crm_only, calendar_only, duplicates, warnings).",
    ),
    owner: Optional[str] = Query(
        default=None,
        description="Filter by relationship owner or calendar organizer name/email.",
    ),
    status: Optional[str] = Query(
        default=None,
        description="Filter by resolved meeting status (e.g. Confirmed, Completed, Cancelled, Tentative, Scheduled).",
    ),
    search: Optional[str] = Query(
        default=None,
        description="Free-text search across title, client, company, location, notes, attendees, and source IDs.",
    ),
) -> MeetingsListResponse:
    """Return reconciled meetings with global summary statistics and optional filters."""
    result = get_reconciliation_result()
    filtered = list(result.meetings)

    if category != "all":
        if category == "duplicates":
            filtered = [m for m in filtered if m.has_duplicate_source_records]
        elif category == "warnings":
            filtered = [m for m in filtered if m.has_data_warnings]
        else:
            filtered = [m for m in filtered if m.match_category == category]

    if owner and owner.strip() and owner.strip().lower() != "all":
        owner_q = owner.strip().lower()
        filtered = [
            m
            for m in filtered
            if (m.relationship_owner.value and owner_q in m.relationship_owner.value.lower())
            or (m.organizer.value and owner_q in m.organizer.value.lower())
        ]

    if status and status.strip() and status.strip().lower() != "all":
        status_q = status.strip().lower()
        filtered = [
            m
            for m in filtered
            if m.status.value and m.status.value.lower() == status_q
        ]

    if search and search.strip():
        filtered = [m for m in filtered if _matches_search(m, search)]

    return MeetingsListResponse(
        summary=result.summary,
        total_filtered=len(filtered),
        meetings=filtered,
    )


@app.get("/api/meetings/{meeting_id}", response_model=UnifiedMeeting)
def get_meeting(meeting_id: str) -> UnifiedMeeting:
    """
    Retrieve a single unified meeting by its unified ID (e.g. MTG-01)
    or by a source record ID (e.g. CRM-1002 or CAL-A2).
    """
    result = get_reconciliation_result()
    target = meeting_id.strip().upper()

    for m in result.meetings:
        if m.id.upper() == target:
            return m
        if m.crm_id and m.crm_id.upper() == target:
            return m
        if any(cal_id.upper() == target for cal_id in m.calendar_ids):
            return m

    raise HTTPException(
        status_code=404,
        detail=f'Meeting "{meeting_id}" not found.',
    )


@app.post("/api/sync", response_model=MeetingsListResponse)
def resync_sources() -> MeetingsListResponse:
    """Re-ingest CRM and Calendar JSON files from disk and re-run reconciliation."""
    result = get_reconciliation_result(force_reload=True)
    return MeetingsListResponse(
        summary=result.summary,
        total_filtered=len(result.meetings),
        meetings=result.meetings,
    )


# Serve built React frontend if frontend/dist exists
FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
