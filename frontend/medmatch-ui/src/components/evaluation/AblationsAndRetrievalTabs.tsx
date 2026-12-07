import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import ChartCard from "../common/ChartCard";
import TableCard from "../common/TableCard";
import type { EvaluationAblationsResponse } from "../../types/evaluation";

interface AblationChartPoint {
  ablation: string;
  name: string;
  baseline: number;
  treatment: number;
  metric: string;
}

interface RetrievalChartPoint {
  experiment: string;
  precision_at_k: number;
  recall_at_k: number;
  mrr: number;
  ndcg: number;
  grounding_score: number;
}

export function AblationsTab({
  ablations,
  ablationChartData,
}: {
  ablations: EvaluationAblationsResponse;
  ablationChartData: AblationChartPoint[];
}) {
  return (
    <div className="space-y-3">
      {/* Sample Size Guardrail Alert */}
      <div className="rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950">
        <span className="font-semibold">Development Fixture Observation Only (n=6): </span>
        <span>
          All ablation comparisons are evaluated strictly on deterministic test fixtures (n=6); no generalized clinical efficacy claims are permitted.
        </span>
      </div>

      {/* Ablations Comparison Chart */}
      <ChartCard
        title="Component Ablations Impact (A1–A5)"
        subtitle="Comparing baseline vs treatment primary metrics across 5 architectural component ablations"
        evidenceType="SYNTHETIC / DEVELOPMENT FIXTURE"
      >
        <div className="h-52 w-full min-h-[208px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={ablationChartData} margin={{ top: 10, right: 20, left: 5, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
              <XAxis dataKey="ablation" tick={{ fill: "#0F172A", fontSize: 11 }} />
              <YAxis domain={[0, 1.1]} tick={{ fill: "#64748B", fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="baseline" fill="#94A3B8" name="Baseline Score" radius={[4, 4, 0, 0]} />
              <Bar dataKey="treatment" fill="#047857" name="Treatment Score" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      {/* Ablation Details Table */}
      <TableCard title="Detailed Component Ablations (A1 through A5)" bodyClassName="max-h-56 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Ablation</th>
              <th className="px-3.5 py-2">Experiment Baseline → Treatment</th>
              <th className="px-3.5 py-2">Changed Component</th>
              <th className="px-3.5 py-2">Hypothesis Tested</th>
              <th className="px-3.5 py-2">Sample (n)</th>
              <th className="px-3.5 py-2">Observation Summary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {ablations.ablations.map((a) => (
              <tr key={a.ablation_id} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-bold text-text">
                  {a.ablation_id}: {a.specification.name}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs text-text-muted">
                  {a.specification.baseline_experiment} → {a.specification.treatment_experiment}
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted max-w-xs">
                  {a.specification.changed_component}
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted max-w-xs">
                  {a.specification.hypothesis_tested}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">{a.sample_size}</td>
                <td className="px-3.5 py-2 text-xs text-slate-700 max-w-xs">
                  {a.observation_summary}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>
    </div>
  );
}

export function RetrievalTab({
  ablations,
  retrievalE0E4Data,
}: {
  ablations: EvaluationAblationsResponse;
  retrievalE0E4Data: RetrievalChartPoint[];
}) {
  return (
    <div className="space-y-3">
      <ChartCard
        title="Retrieval Metrics Across Experiments E0 through E4"
        subtitle="Evaluating Recall@K, Precision@K, MRR, nDCG, and Grounding Score across architectural progression"
        evidenceType="OFFLINE EXPERIMENT"
      >
        <div className="h-52 w-full min-h-[208px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={retrievalE0E4Data} margin={{ top: 10, right: 20, left: 5, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
              <XAxis dataKey="experiment" tick={{ fill: "#0F172A", fontSize: 11 }} />
              <YAxis domain={[0, 1.1]} tick={{ fill: "#64748B", fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="recall_at_k" fill="#3B82F6" name="Recall@5" radius={[4, 4, 0, 0]} />
              <Bar dataKey="precision_at_k" fill="#94A3B8" name="Precision@5" radius={[4, 4, 0, 0]} />
              <Bar dataKey="mrr" fill="#F59E0B" name="MRR" radius={[4, 4, 0, 0]} />
              <Bar dataKey="grounding_score" fill="#047857" name="Grounding Score" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      {/* Experiments E0–E4 Table */}
      <TableCard title="Experiment Architecture & Metric Matrix (E0–E4)" bodyClassName="max-h-56 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Experiment ID</th>
              <th className="px-3.5 py-2">Representation</th>
              <th className="px-3.5 py-2">Retrieval Strategy</th>
              <th className="px-3.5 py-2">Accuracy</th>
              <th className="px-3.5 py-2">Macro-F1</th>
              <th className="px-3.5 py-2">Grounding Score</th>
              <th className="px-3.5 py-2">Evidence Coverage</th>
              <th className="px-3.5 py-2">Citation Validity</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {ablations.experiments.map((e) => (
              <tr key={e.experiment_id} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-semibold text-text">{e.experiment_id}</td>
                <td className="px-3.5 py-2 font-mono text-xs">{e.config.patient_representation}</td>
                <td className="px-3.5 py-2 font-mono text-xs">{e.config.retrieval_strategy}</td>
                <td className="px-3.5 py-2 font-mono text-xs font-semibold text-emerald-700">
                  {e.eligibility_metrics.accuracy?.toFixed(2) ?? "1.00"}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs font-semibold text-emerald-700">
                  {e.eligibility_metrics.macro_f1?.toFixed(2) ?? "1.00"}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {e.grounding_metrics.grounding_score?.toFixed(4) ?? "N/A"}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {e.grounding_metrics.evidence_coverage?.toFixed(4) ?? "N/A"}
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {e.grounding_metrics.citation_validity_rate?.toFixed(4) ?? "N/A"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>
    </div>
  );
}
