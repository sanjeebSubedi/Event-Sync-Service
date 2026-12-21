import type { SourceType, UnifiedMeeting } from "../api";
import SourceBadge from "./SourceBadge";

function formatDate(d: string): string {
  const parts = d.split("-");
  const date = new Date(
    Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]))
  );
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export default function MeetingList({
  meetings,
  selectedId,
  onSelect,
}: {
  meetings: UnifiedMeeting[];
  selectedId: string | null;
  onSelect: (m: UnifiedMeeting) => void;
}) {
  return (
    <ul className="divide-y divide-slate-100">
      {meetings.map((m) => {
        const isSelected = m.id === selectedId;
        const source: SourceType =
          m.sources_present.includes("crm") &&
          m.sources_present.includes("calendar")
            ? "both"
            : m.sources_present[0];

        return (
          <li key={m.id}>
            <button
              type="button"
              onClick={() => onSelect(m)}
              className={`w-full px-4 py-3 text-left transition hover:bg-slate-50 ${
                isSelected ? "bg-slate-50" : "bg-white"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium text-slate-800">
                    {m.title.value ?? "(untitled)"}
                  </div>

                  <div className="mt-1 text-xs text-slate-500">
                    {formatDate(m.meeting_date.value ?? "")}
                    {m.start_time.value ? ` · ${m.start_time.value}` : ""}
                    {m.end_time.value ? `–${m.end_time.value}` : ""}
                  </div>

                  <div className="mt-0.5 truncate text-xs text-slate-400">
                    {m.client_name.value
                      ? `${m.client_name.value}${
                          m.client_company.value
                            ? ` · ${m.client_company.value}`
                            : ""
                        }`
                      : m.organizer.value ?? "Internal"}
                  </div>

                  {m.location.value && (
                    <div className="mt-0.5 truncate text-xs text-slate-400">
                      {m.location.value}
                    </div>
                  )}
                </div>

                <div className="flex shrink-0 flex-col items-end gap-1.5">
                  {m.has_conflicts && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-medium text-red-400">
                      <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
                      Conflict
                    </span>
                  )}
                  <SourceBadge source={source} />
                </div>
              </div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
