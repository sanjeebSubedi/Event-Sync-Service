import type { UnifiedMeeting } from "../api";
import SourceBadge from "./SourceBadge";

function categoryLabel(m: UnifiedMeeting): string {
  switch (m.match_category) {
    case "matched_clean":
      return "Matched";
    case "conflict":
      return "Conflict";
    case "crm_only":
      return "CRM Only";
    case "calendar_only":
      return "Calendar Only";
  }
}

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
    <ul className="divide-y divide-slate-200">
      {meetings.map((m) => {
        const isSelected = m.id === selectedId;
        const category = categoryLabel(m);
        return (
          <li key={m.id}>
            <button
              type="button"
              onClick={() => onSelect(m)}
              className={`w-full px-4 py-3 text-left transition hover:bg-slate-100 ${
                isSelected ? "bg-blue-50" : "bg-white"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-slate-400">
                    {m.id}
                  </span>
                  {category === "Conflict" && (
                    <span className="rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-red-700">
                      Conflict
                    </span>
                  )}
                  {category === "Matched" && (
                    <span className="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-purple-700">
                      Matched
                    </span>
                  )}
                  {category === "CRM Only" && (
                    <span className="rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-blue-700">
                      CRM Only
                    </span>
                  )}
                  {category === "Calendar Only" && (
                    <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-emerald-700">
                      Calendar Only
                    </span>
                  )}
                  {m.has_duplicate_source_records && (
                    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-amber-700">
                      Duplicate
                    </span>
                  )}
                  {m.has_data_warnings && (
                    <span className="rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-sky-700">
                      Cleaned
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1">
                  <SourceBadge
                    source={
                      m.sources_present.includes("crm") &&
                      m.sources_present.includes("calendar")
                        ? "both"
                        : m.sources_present[0]
                    }
                  />
                </div>
              </div>

              <div className="mt-1 text-sm font-semibold text-slate-900">
                {m.title.value ?? "(untitled)"}
              </div>

              <div className="mt-0.5 text-xs text-slate-500">
                {formatDate(m.meeting_date.value ?? "")}
                {m.start_time.value ? ` · ${m.start_time.value}` : ""}
                {m.end_time.value ? `–${m.end_time.value}` : ""}
              </div>

              <div className="mt-0.5 truncate text-xs text-slate-500">
                {m.client_name.value && (
                  <span>
                    {m.client_name.value}
                    {m.client_company.value ? ` · ${m.client_company.value}` : ""}
                  </span>
                )}
                {!m.client_name.value && (m.organizer.value ?? "Internal")}
              </div>

              {m.location.value && (
                <div className="mt-0.5 truncate text-xs text-slate-400">
                  📍 {m.location.value}
                </div>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
