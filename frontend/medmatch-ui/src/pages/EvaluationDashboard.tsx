import { useEffect, useState, useMemo } from "react";
import {
  Activity,
  ShieldAlert,
  Gauge,
  Layers,
  Search,
  BarChart3,
  AlertTriangle,
  Info,
  RefreshCw,
  UserCheck,
} from "lucide-react";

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
} from "../types/evaluation";
import { BenchmarksTab } from "../components/evaluation/BenchmarksTab";
import { OverviewTab } from "../components/evaluation/OverviewTab";
import { PerformanceTab } from "../components/evaluation/PerformanceTab";
import { ReviewTab, SafetyTab } from "../components/evaluation/SafetyAndReviewTabs";
import {
  AblationsTab,
  RetrievalTab,
} from "../components/evaluation/AblationsAndRetrievalTabs";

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

  const vectorScalingData = useMemo(() => {
    if (!performance) return [];
    return performance.vector_retrieval_scaling.map((item) => ({
      corpus: `${item.corpus_size.toLocaleString()} rows`,
      latency_ms: item.latency_ms,
    }));
  }, [performance]);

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

      {activeTab === "benchmarks" && summary && <BenchmarksTab summary={summary} />}
      {activeTab === "overview" && overview && <OverviewTab overview={overview} />}
      {activeTab === "performance" && performance && (
        <PerformanceTab
          performance={performance}
          latencyChartData={latencyChartData}
          vectorScalingData={vectorScalingData}
        />
      )}
      {activeTab === "safety" && safety && <SafetyTab safety={safety} />}
      {activeTab === "ablations" && ablations && (
        <AblationsTab ablations={ablations} ablationChartData={ablationChartData} />
      )}
      {activeTab === "retrieval" && ablations && (
        <RetrievalTab ablations={ablations} retrievalE0E4Data={retrievalE0E4Data} />
      )}
      {activeTab === "review" && safety && <ReviewTab safety={safety} />}
    </div>
  );
}
