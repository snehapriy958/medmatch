import { Cpu, GitBranch } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import ChartCard from "../common/ChartCard";
import TableCard from "../common/TableCard";
import { EvidenceBadge } from "./EvidenceBadge";
import type { EvaluationPerformanceResponse } from "../../types/evaluation";

interface LatencyPoint {
  stage: string;
  Baseline: number;
  Optimized: number;
}

interface VectorScalingPoint {
  corpus: string;
  latency_ms: number;
}

interface PerformanceTabProps {
  performance: EvaluationPerformanceResponse;
  latencyChartData: LatencyPoint[];
  vectorScalingData: VectorScalingPoint[];
}

export function PerformanceTab({
  performance,
  latencyChartData,
  vectorScalingData,
}: PerformanceTabProps) {
  return (
    <div className="space-y-3">
      {/* Headline Methodology Callout */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {/* Frozen Phase 14.1 Reference */}
        <div className="rounded-xl border border-slate-300 bg-slate-50/70 p-3.5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-700">
              <GitBranch size={16} /> Frozen Reference (Phase 14.1)
            </span>
            <span className="font-mono text-xs text-slate-600 bg-slate-200/80 px-2 py-0.5 rounded">
              commit: {performance.frozen_phase14_1_reference.commit}
            </span>
          </div>
          <p className="mt-1.5 text-xs text-slate-600">
            {performance.frozen_phase14_1_reference.note}
          </p>
          <div className="mt-2.5 grid grid-cols-2 gap-2 border-t border-slate-200 pt-2.5 text-center">
            <div>
              <p className="text-xs text-slate-500">Criteria Loading Mean</p>
              <p className="text-lg font-bold text-slate-800">
                {performance.frozen_phase14_1_reference.criteria_loading_mean_ms} ms
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Local Pipeline Mean</p>
              <p className="text-lg font-bold text-slate-800">
                {performance.frozen_phase14_1_reference.local_pipeline_mean_ms} ms
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Sequential Queries</p>
              <p className="text-lg font-bold text-slate-800">
                {performance.frozen_phase14_1_reference.criteria_loading_queries} queries
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Live Gemini / HTTP</p>
              <p className="text-xs font-semibold text-slate-500 mt-1">
                NOT MEASURED
              </p>
            </div>
          </div>
        </div>

        {/* Controlled Same-Run Experiment (Phase 14.2) */}
        <div className="rounded-xl border border-emerald-300 bg-emerald-50/70 p-3.5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-800">
              <Cpu size={16} /> Same-Run Controlled Experiment (Phase 14.2)
            </span>
            <span className="inline-flex items-center rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800 border border-emerald-300">
              OPTIMIZATION ACCEPTED
            </span>
          </div>
          <p className="mt-1.5 text-xs text-emerald-900">
            {performance.controlled_same_run_experiment.variance_explanation}
          </p>
          <div className="mt-2.5 grid grid-cols-2 gap-2 border-t border-emerald-200 pt-2.5 text-center">
            <div>
              <p className="text-xs text-emerald-700">Criteria Loading Improvement</p>
              <p className="text-lg font-bold text-emerald-900">79.15%</p>
              <p className="text-xs text-emerald-700 font-mono">121.55 → 25.34 ms</p>
            </div>
            <div>
              <p className="text-xs text-emerald-700">Local Pipeline Improvement</p>
              <p className="text-lg font-bold text-emerald-900">58.71%</p>
              <p className="text-xs text-emerald-700 font-mono">163.63 → 67.57 ms</p>
            </div>
            <div>
              <p className="text-xs text-emerald-700">Primary Query Reduction</p>
              <p className="text-lg font-bold text-emerald-900">80.0%</p>
              <p className="text-xs text-emerald-700 font-mono">5 queries → 1 query</p>
            </div>
            <div>
              <p className="text-xs text-emerald-700">Direct PostgreSQL Reduction</p>
              <p className="text-lg font-bold text-emerald-900">97.65%</p>
              <p className="text-xs text-emerald-700 font-mono">118.51 → 2.79 ms</p>
            </div>
          </div>
        </div>
      </div>

      {/* Secondary ORM Selectin Loading Insight */}
      <div className="rounded-xl border border-blue-200 bg-blue-50/60 px-3.5 py-2.5 text-xs text-blue-900">
        <span className="font-semibold text-blue-950">Secondary ORM Relationship Loading Insight: </span>
        <span>{performance.controlled_same_run_experiment.secondary_orm_observation}</span>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        {/* Latency Comparison Chart */}
        <ChartCard
          title="Controlled Same-Run Execution Latency (ms)"
          subtitle="Fresh sequential baseline vs batched execution"
          evidenceType="MEASURED"
        >
          <div className="h-52 w-full min-h-[208px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={latencyChartData} margin={{ top: 10, right: 20, left: 5, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="stage" tick={{ fill: "#0F172A", fontSize: 11 }} />
                <YAxis unit=" ms" tick={{ fill: "#64748B", fontSize: 11 }} />
                <Tooltip formatter={(value) => [`${value} ms`]} />
                <Legend />
                <Bar dataKey="Baseline" fill="#94A3B8" radius={[4, 4, 0, 0]} name="Baseline (Sequential)" />
                <Bar dataKey="Optimized" fill="#047857" radius={[4, 4, 0, 0]} name="Optimized (Batched)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        {/* Vector Retrieval Scaling Chart */}
        <ChartCard
          title="Unindexed pgvector Cosine Scan Latency"
          subtitle="Scan time across 100 to 50,000 rows"
          evidenceType="MEASURED"
        >
          <div className="h-52 w-full min-h-[208px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={vectorScalingData} margin={{ top: 10, right: 20, left: 5, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="corpus" tick={{ fill: "#0F172A", fontSize: 11 }} />
                <YAxis unit=" ms" tick={{ fill: "#64748B", fontSize: 11 }} />
                <Tooltip formatter={(value) => [`${value} ms`, "Scan Latency"]} />
                <Line
                  type="monotone"
                  dataKey="latency_ms"
                  stroke="#047857"
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: "#047857" }}
                  activeDot={{ r: 6 }}
                  name="Mean Scan Latency"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Benchmark Completeness Matrix */}
      <TableCard title="Empirical Benchmark Completeness & Qualification Matrix" bodyClassName="max-h-56 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Benchmark Dimension</th>
              <th className="px-3.5 py-2">Status</th>
              <th className="px-3.5 py-2">Tested / Documented Scope</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {performance.completeness_matrix.map((c, i) => (
              <tr key={i} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-medium text-text">{c.benchmark}</td>
                <td className="px-3.5 py-2">
                  <EvidenceBadge evidence={c.status} />
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted">{c.scope}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>
    </div>
  );
}
