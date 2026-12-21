import { useState } from "react";
import type { FieldProvenance, UnifiedMeeting } from "../api";
import ConflictCard from "./ConflictCard";
import SourceBadge from "./SourceBadge";

function fmt(value: unknown): string {
  if (Array.isArray(value)) {
    return value.length ? value.join(", ") : "—";
  }
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  return String(value);
}

function formatDate(d: string): string {
  const parts = d.split("-");
  const date = new Date(
    Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]))
  );
  return date.toLocaleDateString("en-US", {
    weekday: "short",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

const statusPill: Record<string, string> = {
  Confirmed: "bg-emerald-50 text-emerald-600",
  Completed: "bg-blue-50 text-blue-600",
  Scheduled: "bg-amber-50 text-amber-600",
  Tentative: "bg-slate-100 text-slate-500",
  Cancelled: "bg-red-50 text-red-500",
};

function SummaryItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
        {label}
      </dt>
      <dd className="mt-0.5 text-sm text-slate-700">{value || "—"}</dd>
    </div>
  );
}

function ProvenanceRow({
  label,
  field,
}: {
  label: string;
  field: FieldProvenance<unknown>;
}) {
  return (
    <div className="grid grid-cols-[120px_1fr_auto] items-start gap-3 border-b border-slate-100 py-2 last:border-b-0">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="text-sm text-slate-600">{fmt(field.value)}</div>
      <SourceBadge source={field.source} />
    </div>
  );
}

function JSONBlock({ label, data }: { label: string; data: unknown }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded border border-slate-200">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-3 py-2 text-left text-xs font-medium text-slate-500 hover:bg-slate-50"
      >
        <span>{label}</span>
        <span className="text-slate-400">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <pre className="overflow-x-auto border-t border-slate-200 bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-600">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </div>
  );
}

export default function MeetingDetail({ meeting }: { meeting: UnifiedMeeting }) {
  const [showSources, setShowSources] = useState(false);
  const status = meeting.status.value ?? "";
  const statusClass = statusPill[status] ?? "bg-slate-100 text-slate-500";
  const attendees = meeting.attendees.value ?? [];

  return (
    <div className="space-y-6">
      {/* Meeting summary */}
      <div>
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-xl font-semibold text-slate-900">
            {meeting.title.value ?? "(untitled)"}
          </h2>
          <div className="flex shrink-0 flex-col items-end gap-1.5">
            {status && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${statusClass}`}
              >
                {status}
              </span>
            )}
            <SourceBadge
              source={
                meeting.sources_present.includes("crm") &&
                meeting.sources_present.includes("calendar")
                  ? "both"
                  : meeting.sources_present[0]
              }
            />
          </div>
        </div>

        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
          <SummaryItem
            label="Date"
            value={formatDate(meeting.meeting_date.value ?? "")}
          />
          <SummaryItem
            label="Time"
            value={
              meeting.start_time.value
                ? meeting.end_time.value
                  ? `${meeting.start_time.value} – ${meeting.end_time.value}`
                  : meeting.start_time.value
                : "—"
            }
          />
          <SummaryItem label="Type" value={meeting.meeting_type.value ?? "—"} />
          <SummaryItem label="Client" value={meeting.client_name.value ?? "—"} />
          <SummaryItem
            label="Company"
            value={meeting.client_company.value ?? "—"}
          />
          <SummaryItem
            label="Relationship Owner"
            value={meeting.relationship_owner.value ?? "—"}
          />
          <SummaryItem
            label="Organizer"
            value={meeting.organizer.value ?? "—"}
          />
          <SummaryItem label="Location" value={meeting.location.value ?? "—"} />
          <SummaryItem
            label="Attendees"
            value={attendees.join(", ") || "—"}
          />
        </dl>

        {meeting.crm_notes.value && (
          <div className="mt-4 rounded-lg bg-slate-50 p-3">
            <div className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Notes
            </div>
            <p className="mt-1 text-sm text-slate-600">
              {meeting.crm_notes.value}
            </p>
          </div>
        )}
      </div>

      {/* Conflicts */}
      {meeting.has_conflicts && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-slate-700">
            Conflicts ({meeting.conflicts.length})
          </h3>
          {meeting.conflicts.map((c) => (
            <ConflictCard conflict={c} key={c.field} />
          ))}
        </div>
      )}

      {/* Source details (collapsible) */}
      <div className="rounded-lg border border-slate-200">
        <button
          type="button"
          onClick={() => setShowSources((v) => !v)}
          className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-medium text-slate-600 hover:bg-slate-50"
        >
          <span>Source details & provenance</span>
          <span className="text-slate-400">{showSources ? "▾" : "▸"}</span>
        </button>

        {showSources && (
          <div className="space-y-5 border-t border-slate-100 p-4">
            {/* Field-level provenance */}
            <div>
              <div className="mb-1 text-xs text-slate-400">
                Where each field came from
              </div>
              <ProvenanceRow label="Title" field={meeting.title} />
              <ProvenanceRow label="Date" field={meeting.meeting_date} />
              <ProvenanceRow label="Start Time" field={meeting.start_time} />
              <ProvenanceRow label="End Time" field={meeting.end_time} />
              <ProvenanceRow label="Type" field={meeting.meeting_type} />
              <ProvenanceRow label="Location" field={meeting.location} />
              <ProvenanceRow label="Status" field={meeting.status} />
              <ProvenanceRow label="Client" field={meeting.client_name} />
              <ProvenanceRow label="Company" field={meeting.client_company} />
              <ProvenanceRow
                label="Rel. Owner"
                field={meeting.relationship_owner}
              />
              <ProvenanceRow label="Organizer" field={meeting.organizer} />
              <ProvenanceRow label="Attendees" field={meeting.attendees} />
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

            {/* Duplicate note */}
            {meeting.duplicate_info && (
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs font-medium text-slate-500">
                  Duplicate source records merged
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  {meeting.duplicate_info.explanation}
                </p>
              </div>
            )}

            {/* Data hygiene warnings */}
            {meeting.data_warnings.length > 0 && (
              <div>
                <div className="mb-1 text-xs text-slate-400">
                  Data cleanups applied
                </div>
                <ul className="space-y-1">
                  {meeting.data_warnings.map((w, i) => (
                    <li key={i} className="text-xs text-slate-500">
                      <span className="font-medium text-slate-400">
                        [{w.source} · {w.record_id}]
                      </span>{" "}
                      {w.message}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Match evidence */}
            {meeting.match_reasons.length > 0 && (
              <div>
                <div className="mb-1 text-xs text-slate-400">
                  Why these records were matched
                </div>
                <ul className="list-inside list-disc space-y-1 text-xs text-slate-500">
                  {meeting.match_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Raw source payloads */}
            <div className="space-y-2">
              <div className="text-xs text-slate-400">Raw source records</div>
              {meeting.raw_crm && (
                <JSONBlock
                  label={`CRM — ${meeting.raw_crm.crm_id}`}
                  data={meeting.raw_crm}
                />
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
        )}
      </div>
    </div>
  );
}
