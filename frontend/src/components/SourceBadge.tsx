import type { SourceType } from "../api";

const sourceStyles: Record<SourceType, string> = {
  crm: "bg-blue-100 text-blue-800 border-blue-300",
  calendar: "bg-emerald-100 text-emerald-800 border-emerald-300",
  both: "bg-purple-100 text-purple-800 border-purple-300",
  reconciled: "bg-amber-100 text-amber-800 border-amber-300",
  none: "bg-slate-100 text-slate-500 border-slate-300",
};

const sourceLabels: Record<SourceType, string> = {
  crm: "CRM",
  calendar: "Calendar",
  both: "Both",
  reconciled: "Reconciled",
  none: "—",
};

export default function SourceBadge({ source }: { source: SourceType }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold leading-4 ${sourceStyles[source]}`}
    >
      {sourceLabels[source]}
    </span>
  );
}
