import type { SourceType } from "../api";

const sourceStyles: Record<SourceType, string> = {
  crm: "bg-blue-50 text-blue-500",
  calendar: "bg-emerald-50 text-emerald-500",
  both: "bg-slate-100 text-slate-400",
  reconciled: "bg-slate-50 text-slate-300",
  none: "text-slate-300",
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
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium leading-4 ${sourceStyles[source]}`}
    >
      {sourceLabels[source]}
    </span>
  );
}
