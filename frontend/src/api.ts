export type SourceType = "crm" | "calendar" | "both" | "reconciled" | "none";
export type MatchCategory =
  | "matched_clean"
  | "conflict"
  | "crm_only"
  | "calendar_only";
export type Severity = "high" | "medium" | "low";

export interface DataWarning {
  source: "crm" | "calendar";
  record_id: string;
  field: string;
  raw_value: unknown;
  normalized_value: unknown;
  message: string;
}

export interface FieldProvenance<T = unknown> {
  value: T | null;
  source: SourceType;
  crm_value?: T | null;
  calendar_value?: T | null;
  resolution_note?: string | null;
}

export interface ConflictDetail {
  field: string;
  label: string;
  severity: Severity;
  crm_value: unknown;
  calendar_value: unknown;
  selected_value: unknown;
  selected_source: SourceType;
  reason: string;
}

export interface DuplicateInfo {
  source: "crm" | "calendar";
  primary_record_id: string;
  duplicate_record_ids: string[];
  explanation: string;
  records: Record<string, unknown>[];
}

export interface RawCRMRecord {
  crm_id: string;
  subject: string;
  client_name: string | null;
  client_company: string | null;
  relationship_owner: string;
  meeting_date: string;
  meeting_time: string | null;
  meeting_type: string;
  location: string | null;
  notes: string | null;
  status: string;
  created_at: string;
}

export interface RawCalendarRecord {
  event_id: string;
  title: string;
  organizer: string;
  attendees: string[];
  start_time: string;
  end_time: string;
  location: string | null;
  description: string | null;
  is_recurring: boolean;
  status: string;
  created_at: string;
}

export interface UnifiedMeeting {
  id: string;
  match_category: MatchCategory;
  sources_present: Array<"crm" | "calendar">;
  crm_id: string | null;
  calendar_ids: string[];
  match_confidence: number | null;
  match_reasons: string[];
  has_conflicts: boolean;
  has_duplicate_source_records: boolean;
  has_data_warnings: boolean;

  title: FieldProvenance<string>;
  meeting_date: FieldProvenance<string>;
  start_time: FieldProvenance<string>;
  end_time: FieldProvenance<string>;
  meeting_type: FieldProvenance<string>;
  location: FieldProvenance<string>;
  status: FieldProvenance<string>;
  client_name: FieldProvenance<string>;
  client_company: FieldProvenance<string>;
  relationship_owner: FieldProvenance<string>;
  organizer: FieldProvenance<string>;
  attendees: FieldProvenance<string[]>;
  unstructured_attendees: FieldProvenance<string[]>;
  is_recurring: FieldProvenance<boolean>;
  crm_notes: FieldProvenance<string>;
  calendar_description: FieldProvenance<string>;

  conflicts: ConflictDetail[];
  duplicate_info: DuplicateInfo | null;
  data_warnings: DataWarning[];
  raw_crm: RawCRMRecord | null;
  raw_calendar: RawCalendarRecord[];
}

export interface ReconciliationSummary {
  total_raw_crm_records: number;
  total_raw_calendar_records: number;
  total_unified_meetings: number;
  matched_clean_count: number;
  conflict_count: number;
  crm_only_count: number;
  calendar_only_count: number;
  intra_source_duplicates_count: number;
  meetings_with_warnings_count: number;
  total_warnings_count: number;
}

export interface MeetingsListResponse {
  summary: ReconciliationSummary;
  total_filtered: number;
  meetings: UnifiedMeeting[];
}

export type CategoryFilter =
  | "all"
  | "matched_clean"
  | "conflict"
  | "crm_only"
  | "calendar_only"
  | "duplicates"
  | "warnings";

export async function fetchMeetings(params: {
  category?: CategoryFilter;
  owner?: string;
  status?: string;
  search?: string;
} = {}): Promise<MeetingsListResponse> {
  const query = new URLSearchParams();
  if (params.category && params.category !== "all") {
    query.set("category", params.category);
  }
  if (params.owner && params.owner !== "all") {
    query.set("owner", params.owner);
  }
  if (params.status && params.status !== "all") {
    query.set("status", params.status);
  }
  if (params.search) {
    query.set("search", params.search);
  }

  const qs = query.toString();
  const url = `/api/meetings${qs ? `?${qs}` : ""}`;
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`Failed to load meetings: ${resp.status} ${resp.statusText}`);
  }
  return (await resp.json()) as MeetingsListResponse;
}

export async function fetchMeeting(id: string): Promise<UnifiedMeeting> {
  const resp = await fetch(`/api/meetings/${encodeURIComponent(id)}`);
  if (!resp.ok) {
    throw new Error(`Failed to load meeting: ${resp.status} ${resp.statusText}`);
  }
  return (await resp.json()) as UnifiedMeeting;
}
