"""4-stage Reconciliation Engine orchestrator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from backend.reconciliation.deduplicator import deduplicate_calendar_records
from backend.reconciliation.matcher import match_records
from backend.reconciliation.normalizer import (
    normalize_calendar_record,
    normalize_crm_record,
)
from backend.reconciliation.resolver import resolve_all_pairs
from backend.reconciliation.schemas import (
    RawCalendarRecord,
    RawCRMRecord,
    ReconciliationResult,
    ReconciliationSummary,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_raw_sources(
    crm_path: Optional[Path] = None,
    calendar_path: Optional[Path] = None,
) -> tuple[list[RawCRMRecord], list[RawCalendarRecord]]:
    """Load raw CRM and Calendar JSON files from disk."""
    crm_file = crm_path or (DEFAULT_DATA_DIR / "crm_events.json")
    cal_file = calendar_path or (DEFAULT_DATA_DIR / "calendar_events.json")

    with open(crm_file, "r", encoding="utf-8") as f:
        raw_crm_data = json.load(f)
    with open(cal_file, "r", encoding="utf-8") as f:
        raw_cal_data = json.load(f)

    crm_records = [RawCRMRecord.model_validate(item) for item in raw_crm_data]
    cal_records = [RawCalendarRecord.model_validate(item) for item in raw_cal_data]
    return crm_records, cal_records


def run_reconciliation_pipeline(
    raw_crm: list[RawCRMRecord],
    raw_calendar: list[RawCalendarRecord],
) -> ReconciliationResult:
    """
    Execute the 4-stage reconciliation pipeline:
      Stage 1: Normalize & Clean
      Stage 2: Intra-Source Deduplicate
      Stage 3: Cross-Source Match
      Stage 4: Field Resolution, Provenance & Conflict Detection
    """
    # Stage 1: Normalization & Data Hygiene
    norm_crm = [normalize_crm_record(r) for r in raw_crm]
    norm_cal = [normalize_calendar_record(r) for r in raw_calendar]

    # Stage 2: Intra-Source Deduplication
    dedup_cal = deduplicate_calendar_records(norm_cal)

    # Stage 3: Cross-Source Entity Resolution
    pairs = match_records(norm_crm, dedup_cal)

    # Stage 4: Field Resolution, Provenance & Conflict Detection
    meetings = resolve_all_pairs(pairs)

    matched_clean_count = sum(
        1 for m in meetings if m.match_category == "matched_clean"
    )
    conflict_count = sum(1 for m in meetings if m.match_category == "conflict")
    crm_only_count = sum(1 for m in meetings if m.match_category == "crm_only")
    calendar_only_count = sum(
        1 for m in meetings if m.match_category == "calendar_only"
    )
    intra_source_duplicates_count = sum(
        1 for m in meetings if m.has_duplicate_source_records
    )
    meetings_with_warnings_count = sum(1 for m in meetings if m.has_data_warnings)
    total_warnings_count = sum(len(m.data_warnings) for m in meetings)

    summary = ReconciliationSummary(
        total_raw_crm_records=len(raw_crm),
        total_raw_calendar_records=len(raw_calendar),
        total_unified_meetings=len(meetings),
        matched_clean_count=matched_clean_count,
        conflict_count=conflict_count,
        crm_only_count=crm_only_count,
        calendar_only_count=calendar_only_count,
        intra_source_duplicates_count=intra_source_duplicates_count,
        meetings_with_warnings_count=meetings_with_warnings_count,
        total_warnings_count=total_warnings_count,
    )

    return ReconciliationResult(summary=summary, meetings=meetings)


def reconcile_from_files(
    crm_path: Optional[Path] = None,
    calendar_path: Optional[Path] = None,
) -> ReconciliationResult:
    """Convenience entry point to load files and run the full pipeline."""
    raw_crm, raw_calendar = load_raw_sources(crm_path=crm_path, calendar_path=calendar_path)
    return run_reconciliation_pipeline(raw_crm, raw_calendar)
