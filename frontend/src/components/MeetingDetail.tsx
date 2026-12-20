import { useState } from "react";
import type { FieldProvenance, UnifiedMeeting } from "../api";
import ConflictCard from "./ConflictCard";
import SourceBadge from "./SourceBadge";

function ProvenanceRow({
  label,
  field,
}: {
  label: string;
  field: FieldProvenance<unknown>;
}) {
  const value = Array.isArray(field.value)
    ? field.value.join(", ") || "[] (empty)"
    : field.value === null || field.value === undefined || field.value === ""
      ? "—"
      : String(field.value);

  return (
    <div className="grid grid-cols-[130px_1fr_auto] items-start gap-3 border-b border-slate-100 py-2">
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {label}
      </div>
      <div className="text-sm text-slate-800">{value}</div>
      <SourceBadge source={field.source} />
    </div>
  );
}

function JSONBlock({
  label,
  data,
}: {
  label: string;
  data: unknown;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded border border-slate-200">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-3 py-2 text-left text-xs font-semibold text-slate-600 hover:bg-slate-50"
      >
        <span>{label}</span>
        <span>{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <pre className="overflow-x-auto border-t border-slate-200 bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-700">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </div>
  );
}

export default function MeetingDetail({ meeting }: { meeting: UnifiedMeeting }) {
  return (
    <div className="space-y-5">
      {/* Conflict banner */}
      {meeting.has_conflicts && (
        <div className="rounded-lg border border-red-300 bg-red-50 p-3">
          <div className="mb-2 text-sm font-bold text-red-800">
            ⚠ {meeting.conflicts.length} Conflict
            {meeting.conflicts.length > 1 ? "s" : ""} Detected
          </div>
          <div className="space-y-3">
            {meeting.conflicts.map((c) => (
              <ConflictCard conflict={c} key={c.field} />
            ))}
          </div>
        </div>
      )}

      {/* Intra-source duplicate note */}
      {meeting.duplicate_info && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3">
          <div className="mb-1 text-sm font-bold text-amber-800">
            ⟳ Duplicate Source Records Merged
          </div>
          <p className="text-xs text-amber-700">
            {meeting.duplicate_info.explanation}
          </p>
        </div>
      )}

      {/* Data hygiene warnings */}
      {meeting.has_data_warnings && meeting.data_warnings.length > 0 && (
        <div className="rounded-lg border border-sky-300 bg-sky-50 p-3">
          <div className="mb-1 text-sm font-bold text-sky-800">
            🧹 Data Cleaned ({meeting.data_warnings.length})
          </div>
          <ul className="list-inside list-disc space-y-1 text-xs text-sky-700">
            {meeting.data_warnings.map((w, i) => (
              <li key={i}>
                <span className="font-semibold">
                  [{w.source} · {w.record_id}]
                </span>{" "}
                {w.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Field-level provenance */}
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="mb-2 text-sm font-bold text-slate-900">
          Reconciled Fields & Provenance
        </h3>
        <ProvenanceRow label="Title" field={meeting.title} />
        <ProvenanceRow label="Date" field={meeting.meeting_date} />
        <ProvenanceRow label="Start Time" field={meeting.start_time} />
        <ProvenanceRow label="End Time" field={meeting.end_time} />
        <ProvenanceRow label="Type" field={meeting.meeting_type} />
        <ProvenanceRow label="Location" field={meeting.location} />
        <ProvenanceRow label="Status" field={meeting.status} />
        <ProvenanceRow label="Client" field={meeting.client_name} />
        <ProvenanceRow label="Company" field={meeting.client_company} />
        <ProvenanceRow label="Rel. Owner" field={meeting.relationship_owner} />
        <ProvenanceRow label="Organizer" field={meeting.organizer} />
        <ProvenanceRow label="Attendees" field={meeting.attendees} />
        {meeting.unstructured_attendees.value &&
          meeting.unstructured_attendees.value.length > 0 && (
            <ProvenanceRow
              label="Other Guests"
              field={meeting.unstructured_attendees}
            />
          )}
        <ProvenanceRow
          label="Recurring"
          field={{
            ...meeting.is_recurring,
            value: meeting.is_recurring.value ? "Yes" : "No",
          }}
        />
        <ProvenanceRow label="CRM Notes" field={meeting.crm_notes} />
        <ProvenanceRow
          label="Calendar Desc"
          field={meeting.calendar_description}
        />
      </div>

      {/* Match evidence */}
      {meeting.match_reasons.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h3 className="mb-2 text-sm font-bold text-slate-900">
            Why These Records Were Matched
          </h3>
          <ul className="list-inside list-disc space-y-1 text-xs text-slate-600">
            {meeting.match_reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Raw source payloads */}
      <div className="space-y-2">
        <h3 className="text-sm font-bold text-slate-900">Raw Source Records</h3>
        {meeting.raw_crm && (
          <JSONBlock label={`CRM — ${meeting.raw_crm.crm_id}`} data={meeting.raw_crm} />
        )}
        {meeting.raw_calendar.map((cal) => (
          <JSONBlock
            key={cal.event_id}
            label={`Calendar — ${cal.event_id}`}
            data={cal}
          />
        ))}
      </div>
    </div>
  );
}
