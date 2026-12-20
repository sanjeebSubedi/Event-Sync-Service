import type { ConflictDetail } from "../api";

const severityStyles: Record<ConflictDetail["severity"], string> = {
  high: "border-red-300 bg-red-50",
  medium: "border-amber-300 bg-amber-50",
  low: "border-slate-300 bg-slate-50",
};

const severityBadge: Record<ConflictDetail["severity"], string> = {
  high: "bg-red-600",
  medium: "bg-amber-500",
  low: "bg-slate-500",
};

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") {
    return "— (null)";
  }
  if (Array.isArray(value)) {
    return value.length ? value.join(", ") : "[] (empty)";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

export default function ConflictCard({ conflict }: { conflict: ConflictDetail }) {
  return (
    <div
      className={`rounded-lg border p-4 ${severityStyles[conflict.severity]}`}
    >
      <div className="mb-2 flex items-center gap-2">
        <span
          className={`rounded px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white ${severityBadge[conflict.severity]}`}
        >
          {conflict.severity}
        </span>
        <h4 className="text-sm font-semibold text-slate-900">{conflict.label}</h4>
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        <div className="rounded border border-blue-200 bg-white p-2">
          <div className="text-[11px] font-semibold uppercase text-blue-600">
            CRM
          </div>
          <div className="text-sm text-slate-800">
            {formatValue(conflict.crm_value)}
          </div>
        </div>
        <div className="rounded border border-emerald-200 bg-white p-2">
          <div className="text-[11px] font-semibold uppercase text-emerald-600">
            Calendar
          </div>
          <div className="text-sm text-slate-800">
            {formatValue(conflict.calendar_value)}
          </div>
        </div>
      </div>

      <div className="mt-2 rounded border border-slate-200 bg-white p-2">
        <div className="text-[11px] font-semibold uppercase text-slate-500">
          Selected default ({conflict.selected_source})
        </div>
        <div className="text-sm font-medium text-slate-900">
          {formatValue(conflict.selected_value)}
        </div>
      </div>

      <p className="mt-2 text-xs leading-relaxed text-slate-600">
        {conflict.reason}
      </p>
    </div>
  );
}
