import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  Search,
  Sparkles,
  AlertCircle,
  CheckCircle2,
  XCircle,
  HelpCircle,
} from "lucide-react";

import {
  searchTrials,
  evaluateEligibility,
} from "../api/matchingApi";

import {
  listPatients,
  listPatientNotes,
} from "../api/patientApi";
import { getTrial } from "../api/trialApi";

import StatCard from "../components/common/StatCard";
import TableCard from "../components/common/TableCard";
import EvidenceGrounding from "../components/matching/EvidenceGrounding";

import type {
  MatchingResponse,
  EligibilityResponse,
  EligibilityEvaluationResponse,
  EligibilityStatus,
} from "../types/matching";

import type {
  PatientResponse,
  PatientNote,
} from "../types/patient";

type Mode = "search" | "evaluate";

const queryFormSchema = z.object({
  patient_note: z
    .string()
    .min(20, "Must be at least 20 characters")
    .max(10000, "Must be at most 10,000 characters"),

  limit: z
    .string()
    .optional()
    .or(z.literal(""))
    .refine(
      (v) => !v || /^\d+$/.test(v),
      "Must be a whole number"
    )
    .refine(
      (v) => !v || (Number(v) >= 1 && Number(v) <= 100),
      "Must be between 1 and 100"
    ),
});

type QueryFormValues = z.infer<typeof queryFormSchema>;

import { extractApiErrorMessage } from "../utils/errors";

function toApiLimit(limit?: string): number | undefined {
  return limit ? Number(limit) : undefined;
}

function extractErrorMessage(err: unknown, fallback: string): string {
  return extractApiErrorMessage(err, fallback, {
    403: "You don't have permission to perform this action.",
    404: "The requested patient or clinical record was not found.",
    422: "The patient note doesn't meet the required format (20–10,000 characters).",
    429: "AI service rate limit reached. Please wait a moment and try again.",
    502: "The AI service returned an unreadable response. Please try again.",
    503: "AI eligibility service is currently unavailable or not configured.",
    504: "AI eligibility evaluation timed out. Please try again.",
  });
}

const eligibilityStyles: Record<
  EligibilityStatus,
  {
    badge: string;
    icon: typeof CheckCircle2;
    rank: number;
  }
> = {
  Eligible: {
    badge: "bg-primary-bg text-primary-dark",
    icon: CheckCircle2,
    rank: 0,
  },

  "Possibly Eligible": {
    badge: "bg-amber-100 text-amber-700",
    icon: HelpCircle,
    rank: 1,
  },

  "Not Eligible": {
    badge: "bg-red-50 text-status-down",
    icon: XCircle,
    rank: 2,
  },
};

