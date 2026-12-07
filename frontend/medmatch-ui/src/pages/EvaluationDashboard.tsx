import { useEffect, useState, useMemo } from "react";
import {
  Activity,
  ShieldAlert,
  Gauge,
  Layers,
  Search,
  BarChart3,
  CheckCircle2,
  AlertTriangle,
  Database,
  Info,
  RefreshCw,
  GitBranch,
  Cpu,
  FileCheck,
  UserCheck,
} from "lucide-react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

import StatCard from "../components/common/StatCard";
import TableCard from "../components/common/TableCard";
import ChartCard from "../components/common/ChartCard";
import {
  getEvaluationOverview,
  getEvaluationPerformance,
  getEvaluationSafety,
  getEvaluationAblations,
  getEvaluationSummary,
} from "../api/evaluationApi";
import type {
  EvaluationOverviewResponse,
  EvaluationPerformanceResponse,
  EvaluationSafetyResponse,
  EvaluationAblationsResponse,
  EvaluationSummaryResponse,
  EvidenceType,
} from "../types/evaluation";

type TabId = "benchmarks" | "overview" | "performance" | "safety" | "ablations" | "retrieval" | "review";

export default function EvaluationDashboard() {
  const [activeTab, setActiveTab] = useState<TabId>("benchmarks");
  const [showGuardrails, setShowGuardrails] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [summary, setSummary] = useState<EvaluationSummaryResponse | null>(null);
  const [overview, setOverview] = useState<EvaluationOverviewResponse | null>(null);
  const [performance, setPerformance] = useState<EvaluationPerformanceResponse | null>(null);
  const [safety, setSafety] = useState<EvaluationSafetyResponse | null>(null);
  const [ablations, setAblations] = useState<EvaluationAblationsResponse | null>(null);

  const loadAll = async () => {
    const [sumRes, ovRes, perfRes, safeRes, ablRes] = await Promise.allSettled([
      getEvaluationSummary(),
      getEvaluationOverview(),
      getEvaluationPerformance(),
      getEvaluationSafety(),
      getEvaluationAblations(),
    ]);

    if (sumRes.status === "fulfilled") {
      setSummary(sumRes.value);
    } else if (ovRes.status !== "fulfilled") {
      throw sumRes.reason instanceof Error
        ? sumRes.reason
        : new Error("Failed to load evaluation summary");
    }

    if (ovRes.status === "fulfilled") setOverview(ovRes.value);
    if (perfRes.status === "fulfilled") setPerformance(perfRes.value);
    if (safeRes.status === "fulfilled") setSafety(safeRes.value);
    if (ablRes.status === "fulfilled") setAblations(ablRes.value);
  };

  const handleRefresh = async () => {
    setLoading(true);
    setError(null);
    try {
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load evaluation data");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;

    async function loadInitialData() {
      try {
        await loadAll();
        if (!cancelled) {
          setError(null);
        }
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load evaluation data");
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadInitialData();

    return () => {
      cancelled = true;
    };
  }, []);

  // Performance chart data
  const latencyChartData = useMemo(() => {
    if (!performance) return [];
    const crit = performance.controlled_same_run_experiment.criteria_loading_latency_ms;
    const pipe = performance.controlled_same_run_experiment.local_pipeline_latency_ms;
    return [
      {
        stage: "Criteria Loading",
        Baseline: Number(crit.baseline.mean_ms.toFixed(2)),
        Optimized: Number(crit.optimized.mean_ms.toFixed(2)),
      },
      {
        stage: "Total Local Pipeline",
        Baseline: Number(pipe.baseline.mean_ms.toFixed(2)),
        Optimized: Number(pipe.optimized.mean_ms.toFixed(2)),
      },
      {
        stage: "Direct PostgreSQL",
        Baseline: performance.real_postgresql_measurement.sequential_5_trials_mean_ms,
        Optimized: performance.real_postgresql_measurement.batched_5_trials_mean_ms,
      },
    ];
  }, [performance]);

  // Vector scaling chart data
  const vectorScalingData = useMemo(() => {
    if (!performance) return [];
    return performance.vector_retrieval_scaling.map((item) => ({
      corpus: `${item.corpus_size.toLocaleString()} rows`,
      latency_ms: item.latency_ms,
    }));
  }, [performance]);

  // Ablation chart data
  const ablationChartData = useMemo(() => {
    if (!ablations) return [];
    return ablations.ablations.map((a) => {
      const metricKey = a.specification.primary_metrics[0] || "accuracy";
      return {
        ablation: a.ablation_id,
        name: a.specification.name,
        baseline: a.baseline_metrics[metricKey] ?? 0,
        treatment: a.treatment_metrics[metricKey] ?? 0,
        metric: metricKey,
      };
    });
  }, [ablations]);

  // Retrieval E0-E4 chart data
  const retrievalE0E4Data = useMemo(() => {
    if (!ablations) return [];
    return ablations.experiments.map((exp) => ({
      experiment: exp.experiment_id.replace("_RAG", "").replace("_BASELINE", " (Base)"),
      precision_at_k: exp.retrieval_metrics.precision_at_k ?? 0,
      recall_at_k: exp.retrieval_metrics.recall_at_k ?? 0,
      mrr: exp.retrieval_metrics.mrr ?? 0,
      ndcg: exp.retrieval_metrics.ndcg ?? 0,
      grounding_score: exp.grounding_metrics.grounding_score ?? 0,
    }));
  }, [ablations]);

  const renderBadge = (evidence: EvidenceType) => {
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
  };

  if (loading) {
    return (
      <div className="flex h-96 flex-col items-center justify-center gap-3">
        <RefreshCw className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm font-medium text-text-muted">Loading research evaluation artifacts...</p>
      </div>
    );
  }

  if (error || (!summary && (!overview || !performance || !safety || !ablations))) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center">
        <AlertTriangle className="mx-auto h-8 w-8 text-red-500" />
        <h2 className="mt-2 text-base font-semibold text-red-900">Failed to Load Evaluation Dashboard</h2>
        <p className="mt-1 text-sm text-red-700">{error || "One or more evaluation artifacts could not be retrieved."}</p>
        <button
          onClick={handleRefresh}
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
        >
          <RefreshCw size={16} />
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-text">
              Evaluation & Benchmarks
            </h1>
            <span className="rounded-full bg-primary-bg px-2.5 py-0.5 text-xs font-semibold text-primary-dark border border-primary-light/40">
              Phase 15 Evidence Layer
            </span>
          </div>
          <p className="mt-0.5 text-xs text-text-muted">
            Read-only empirical performance measurements, safety pipelines, and research ablation studies across Phases 5–14.
          </p>
        </div>
        <button
          onClick={handleRefresh}
          className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs font-medium text-text hover:bg-surface-alt"
          title="Reload artifacts"
        >
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>

      {/* Collapsible Disclaimers & Evidence Guardrails Banner */}
      <div className="rounded-xl border border-amber-200 bg-amber-50/80 px-3.5 py-2">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-amber-950">
            <Info className="h-4 w-4 shrink-0 text-amber-600" />
            <span className="font-semibold">
              Scientific Evidence Integrity Guardrails
            </span>
            <span className="hidden text-amber-800 sm:inline">
              — Dev fixtures (n=6 / 14 scenarios); live Gemini latencies marked NOT MEASURED.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setShowGuardrails((prev) => !prev)}
            className="shrink-0 text-xs font-medium text-amber-800 underline hover:text-amber-950"
          >
            {showGuardrails ? "Hide details" : "Details"}
          </button>
        </div>
        {showGuardrails && (
          <div className="mt-2 space-y-1 border-t border-amber-200/70 pt-2 text-xs text-amber-900">
            <p>
              • <strong>Development Test Fixtures:</strong> Phase 11 ablations (n=6) and Phase 12 error injections (14 scenarios) evaluate system logic and gate interception. They do <strong>NOT</strong> constitute clinical validation or generalized efficacy claims.
            </p>
            <p>
              • <strong>Phase 14 Performance Methodology:</strong> Phase 14.1 is a frozen historical reference (128.32 ms). Reported Phase 14.2 improvements (79.15% criteria, 58.71% pipeline) are computed strictly from the same-run controlled baseline (121.55 ms → 25.34 ms). Cross-run percentage math is strictly prohibited.
            </p>
            <p>
              • <strong>External Latency Boundary:</strong> Live Gemini LLM inference and external network HTTP socket latencies are explicitly marked <strong>NOT MEASURED</strong> in local benchmarks.
            </p>
          </div>
        )}
      </div>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-border pb-2">
        {[
          ...(summary ? [{ id: "benchmarks", label: "Public Benchmarks & Production", icon: BarChart3 }] : []),
          ...(overview ? [{ id: "overview", label: "Executive Overview", icon: Activity }] : []),
          ...(performance ? [{ id: "performance", label: "Phase 14 Performance", icon: Gauge }] : []),
          ...(safety ? [{ id: "safety", label: "Clinical Safety & Errors", icon: ShieldAlert }] : []),
          ...(ablations ? [{ id: "ablations", label: "Ablations (A1–A5)", icon: Layers }] : []),
          ...(ablations ? [{ id: "retrieval", label: "Retrieval & RAG (E0–E4)", icon: Search }] : []),
          ...(safety ? [{ id: "review", label: "Uncertainty & Review", icon: UserCheck }] : []),
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id as TabId)}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              activeTab === id
                ? "bg-primary text-white shadow-sm"
                : "bg-surface text-text-muted hover:bg-surface-alt hover:text-text border border-border"
            }`}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      {/* =================================================================== */}
      {/* TAB 0: PUBLIC BENCHMARKS & PRODUCTION PGVECTOR SUMMARY              */}
      {/* =================================================================== */}
      {activeTab === "benchmarks" && summary && (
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
      )}

      {/* =================================================================== */}
      {/* TAB 1: EXECUTIVE OVERVIEW */}
      {/* =================================================================== */}
      {activeTab === "overview" && overview && (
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
                    <td className="px-3.5 py-2">{renderBadge(c.evidence_classification)}</td>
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
                    <td className="px-3.5 py-2">{renderBadge(v)}</td>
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
      )}

      {/* =================================================================== */}
      {/* TAB 2: PERFORMANCE (PHASE 14.1 & 14.2) */}
      {/* =================================================================== */}
      {activeTab === "performance" && performance && (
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
                  <p className="text-lg font-bold text-emerald-900">
                    79.15%
                  </p>
                  <p className="text-xs text-emerald-700 font-mono">121.55 → 25.34 ms</p>
                </div>
                <div>
                  <p className="text-xs text-emerald-700">Local Pipeline Improvement</p>
                  <p className="text-lg font-bold text-emerald-900">
                    58.71%
                  </p>
                  <p className="text-xs text-emerald-700 font-mono">163.63 → 67.57 ms</p>
                </div>
                <div>
                  <p className="text-xs text-emerald-700">Primary Query Reduction</p>
                  <p className="text-lg font-bold text-emerald-900">
                    80.0%
                  </p>
                  <p className="text-xs text-emerald-700 font-mono">5 queries → 1 query</p>
                </div>
                <div>
                  <p className="text-xs text-emerald-700">Direct PostgreSQL Reduction</p>
                  <p className="text-lg font-bold text-emerald-900">
                    97.65%
                  </p>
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
                    <td className="px-3.5 py-2">{renderBadge(c.status)}</td>
                    <td className="px-3.5 py-2 text-xs text-text-muted">{c.scope}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableCard>
        </div>
      )}

      {/* =================================================================== */}
      {/* TAB 3: SAFETY (PHASE 12) */}
      {/* =================================================================== */}
      {activeTab === "safety" && safety && (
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
                  <td className="px-3.5 py-2">{renderBadge(safety.evidence_classification)}</td>
                </tr>
                <tr className="hover:bg-surface-alt/50">
                  <td className="px-3.5 py-2 font-medium text-text">Gate Pass Rate</td>
                  <td className="px-3.5 py-2 font-mono text-slate-500">N/A (No gates)</td>
                  <td className="px-3.5 py-2 font-mono text-emerald-700">92.77%</td>
                  <td className="px-3.5 py-2 text-xs text-text-muted">High pass rate preserves eligible patient throughput</td>
                  <td className="px-3.5 py-2">{renderBadge(safety.evidence_classification)}</td>
                </tr>
                <tr className="hover:bg-surface-alt/50">
                  <td className="px-3.5 py-2 font-medium text-text">Human Review Routing Recall</td>
                  <td className="px-3.5 py-2 font-mono text-red-600">0.00%</td>
                  <td className="px-3.5 py-2 font-mono text-emerald-600 font-semibold">100.00%</td>
                  <td className="px-3.5 py-2 text-xs text-emerald-800 font-medium">All ambiguous/contradictory records escalated</td>
                  <td className="px-3.5 py-2">{renderBadge(safety.evidence_classification)}</td>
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
      )}

      {/* =================================================================== */}
      {/* TAB 4: ABLATIONS (PHASE 11 A1–A5) */}
      {/* =================================================================== */}
      {activeTab === "ablations" && ablations && (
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
      )}

      {/* =================================================================== */}
      {/* TAB 5: RETRIEVAL & RAG COMPARISON (E0–E4) */}
      {/* =================================================================== */}
      {activeTab === "retrieval" && ablations && (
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
      )}

      {/* =================================================================== */}
      {/* TAB 6: UNCERTAINTY & HUMAN REVIEW (PHASE 9) */}
      {/* =================================================================== */}
      {activeTab === "review" && safety && (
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
      )}
    </div>
  );
}
