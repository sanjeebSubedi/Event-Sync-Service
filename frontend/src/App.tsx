import { useEffect, useMemo, useState } from "react";
import {
  fetchMeetings,
  type CategoryFilter,
  type MeetingsListResponse,
  type UnifiedMeeting,
} from "./api";
import MeetingList from "./components/MeetingList";
import MeetingDetail from "./components/MeetingDetail";

const CATEGORY_TABS: { key: CategoryFilter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "matched_clean", label: "Matched Clean" },
  { key: "conflict", label: "Conflicts" },
  { key: "crm_only", label: "CRM Only" },
  { key: "calendar_only", label: "Calendar Only" },
  { key: "duplicates", label: "Duplicates" },
  { key: "warnings", label: "Data Warnings" },
];

export default function App() {
  const [data, setData] = useState<MeetingsListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState<CategoryFilter>("all");
  const [owner, setOwner] = useState("all");
  const [status, setStatus] = useState("all");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<UnifiedMeeting | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchMeetings({ category, owner, status, search })
      .then((resp) => {
        if (cancelled) return;
        setData(resp);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [category, owner, status, search]);

  const meetings = useMemo(() => data?.meetings ?? [], [data]);

  useEffect(() => {
    if (!selected && meetings.length > 0) {
      setSelected(meetings[0]);
    } else if (selected && !meetings.some((m) => m.id === selected.id)) {
      setSelected(meetings[0] ?? null);
    }
  }, [meetings, selected]);

  const summary = data?.summary;
  const counts: { key: CategoryFilter; count: number }[] = useMemo(() => {
    const s = summary;
    if (!s) return [];
    return [
      { key: "all", count: s.total_unified_meetings },
      { key: "matched_clean", count: s.matched_clean_count },
      { key: "conflict", count: s.conflict_count },
      { key: "crm_only", count: s.crm_only_count },
      { key: "calendar_only", count: s.calendar_only_count },
      { key: "duplicates", count: s.intra_source_duplicates_count },
      { key: "warnings", count: s.meetings_with_warnings_count },
    ];
  }, [summary]);

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-xl font-bold text-slate-900">
                Event Sync Service
              </h1>
              <p className="text-sm text-slate-500">
                Reconciled client meetings from CRM & Calendar sources
              </p>
            </div>
            {summary && (
              <div className="hidden text-right text-xs text-slate-500 sm:block">
                <div>
                  {summary.total_unified_meetings} unified meetings from{" "}
                  {summary.total_raw_crm_records} CRM +{" "}
                  {summary.total_raw_calendar_records} Calendar records
                </div>
                <div>
                  {summary.conflict_count} conflicts ·{" "}
                  {summary.intra_source_duplicates_count} duplicate merged ·{" "}
                  {summary.total_warnings_count} data cleanups
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6">
        {/* Filters */}
        <div className="mb-4 flex flex-wrap items-center gap-2">
          {CATEGORY_TABS.map((tab) => {
            const count = counts.find((c) => c.key === tab.key)?.count;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setCategory(tab.key)}
                className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                  category === tab.key
                    ? "bg-slate-900 text-white"
                    : "bg-white text-slate-600 border border-slate-300 hover:bg-slate-100"
                }`}
              >
                {tab.label}
                {count !== undefined && (
                  <span
                    className={`ml-1.5 rounded-full px-1.5 py-0.5 text-[10px] ${
                      category === tab.key
                        ? "bg-white/20"
                        : "bg-slate-100 text-slate-500"
                    }`}
                  >
                    {count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="mb-6 flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-1 text-xs font-semibold text-slate-500">
            Owner
            <select
              value={owner}
              onChange={(e) => setOwner(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="all">All</option>
              <option value="Sarah Chen">Sarah Chen</option>
              <option value="James Wu">James Wu</option>
              <option value="Priya Sharma">Priya Sharma</option>
            </select>
          </label>

          <label className="flex items-center gap-1 text-xs font-semibold text-slate-500">
            Status
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="all">All</option>
              <option value="Confirmed">Confirmed</option>
              <option value="Completed">Completed</option>
              <option value="Scheduled">Scheduled</option>
              <option value="Tentative">Tentative</option>
              <option value="Cancelled">Cancelled</option>
            </select>
          </label>

          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search meetings…"
            className="min-w-[200px] flex-1 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs"
          />
        </div>

        {error && (
          <div className="mb-4 rounded border border-red-300 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading && !data ? (
          <div className="py-16 text-center text-sm text-slate-500">
            Loading reconciled meetings…
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[380px_1fr]">
            <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
              <div className="border-b border-slate-200 px-4 py-2 text-xs font-semibold text-slate-500">
                {data?.total_filtered ?? 0} meetings
              </div>
              <div className="max-h-[70vh] overflow-y-auto">
                <MeetingList
                  meetings={meetings}
                  selectedId={selected?.id ?? null}
                  onSelect={setSelected}
                />
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
              {selected ? (
                <MeetingDetail meeting={selected} />
              ) : (
                <div className="py-16 text-center text-sm text-slate-500">
                  Select a meeting to view provenance and conflicts.
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