export default function Matching() {
  const [searchParams] = useSearchParams();
  const linkedPatientId = searchParams.get("patientId");
  const linkedTrialId = searchParams.get("trialId");
  const [trialContext, setTrialContext] = useState<{
    title: string;
    condition: string | null;
  } | null>(null);
  const [mode, setMode] = useState<Mode>("evaluate");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [searchResult, setSearchResult] = useState<MatchingResponse | null>(null);
  const [evalResult, setEvalResult] = useState<EligibilityEvaluationResponse | null>(null);
  const [evaluatedNote, setEvaluatedNote] = useState("");
  const [evaluatedNoteId, setEvaluatedNoteId] = useState("");

  const [patients, setPatients] = useState<PatientResponse[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState(
    linkedPatientId ?? ""
  );
  const [patientNotes, setPatientNotes] = useState<PatientNote[]>([]);
  const [selectedNoteId, setSelectedNoteId] = useState("");
  const [loadingPatients, setLoadingPatients] = useState(false);
  const [loadingNotes, setLoadingNotes] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<QueryFormValues>({
    resolver: zodResolver(queryFormSchema),
    defaultValues: {
      patient_note: "",
      limit: "",
    },
  });

  useEffect(() => {
    let cancelled = false;

    async function loadPatients() {
      try {
        setLoadingPatients(true);
        const response = await listPatients();
        if (!cancelled) {
          setPatients(response.patients);
        }
      } catch (error) {
        console.error("Failed to load patients:", error);
        if (!cancelled) {
          setPatients([]);
        }
      } finally {
        if (!cancelled) {
          setLoadingPatients(false);
        }
      }
    }

    void loadPatients();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!linkedTrialId) {
      return;
    }

    let cancelled = false;

    getTrial(linkedTrialId)
      .then((trial) => {
        if (!cancelled) {
          setTrialContext({
            title: trial.title,
            condition: trial.condition,
          });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setTrialContext(null);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [linkedTrialId]);

  useEffect(() => {
    if (!selectedPatientId) {
      return;
    }

    let cancelled = false;

    async function loadNotes() {
      try {
        setLoadingNotes(true);
        const notes = await listPatientNotes(selectedPatientId);

        if (!cancelled) {
          setPatientNotes(notes);

          if (notes.length > 0) {
            const latestNote = notes[0];
            setSelectedNoteId(latestNote.id);
            setValue("patient_note", latestNote.note, {
              shouldValidate: true,
              shouldDirty: true,
            });
          } else {
            setSelectedNoteId("");
            setValue("patient_note", "", { shouldValidate: true });
          }
        }
      } catch (error) {
        console.error("Failed to load patient notes:", error);
        if (!cancelled) {
          setPatientNotes([]);
          setSelectedNoteId("");
          setValue("patient_note", "", {
            shouldValidate: false,
            shouldDirty: false,
          });
        }
      } finally {
        if (!cancelled) {
          setLoadingNotes(false);
        }
      }
    }

    void loadNotes();

    return () => {
      cancelled = true;
    };
  }, [selectedPatientId, setValue]);

  function switchMode(next: Mode) {
    setMode(next);
    setSubmitError(null);
    setSearchResult(null);
    setEvalResult(null);
    setEvaluatedNote("");
    setEvaluatedNoteId("");
  }

  function handlePatientChange(patientId: string) {
    setSelectedPatientId(patientId);
    setSelectedNoteId("");
    setPatientNotes([]);
    setSubmitError(null);
    setSearchResult(null);
    setEvalResult(null);
    setEvaluatedNote("");
    setEvaluatedNoteId("");
    setValue("patient_note", "", {
      shouldValidate: false,
      shouldDirty: false,
    });
  }

  function handleNoteChange(noteId: string) {
    setSelectedNoteId(noteId);
    const selectedNote = patientNotes.find((note) => note.id === noteId);
    if (!selectedNote) {
      return;
    }

    setValue("patient_note", selectedNote.note, {
      shouldValidate: true,
      shouldDirty: true,
    });
    setSubmitError(null);
    setSearchResult(null);
    setEvalResult(null);
  }

  async function onSubmit(values: QueryFormValues) {
    setIsSubmitting(true);
    setSubmitError(null);
    setSearchResult(null);
    setEvalResult(null);

    const payload = {
      patient_note: values.patient_note,
      limit: toApiLimit(values.limit),
      ...(mode === "evaluate" && selectedPatientId ? { patient_id: selectedPatientId } : {}),
      ...(mode === "evaluate" && selectedNoteId ? { note_id: selectedNoteId } : {}),
    };

    try {
      if (mode === "search") {
        const res = await searchTrials(payload);
        setSearchResult(res);
      } else {
        const res = await evaluateEligibility(payload);
        setEvalResult(res);
        setEvaluatedNote(values.patient_note);
        setEvaluatedNoteId(selectedNoteId);
      }
    } catch (err) {
      const fallback =
        mode === "evaluate"
          ? "Could not evaluate eligibility. This can happen if the underlying LLM (Gemini) is rate-limited or its quota is exhausted."
          : "Could not search trials.";

      setSubmitError(extractErrorMessage(err, fallback));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="space-y-3">
      {/* Header + Mode selector */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-text">AI Matching</h1>
          <p className="text-xs text-text-muted">
            Semantic vector search and Gemini clinical trial eligibility evaluation.
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-border bg-surface p-0.5">
          <button
            type="button"
            onClick={() => switchMode("search")}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              mode === "search"
                ? "bg-primary text-white"
                : "text-text-muted hover:text-text"
            }`}
          >
            <Search size={14} />
            Search
          </button>

          <button
            type="button"
            onClick={() => switchMode("evaluate")}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              mode === "evaluate"
                ? "bg-primary text-white"
                : "text-text-muted hover:text-text"
            }`}
          >
            <Sparkles size={14} />
            Evaluate
          </button>
        </div>
      </div>

      {linkedTrialId && trialContext && (
        <div className="rounded-xl border border-primary/20 bg-primary-bg p-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-primary-dark">
            Trial context
          </p>
          <p className="mt-1 text-sm font-semibold text-text">
            {trialContext.title}
          </p>
          <p className="mt-1 text-xs text-text-muted">
            {trialContext.condition ?? "Condition not specified"} · choose a
            patient and evaluate to review their eligibility.
          </p>
        </div>
      )}

      {/* Compact input form */}
      <div className="rounded-xl border border-border bg-surface p-4 shadow-sm">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-3">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div>
              <label htmlFor="matching-patient" className="mb-1 block text-xs font-medium text-text">
                Patient (selecting saves matches to record)
              </label>
              <select
                id="matching-patient"
                value={selectedPatientId}
                onChange={(event) => handlePatientChange(event.target.value)}
                disabled={loadingPatients}
                className="w-full rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-60"
              >
                <option value="">
                  {loadingPatients ? "Loading patients..." : "Select a patient (optional)"}
                </option>
                {patients.map((patient) => (
                  <option key={patient.id} value={patient.id}>
                    {patient.first_name} {patient.last_name} — {patient.mrn} ({patient.diagnosis})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="matching-patient-note-select" className="mb-1 block text-xs font-medium text-text">
                Saved Clinical Note
              </label>
              <select
                id="matching-patient-note-select"
                value={selectedNoteId}
                onChange={(event) => handleNoteChange(event.target.value)}
                disabled={!selectedPatientId || loadingNotes || patientNotes.length === 0}
                className="w-full rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-60"
              >
                <option value="">
                  {!selectedPatientId
                    ? "Select a patient first"
                    : loadingNotes
                      ? "Loading clinical notes..."
                      : patientNotes.length === 0
                        ? "No clinical notes available"
                        : "Select a clinical note"}
                </option>
                {patientNotes.map((note) => (
                  <option key={note.id} value={note.id}>
                    {new Date(note.created_at).toLocaleDateString()} —{" "}
                    {note.note.length > 70 ? `${note.note.slice(0, 70)}...` : note.note}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-12 md:items-end">
            <div className="md:col-span-9">
              <label htmlFor="matching-patient-note" className="mb-1 block text-xs font-medium text-text">
                Patient note
              </label>
              <textarea
                id="matching-patient-note"
                {...register("patient_note")}
                rows={3}
                placeholder="Select a patient and clinical note, or enter a clinical note manually..."
                className="w-full rounded-lg border border-border px-3 py-1.5 text-xs focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
              {errors.patient_note && (
                <p className="mt-0.5 text-xs text-status-down">{errors.patient_note.message}</p>
              )}
            </div>

            <div className="flex flex-col gap-2 md:col-span-3">
              <div>
                <label htmlFor="matching-limit" className="mb-1 block text-xs font-medium text-text">
                  Limit (1–100)
                </label>
                <input
                  id="matching-limit"
                  type="text"
                  inputMode="numeric"
                  {...register("limit")}
                  placeholder="Default (5)"
                  className="w-full rounded-lg border border-border px-3 py-1.5 text-xs focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
                {errors.limit && (
                  <p className="mt-0.5 text-xs text-status-down">{errors.limit.message}</p>
                )}
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-primary-dark disabled:opacity-60"
              >
                {mode === "search" ? <Search size={14} /> : <Sparkles size={14} />}
                {isSubmitting
                  ? mode === "search"
                    ? "Searching..."
                    : "Evaluating..."
                  : mode === "search"
                    ? "Search trials"
                    : "Evaluate eligibility"}
              </button>
            </div>
          </div>
        </form>
      </div>

      {submitError && (
        <div className="flex items-center gap-2 rounded-xl border border-border bg-surface p-3.5 text-xs text-status-down shadow-sm">
          <AlertCircle size={16} />
          <span>{submitError}</span>
        </div>
      )}

      {mode === "search" && searchResult && <SearchResults result={searchResult} />}

      {mode === "evaluate" && evalResult && (
        <EvaluationResults
          results={evalResult.results}
          sourceNote={evaluatedNote}
          sourceNoteId={evaluatedNoteId}
        />
      )}
    </div>
  );
}

function SearchResults({ result }: { result: MatchingResponse }) {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Total Matches" value={result.total_matches} />
        <StatCard label="Returned" value={result.returned_matches} />
        <StatCard
          label="Similarity Threshold"
          value={result.similarity_threshold.toFixed(2)}
          hint="Max cosine distance accepted"
        />
      </div>

      {result.matches.length === 0 ? (
        <div className="rounded-xl border border-border bg-surface p-6 text-center shadow-sm">
          <p className="text-sm font-medium text-text">No matching criteria found</p>
          <p className="mt-1 text-xs text-text-muted">
            Try a broader patient note or a higher result limit.
          </p>
        </div>
      ) : (
        <TableCard
          title={`Matched Trials (${result.matches.length})`}
          bodyClassName="max-h-[calc(100vh-430px)] overflow-y-auto"
        >
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead className="sticky top-0 z-10 bg-surface">
              <tr className="text-[11px] uppercase text-text-muted">
                <th className="px-4 py-2.5">Trial</th>
                <th className="px-4 py-2.5">Condition</th>
                <th className="px-4 py-2.5">Phase</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">Representative Criterion</th>
                <th className="px-4 py-2.5">Distance</th>
              </tr>
            </thead>
            <tbody>
              {result.matches.map((m) => (
                <tr key={m.id} className="border-t border-border align-top hover:bg-surface-alt/50">
                  <td className="max-w-xs px-4 py-2 font-medium text-text">{m.title}</td>
                  <td className="px-4 py-2 text-text-muted">{m.condition ?? "—"}</td>
                  <td className="px-4 py-2 text-text-muted">{m.phase ?? "—"}</td>
                  <td className="px-4 py-2 text-text-muted">{m.status ?? "—"}</td>
                  <td className="px-4 py-2 text-text-muted">{m.criteria_type}</td>
                  <td className="max-w-sm px-4 py-2 text-text-muted">{m.description}</td>
                  <td className="px-4 py-2 font-mono text-text-muted">{m.distance.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableCard>
      )}
    </div>
  );
}

function EvaluationResults({
  results,
  sourceNote,
  sourceNoteId,
}: {
  results: EligibilityResponse[];
  sourceNote: string;
  sourceNoteId: string;
}) {
  const sortedResults = useMemo(() => {
    return [...results].sort(
      (a, b) => eligibilityStyles[a.eligibility].rank - eligibilityStyles[b.eligibility].rank
    );
  }, [results]);

  const [selectedIndex, setSelectedIndex] = useState(0);

  if (sortedResults.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-surface p-6 text-center shadow-sm">
        <p className="text-sm font-medium text-text">No eligibility evaluation results were returned.</p>
        <p className="mt-1 text-xs text-text-muted">
          The backend completed the evaluation but returned no individual trial results.
        </p>
      </div>
    );
  }

  const activeIndex = selectedIndex < sortedResults.length ? selectedIndex : 0;
  const activeResult = sortedResults[activeIndex];
  const style = eligibilityStyles[activeResult.eligibility];
  const Icon = style.icon;

  return (
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
      {/* Left: Evaluated Trials Selector */}
      <div className="rounded-xl border border-border bg-surface p-3 shadow-sm lg:col-span-4">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Evaluated Trials ({sortedResults.length})
          </h2>
        </div>

        <div className="max-h-[380px] space-y-2 overflow-y-auto pr-1">
          {sortedResults.map((item, idx) => {
            const itemStyle = eligibilityStyles[item.eligibility];
            const ItemIcon = itemStyle.icon;
            const isSelected = idx === activeIndex;
            const title =
              item.trial_title ??
              (item.trial_ids_evaluated[0]
                ? `Trial ${item.trial_ids_evaluated[0].slice(0, 8)}...`
                : `Evaluation #${idx + 1}`);

            return (
              <button
                key={`${idx}-${item.trial_ids_evaluated.join("-")}`}
                type="button"
                onClick={() => setSelectedIndex(idx)}
                className={`w-full rounded-lg border p-2.5 text-left transition ${
                  isSelected
                    ? "border-primary bg-primary-bg/40"
                    : "border-border bg-surface hover:bg-surface-alt"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="line-clamp-2 text-xs font-semibold text-text">{title}</p>
                  <span
                    className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${itemStyle.badge}`}
                  >
                    <ItemIcon size={11} />
                    {item.eligibility}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-text-muted">
                  {item.trial_condition ?? "Clinical Trial"}
                  {item.trial_phase ? ` · ${item.trial_phase}` : ""}
                  {" · "}Confidence: {(item.confidence * 100).toFixed(0)}%
                </p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right: Selected Trial Evaluation Details */}
      <div className="space-y-3 rounded-xl border border-border bg-surface p-4 shadow-sm lg:col-span-8">
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-border pb-2.5">
          <div>
            <h2 className="text-sm font-semibold text-text">
              {activeResult.trial_title ?? `Trial Evaluation #${activeIndex + 1}`}
            </h2>
            <p className="text-xs text-text-muted">
              {activeResult.trial_condition ?? "Target condition"}
              {activeResult.trial_phase ? ` · ${activeResult.trial_phase}` : ""}
              {activeResult.trial_status ? ` · ${activeResult.trial_status}` : ""}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${style.badge}`}
            >
              <Icon size={14} />
              {activeResult.eligibility}
            </span>
            <span className="text-xs font-medium text-text-muted">
              {(activeResult.confidence * 100).toFixed(0)}% conf.
            </span>
          </div>
        </div>

        <p className="text-xs text-text">{activeResult.summary}</p>

        <EvidenceGrounding
          sourceNote={sourceNote}
          sourceNoteId={sourceNoteId}
          verdicts={activeResult.criterion_verdicts}
        />

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <CriteriaList
            title="Matched Inclusion"
            items={activeResult.matched_inclusion}
            tone="positive"
          />
          <CriteriaList
            title="Failed Inclusion"
            items={activeResult.failed_inclusion}
            tone="negative"
          />
          <CriteriaList
            title="Satisfied Exclusion"
            items={activeResult.satisfied_exclusion}
            tone="positive"
          />
          <CriteriaList
            title="Triggered Exclusion"
            items={activeResult.triggered_exclusion}
            tone="negative"
          />
        </div>

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
          <CriteriaList
            title="Missing Information"
            items={activeResult.missing_information}
            tone="neutral"
          />

          <div className="rounded-lg border border-border bg-surface-alt p-2.5">
            <h3 className="mb-1 text-xs font-semibold text-text">Recommendation</h3>
            <p className="text-xs text-text-muted">{activeResult.recommendation || "—"}</p>
          </div>

          <div className="rounded-lg border border-border bg-surface-alt p-2.5">
            <h3 className="mb-1 text-xs font-semibold text-text">Reasoning</h3>
            <p className="max-h-24 overflow-y-auto whitespace-pre-wrap text-xs text-text-muted">
              {activeResult.reasoning}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

function CriteriaList({
  title,
  items,
  tone,
}: {
  title: string;
  items: string[];
  tone: "positive" | "negative" | "neutral";
}) {
  const dotColor =
    tone === "positive"
      ? "bg-status-up"
      : tone === "negative"
        ? "bg-status-down"
        : "bg-status-unknown";

  return (
    <div className="rounded-lg border border-border bg-surface-alt p-2.5">
      <h3 className="mb-1.5 text-xs font-semibold text-text">
        {title} ({items.length})
      </h3>

      {items.length === 0 ? (
        <p className="text-[11px] text-text-muted">None reported.</p>
      ) : (
        <ul className="max-h-24 space-y-1 overflow-y-auto pr-1">
          {items.map((item, index) => (
            <li key={index} className="flex items-start gap-1.5 text-xs text-text">
              <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${dotColor}`} />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
