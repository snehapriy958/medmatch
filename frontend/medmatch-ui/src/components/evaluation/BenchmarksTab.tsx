import { Cpu, Database, Search } from "lucide-react";

import StatCard from "../common/StatCard";
import TableCard from "../common/TableCard";
import type { EvaluationSummaryResponse } from "../../types/evaluation";

export function BenchmarksTab({ summary }: { summary: EvaluationSummaryResponse }) {
  return (
    <div className="space-y-3">
      {summary.available === false && summary.message && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
          <p className="font-semibold">Benchmark Artifacts Unavailable in Container</p>
          <p className="mt-1">{summary.message}</p>
        </div>
      )}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard
          label="Default Production Retrieval"
          value={summary.default_production_retrieval_mode}
          icon={<Database size={18} />}
          hint="Configured via RETRIEVAL_MODE (dense default)"
        />
        <StatCard
          label="Benchmark Retrieval Rows"
          value={String(summary.retrieval_rows.length)}
          icon={<Search size={18} />}
          hint={`Source: ${summary.source_document}`}
        />
        <StatCard
          label="Stage-2 LLM Balanced Runs"
          value={String(summary.stage2_rows.length)}
          icon={<Cpu size={18} />}
          hint="0/125 test; 1/170 incl dev (95% CI 0.10%-3.26%); T=0.60 caused 17-20 false Eligibles; ranking signal only"
        />
      </div>

      <TableCard title="Retrieval & Production PostgreSQL Summary (TREC CT 2021 / SIGIR 2016 v4)">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Dataset</th>
              <th className="px-3.5 py-2">Environment</th>
              <th className="px-3.5 py-2">Config</th>
              <th className="px-3.5 py-2">nDCG@10 (95% CI)</th>
              <th className="px-3.5 py-2">Recall@100 (95% CI)</th>
              <th className="px-3.5 py-2">Latency (p50 / p95)</th>
              <th className="px-3.5 py-2">Scope / Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {summary.retrieval_rows.map((row, idx) => (
              <tr key={`${row.dataset}-${row.config}-${idx}`} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-mono text-xs">{row.dataset}</td>
                <td className="px-3.5 py-2 text-xs text-text-muted">{row.environment}</td>
                <td className="px-3.5 py-2 font-semibold text-text text-xs">{row.config}</td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {row.ndcg_at_10.toFixed(4)} [{row.ndcg_at_10_ci.map((x) => x.toFixed(4)).join(", ")}]
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {row.recall_at_100.toFixed(4)} [{row.recall_at_100_ci.map((x) => x.toFixed(4)).join(", ")}]
                </td>
                <td className="px-3.5 py-2 font-mono text-xs text-text-muted">
                  {row.p50_ms != null && row.p95_ms != null
                    ? `${row.p50_ms.toFixed(0)}ms / ${row.p95_ms.toFixed(0)}ms`
                    : "In-memory"}
                </td>
                <td className="px-3.5 py-2 text-xs text-text-muted">{row.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>

      <TableCard title="Stage-2 Isolated LLM Verdict & Abstention Summary">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-surface-alt text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-3.5 py-2">Run</th>
              <th className="px-3.5 py-2">Balance</th>
              <th className="px-3.5 py-2">Accuracy (95% CI)</th>
              <th className="px-3.5 py-2">Macro-F1 (95% CI)</th>
              <th className="px-3.5 py-2">Abstention Rate</th>
              <th className="px-3.5 py-2">FP Elig / NotElig</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {summary.stage2_rows.map((row) => (
              <tr key={row.dataset} className="hover:bg-surface-alt/50">
                <td className="px-3.5 py-2 font-semibold text-text text-xs">{row.run_label}</td>
                <td className="px-3.5 py-2 text-xs text-text-muted">{row.class_balance}</td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {row.accuracy.toFixed(4)} [{row.accuracy_ci.map((x) => x.toFixed(4)).join(", ")}]
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {row.macro_f1.toFixed(4)} [{row.macro_f1_ci.map((x) => x.toFixed(4)).join(", ")}]
                </td>
                <td className="px-3.5 py-2 font-mono text-xs">
                  {(row.abstention_rate * 100).toFixed(1)}% ({row.abstention_breakdown})
                </td>
                <td className="px-3.5 py-2 font-mono text-xs text-emerald-700">
                  {row.false_positive_eligible_on_not_eligible}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableCard>

      <div className="rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-950 space-y-1">
        <p className="font-semibold">Methodological Caveats</p>
        {summary.caveats.map((c, idx) => (
          <p key={idx}>• {c}</p>
        ))}
      </div>
    </div>
  );
}
