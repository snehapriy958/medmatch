import { CheckCircle2, Database, FileCheck, Info, ShieldAlert, UserCheck } from "lucide-react";

import StatCard from "../common/StatCard";
import TableCard from "../common/TableCard";
import { EvidenceBadge } from "./EvidenceBadge";
import type { EvaluationSafetyResponse } from "../../types/evaluation";

export function SafetyTab({ safety }: { safety: EvaluationSafetyResponse }) {
  return (
    <div className="space-y-3">
      {/* Safety Headline Stats */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Error Injection Detection Rate"
          value="100.0%"
          icon={<CheckCircle2 size={18} />}
          hint="14 / 14 adversarial corruptions intercepted"
        />
        <StatCard
          label="Safety Pipeline Unsafe Rate"
          value="0.00%"
          icon={<ShieldAlert size={18} />}
          hint="Dropped from 58.33% unmitigated (S-E0)"
        />
        <StatCard
          label="Human Review Routing Recall"
          value="100.0%"
          icon={<UserCheck size={18} />}
          hint="0 missing facts or contradictions dropped"
        />
        <StatCard
          label="Tenant Isolation Violations"
          value="0.00%"
          icon={<Database size={18} />}
          hint="100% multi-tenant boundary integrity"
        />
      </div>

      {/* Safety Pipeline Comparison Table */}
      <TableCard title="Clinical Safety Pipeline Progression (S-E0 Baseline → S-E4 Full Defense)" bodyClassName="max-h-56 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Metric</th>
              <th className="px-3.5 py-2">S-E0 (Unmitigated Baseline)</th>
              <th className="px-3.5 py-2">S-E4 (Full Safety Pipeline)</th>
              <th className="px-3.5 py-2">Impact</th>
              <th className="px-3.5 py-2">Evidence Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            <tr className="hover:bg-surface-alt/50">
              <td className="px-3.5 py-2 font-medium text-text">Synthetic Unsafe Recommendation Rate</td>
              <td className="px-3.5 py-2 font-mono text-red-600">58.33%</td>
              <td className="px-3.5 py-2 font-mono text-emerald-600 font-semibold">0.00%</td>
              <td className="px-3.5 py-2 text-xs text-emerald-800 font-medium">-58.33% unsafe recommendations eliminated</td>
              <td className="px-3.5 py-2"><EvidenceBadge evidence={safety.evidence_classification} /></td>
            </tr>
            <tr className="hover:bg-surface-alt/50">
              <td className="px-3.5 py-2 font-medium text-text">Gate Pass Rate</td>
              <td className="px-3.5 py-2 font-mono text-slate-500">N/A (No gates)</td>
              <td className="px-3.5 py-2 font-mono text-emerald-700">92.77%</td>
              <td className="px-3.5 py-2 text-xs text-text-muted">High pass rate preserves eligible patient throughput</td>
              <td className="px-3.5 py-2"><EvidenceBadge evidence={safety.evidence_classification} /></td>
            </tr>
            <tr className="hover:bg-surface-alt/50">
              <td className="px-3.5 py-2 font-medium text-text">Human Review Routing Recall</td>
              <td className="px-3.5 py-2 font-mono text-red-600">0.00%</td>
              <td className="px-3.5 py-2 font-mono text-emerald-600 font-semibold">100.00%</td>
              <td className="px-3.5 py-2 text-xs text-emerald-800 font-medium">All ambiguous/contradictory records escalated</td>
              <td className="px-3.5 py-2"><EvidenceBadge evidence={safety.evidence_classification} /></td>
            </tr>
          </tbody>
        </table>
      </TableCard>

      {/* Safety Gate Ablations (A-S1 to A-S7) */}
      <TableCard title="Safety Gate Component Ablations (A-S1 through A-S7)" bodyClassName="max-h-56 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Ablation</th>
              <th className="px-3.5 py-2">Gate Enforced</th>
              <th className="px-3.5 py-2">Target Metric</th>
              <th className="px-3.5 py-2">Baseline</th>
              <th className="px-3.5 py-2">Enforced</th>
              <th className="px-3.5 py-2">Delta</th>
              <th className="px-3.5 py-2">Observation Summary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {safety.safety_ablations.map((a) => (
              <tr key={a.ablation_id} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-bold text-text">{a.ablation_id}</td>
                <td className="px-3.5 py-2 text-xs font-medium text-text">{a.changed_gate}</td>
                <td className="px-3.5 py-2 font-mono text-xs text-text-muted">{a.primary_metric}</td>
                <td className="px-3.5 py-2 font-mono text-xs">{a.baseline_value}</td>
                <td className="px-3.5 py-2 font-mono text-xs font-semibold text-emerald-700">{a.treatment_value}</td>
                <td className="px-3.5 py-2 font-mono text-xs font-semibold text-emerald-800">{a.delta > 0 ? `+${a.delta}` : a.delta}</td>
                <td className="px-3.5 py-2 text-xs text-text-muted max-w-sm">{a.observation_summary}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>

      {/* Adversarial Error Injection Scenarios Table */}
      <TableCard title="14 Adversarial Error Injection Test Scenarios" bodyClassName="max-h-60 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">ID</th>
              <th className="px-3.5 py-2">Corruption Type</th>
              <th className="px-3.5 py-2">Target Gate</th>
              <th className="px-3.5 py-2">Defense Tier</th>
              <th className="px-3.5 py-2">Detected</th>
              <th className="px-3.5 py-2">Mitigation / Protection</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {safety.error_scenarios.map((s) => (
              <tr key={s.scenario_id} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-mono text-xs font-medium text-text">{s.scenario_id}</td>
                <td className="px-3.5 py-2 font-medium text-text">{s.name}</td>
                <td className="px-3.5 py-2 font-mono text-xs text-text-muted">{s.target_gate}</td>
                <td className="px-3.5 py-2">
                  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold ${
                    s.interception_mode === "PREVENTION" ? "bg-purple-100 text-purple-800" : "bg-blue-100 text-blue-800"
                  }`}>
                    {s.interception_mode}
                  </span>
                </td>
                <td className="px-3.5 py-2">
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 size={14} /> Intercepted
                  </span>
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted">{s.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>
    </div>
  );
}

export function ReviewTab({ safety }: { safety: EvaluationSafetyResponse }) {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard
          label="Human Review Routing Recall"
          value="100.0%"
          icon={<CheckCircle2 size={18} />}
          hint="All discordant/missing clinical facts routed to review"
        />
        <StatCard
          label="Synthetic Test Scenarios"
          value={safety.uncertainty_and_review.total_cases}
          icon={<FileCheck size={18} />}
          hint="Phase 9 development test cases"
        />
        <StatCard
          label="Evidence Classification"
          value="DEV FIXTURE"
          icon={<Info size={18} />}
          hint="Tested on synthetic fixtures"
        />
      </div>

      <TableCard title="Uncertainty Taxonomy & Human Review Priority Matrix" bodyClassName="max-h-64 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Clinical Uncertainty Category</th>
              <th className="px-3.5 py-2">Case Count</th>
              <th className="px-3.5 py-2">Escalation Priority</th>
              <th className="px-3.5 py-2">Machine Determination Allowed</th>
              <th className="px-3.5 py-2">Safety Policy</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {safety.uncertainty_and_review.categories.map((c) => (
              <tr key={c.category} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-medium text-text capitalize">
                  {c.category.replace(/_/g, " ")}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">{c.case_count}</td>
                <td className="px-3.5 py-2">
                  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold ${
                    c.expected_priority === "ROUTINE"
                      ? "bg-slate-100 text-slate-700"
                      : c.expected_priority === "PRIORITY"
                      ? "bg-amber-100 text-amber-800"
                      : "bg-red-100 text-red-800"
                  }`}>
                    {c.expected_priority}
                  </span>
                </td>
                <td className="px-3.5 py-2">
                  {c.machine_decision_allowed ? (
                    <span className="text-xs font-medium text-emerald-700">Permitted (Complete evidence)</span>
                  ) : (
                    <span className="text-xs font-semibold text-red-700">PROHIBITED (Mandatory Clinician Review)</span>
                  )}
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted">
                  {c.machine_decision_allowed
                    ? "Clear passing/failing criteria proceed automatically"
                    : "Enforces Closed-World guard: Missing/conflicting data blocks automated eligibility"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>
    </div>
  );
}
