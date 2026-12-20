"""Pydantic schemas for the 4-stage Event Sync reconciliation pipeline."""

from __future__ import annotations

from typing import Any, Generic, Literal, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")

SourceType = Literal["crm", "calendar", "both", "reconciled", "none"]
MatchCategory = Literal["matched_clean", "conflict", "crm_only", "calendar_only"]


class RawCRMRecord(BaseModel):
    """Raw record schema from data/crm_events.json."""

    crm_id: str
    subject: str
    client_name: Optional[str] = None
    client_company: Optional[str] = None
    relationship_owner: str
    meeting_date: str
    meeting_time: Optional[str] = None
    meeting_type: str
    location: Optional[str] = None
    notes: Optional[str] = None
    status: str
    created_at: str


class RawCalendarRecord(BaseModel):
    """Raw record schema from data/calendar_events.json."""

    event_id: str
    title: str
    organizer: str
    attendees: list[str] = Field(default_factory=list)
    start_time: str
    end_time: str
    location: Optional[str] = None
    description: Optional[str] = None
    is_recurring: bool = False
    status: str
    created_at: str


class DataWarning(BaseModel):
    """Records a data hygiene issue that was cleaned during Stage 1 normalization."""

    source: Literal["crm", "calendar"]
    record_id: str
    field: str
    raw_value: Any
    normalized_value: Any
    message: str


class NormalizedCRMRecord(BaseModel):
    """Cleaned and canonicalized CRM record produced by Stage 1."""

    raw: RawCRMRecord
    crm_id: str
    subject: str
    client_name: Optional[str] = None
    client_company: Optional[str] = None
    relationship_owner: str
    owner_email: Optional[str] = None
    meeting_date: str
    start_time: Optional[str] = None
    meeting_type: str
    location: Optional[str] = None
    notes: Optional[str] = None
    status: str
    created_at: str
    warnings: list[DataWarning] = Field(default_factory=list)


class NormalizedCalendarRecord(BaseModel):
    """Cleaned and canonicalized Calendar record produced by Stage 1 & Stage 2."""

    raw: RawCalendarRecord
    event_id: str
    title: str
    organizer_email: str
    organizer_name: Optional[str] = None
    attendees: list[str] = Field(default_factory=list)
    unstructured_attendees: list[str] = Field(default_factory=list)
    meeting_date: str
    start_time: str
    end_time: str
    start_iso: str
    end_iso: str
    had_utc_offset: bool = False
    location: Optional[str] = None
    description: Optional[str] = None
    is_recurring: bool = False
    status: str
    created_at: str
    warnings: list[DataWarning] = Field(default_factory=list)
    merged_duplicates: list[ NormalizedCalendarRecord] = Field(default_factory=list)
    duplicate_explanation: Optional[str] = None


class FieldProvenance(BaseModel, Generic[T]):
    """Tracks the canonical value of a field alongside its source provenance."""

    value: Optional[T] = None
    source: SourceType
    crm_value: Optional[T] = None
    calendar_value: Optional[T] = None
    resolution_note: Optional[str] = None


class ConflictDetail(BaseModel):
    """Describes a material contradiction between sources on a specific field."""

    field: str
    label: str
    severity: Literal["high", "medium", "low"]
    crm_value: Any = None
    calendar_value: Any = None
    selected_value: Any = None
    selected_source: SourceType
    reason: str


class DuplicateInfo(BaseModel):
    """Describes intra-source duplicate records that were collapsed in Stage 2."""

    source: Literal["crm", "calendar"]
    primary_record_id: str
    duplicate_record_ids: list[str]
    explanation: str
    records: list[dict[str, Any]] = Field(default_factory=list)


class UnifiedMeeting(BaseModel):
    """A reconciled real-world meeting with field-level provenance and conflicts."""

    id: str
    match_category: MatchCategory
    sources_present: list[Literal["crm", "calendar"]]
    crm_id: Optional[str] = None
    calendar_ids: list[str] = Field(default_factory=list)
    match_confidence: Optional[float] = None
    match_reasons: list[str] = Field(default_factory=list)

    has_conflicts: bool = False
    has_duplicate_source_records: bool = False
    has_data_warnings: bool = False

    # Reconciled fields with source provenance
    title: FieldProvenance[str]
    meeting_date: FieldProvenance[str]
    start_time: FieldProvenance[str]
    end_time: FieldProvenance[str]
    meeting_type: FieldProvenance[str]
    location: FieldProvenance[str]
    status: FieldProvenance[str]
    client_name: FieldProvenance[str]
    client_company: FieldProvenance[str]
    relationship_owner: FieldProvenance[str]
    organizer: FieldProvenance[str]
    attendees: FieldProvenance[list[str]]
    unstructured_attendees: FieldProvenance[list[str]]
    is_recurring: FieldProvenance[bool]
    crm_notes: FieldProvenance[str]
    calendar_description: FieldProvenance[str]

    conflicts: list[ConflictDetail] = Field(default_factory=list)
    duplicate_info: Optional[DuplicateInfo] = None
    data_warnings: list[DataWarning] = Field(default_factory=list)

    raw_crm: Optional[RawCRMRecord] = None
    raw_calendar: list[RawCalendarRecord] = Field(default_factory=list)


class ReconciliationSummary(BaseModel):
    """Aggregate statistics across the reconciliation pipeline."""

    total_raw_crm_records: int
    total_raw_calendar_records: int
    total_unified_meetings: int
    matched_clean_count: int
    conflict_count: int
    crm_only_count: int
    calendar_only_count: int
    intra_source_duplicates_count: int
    meetings_with_warnings_count: int
    total_warnings_count: int


class ReconciliationResult(BaseModel):
    """Full output of the reconciliation engine."""

    summary: ReconciliationSummary
    meetings: list[UnifiedMeeting]
