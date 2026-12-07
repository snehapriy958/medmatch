import type { EvidenceType } from "../../types/evaluation";

export function EvidenceBadge({ evidence }: { evidence: EvidenceType }) {
  switch (evidence) {
    case "MEASURED":
      return (
        <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 border border-emerald-200">
          MEASURED
        </span>
      );
    case "OFFLINE EXPERIMENT":
      return (
        <span className="inline-flex items-center rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700 border border-blue-200">
          OFFLINE EXPERIMENT
        </span>
      );
    case "SYNTHETIC / DEVELOPMENT FIXTURE":
      return (
        <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-700 border border-amber-200">
          SYNTHETIC / DEV FIXTURE
        </span>
      );
    case "CONFIGURATION RISK ONLY":
      return (
        <span className="inline-flex items-center rounded-full bg-purple-50 px-2.5 py-0.5 text-xs font-semibold text-purple-700 border border-purple-200">
          CONFIG RISK ONLY
        </span>
      );
    case "NOT MEASURED":
      return (
        <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-600 border border-slate-300">
          NOT MEASURED
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center rounded-full bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-600 border border-slate-200">
          {evidence}
        </span>
      );
  }
}
