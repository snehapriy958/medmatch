import { CheckCircle2, Database, Gauge, Info, UserCheck } from "lucide-react";

import StatCard from "../common/StatCard";
import TableCard from "../common/TableCard";
import { EvidenceBadge } from "./EvidenceBadge";
import type { EvaluationOverviewResponse } from "../../types/evaluation";

export function OverviewTab({ overview }: { overview: EvaluationOverviewResponse }) {
  return (
    <div className="space-y-3">
      {/* Executive StatCards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {overview.highlights.map((h, i) => (
          <StatCard
            key={i}
            label={h.title}
            value={`${h.value} ${h.unit ? `(${h.unit})` : ""}`}
            icon={
              h.title.includes("Safety") ? (
                <CheckCircle2 size={18} />
              ) : h.title.includes("Query") ? (
                <Database size={18} />
              ) : h.title.includes("Latency") ? (
                <Gauge size={18} />
              ) : h.title.includes("Review") ? (
                <UserCheck size={18} />
              ) : (
                <Info size={18} />
              )
            }
            hint={h.description}
          />
        ))}
      </div>

      {/* Research Coverage Matrix */}
      <TableCard
        title="Evaluation Coverage Across Project Phases"
        bodyClassName="max-h-64 overflow-auto"
        action={
          <span className="text-xs text-text-muted">
            10 Project Milestones Verified
          </span>
        }
      >
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Phase</th>
              <th className="px-3.5 py-2">Milestone / Title</th>
              <th className="px-3.5 py-2">Classification</th>
              <th className="px-3.5 py-2">Evaluation Scope</th>
              <th className="px-3.5 py-2">Key Metric / Finding</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {overview.evaluation_coverage.map((c) => (
              <tr key={c.phase_id} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-medium text-text">{c.phase_id}</td>
                <td className="px-3.5 py-2 font-semibold text-text">{c.title}</td>
                <td className="px-3.5 py-2">
                  <EvidenceBadge evidence={c.evidence_classification} />
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted max-w-xs">{c.scope}</td>
                <td className="px-3.5 py-2 text-xs font-mono text-emerald-800">{c.key_metric}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>

      {/* Evidence Classification Matrix Table */}
      <TableCard title="Strict Evidence Classification Dictionary" bodyClassName="max-h-56 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Metric / Component</th>
              <th className="px-3.5 py-2">Evidence Classification</th>
              <th className="px-3.5 py-2">Interpretation Boundary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {Object.entries(overview.evidence_classification_summary).map(([k, v]) => (
              <tr key={k} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-medium text-text">{k}</td>
                <td className="px-3.5 py-2">
                  <EvidenceBadge evidence={v} />
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted">
                  {v === "MEASURED" && "Empirically quantified under reproducible benchmark harness"}
                  {v === "NOT MEASURED" && "Deliberately excluded from offline runs to avoid unverified assertions"}
                  {v === "SYNTHETIC / DEVELOPMENT FIXTURE" && "Tested on deterministic synthetic fixtures; no generalized clinical claims"}
                  {v === "OFFLINE EXPERIMENT" && "Precomputed local research script execution"}
                  {v === "CONFIGURATION RISK ONLY" && "Derived from architectural configurations rather than empirical stress"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>
    </div>
  );
}
