import { useEffect, useState } from "react";
import axios from "axios";
import {
  Activity,
  Users,
  FlaskConical,
  ListChecks,
  CheckCircle2,
  Clock3,
  AlertCircle,
} from "lucide-react";

import { listPatients } from "../api/patientApi";
import { listTrials } from "../api/trialApi";
import { getMatchingSummary } from "../api/matchingApi";
import { useAuth } from "../context/AuthContext";
import StatCard from "../components/common/StatCard";
import type { MatchingSummaryResponse } from "../types/matching";

function extractErrorMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;

    if (typeof detail === "string") {
      return detail;
    }

    if (err.response?.status === 403) {
      return "You don't have permission to view this data.";
    }
  }

  return fallback;
}

function isWithinRange(
  isoDate: string,
  start: string,
  end: string
): boolean {
  const date = new Date(isoDate).getTime();

  if (start && date < new Date(start).getTime()) {
    return false;
  }

  // End date is inclusive through the end of that day.
  if (
    end &&
    date > new Date(end).getTime() + 24 * 60 * 60 * 1000 - 1
  ) {
    return false;
  }

  return true;
}

export default function Reports() {
  const { user } = useAuth();
  const canViewPatients = user?.role !== "TRIAL_SPONSOR";

  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [patientDates, setPatientDates] = useState<string[]>([]);
  const [trialDates, setTrialDates] = useState<string[]>([]);

  const [trialsWithCriteria, setTrialsWithCriteria] = useState(0);
  const [totalTrials, setTotalTrials] = useState(0);
  const [totalPatients, setTotalPatients] = useState<number | null>(null);
  const [matchSummary, setMatchSummary] =
    useState<MatchingSummaryResponse | null>(null);

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  /*
   * rangeError is derived entirely from the selected dates.
   * It does not need its own state or useEffect.
   */
  const rangeError =
    startDate &&
    endDate &&
    new Date(startDate) > new Date(endDate)
      ? "Start date must be before end date."
      : null;

  /*
   * Fetch report source data.
   *
   * We intentionally do not call setIsLoading(true) or
   * setLoadError(null) synchronously from inside the effect.
   * The initial loading state is already true.
   */
  useEffect(() => {
    let cancelled = false;

    const patientsPromise = canViewPatients
      ? listPatients()
      : Promise.resolve(null);

    Promise.all([patientsPromise, listTrials(), getMatchingSummary()])
      .then(([patientsRes, trials, summary]) => {
        if (cancelled) {
          return;
        }

        if (patientsRes) {
          setPatientDates(
            patientsRes.patients.map((patient) => patient.created_at)
          );
          setTotalPatients(patientsRes.patients.length);
        } else {
          setPatientDates([]);
          setTotalPatients(null);
        }

        setTrialDates(
          trials.map((trial) => trial.created_at)
        );

        setTotalTrials(trials.length);

        setTrialsWithCriteria(
          trials.filter((trial) => trial.criteria.length > 0).length
        );

        setMatchSummary(summary);
        setLoadError(null);
        setIsLoading(false);
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }

        setLoadError(
          extractErrorMessage(
            err,
            "Could not load report data."
          )
        );

        setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [canViewPatients]);

  useEffect(() => {
    if (rangeError) {
      return;
    }

    let cancelled = false;
    getMatchingSummary({
      start_date: startDate || undefined,
      end_date: endDate || undefined,
    })
      .then((summary) => {
        if (!cancelled) {
          setMatchSummary(summary);
        }
      })
      .catch(() => {
        // Initial load handles fatal report errors; keep prior summary if range refresh fails.
      });

    return () => {
      cancelled = true;
    };
  }, [startDate, endDate, rangeError]);

  const hasRange = Boolean(startDate || endDate);

  const patientsAdded = rangeError
    ? 0
    : patientDates.filter((date) =>
        isWithinRange(date, startDate, endDate)
      ).length;

  const trialsAdded = rangeError
    ? 0
    : trialDates.filter((date) =>
        isWithinRange(date, startDate, endDate)
      ).length;

  return (
    <div className="space-y-4">
      {/* Page heading */}
      <div>
        <h1 className="text-xl font-semibold text-text">
          Reports
        </h1>

        <p className="text-xs text-text-muted">
          Activity summary for your hospital, derived from patient
          and trial records.
        </p>
      </div>

      {/* Date range */}
      <div className="flex flex-wrap items-end gap-3 rounded-2xl border border-border bg-surface p-3.5 shadow-sm">
        <div>
          <label
            htmlFor="reports-start-date"
            className="mb-1 block text-sm font-medium text-text"
          >
            Start date
          </label>

          <input
            id="reports-start-date"
            name="reports-start-date"
            type="date"
            value={startDate}
            onChange={(event) =>
              setStartDate(event.target.value)
            }
            className="rounded-lg border border-border px-3 py-2 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>

        <div>
          <label
            htmlFor="reports-end-date"
            className="mb-1 block text-sm font-medium text-text"
          >
            End date
          </label>

          <input
            id="reports-end-date"
            name="reports-end-date"
            type="date"
            value={endDate}
            onChange={(event) =>
              setEndDate(event.target.value)
            }
            className="rounded-lg border border-border px-3 py-2 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>

        {hasRange && (
          <button
            type="button"
            onClick={() => {
              setStartDate("");
              setEndDate("");
            }}
            className="rounded-lg border border-border px-4 py-2 text-sm font-medium text-text hover:bg-surface-alt"
          >
            Clear range
          </button>
        )}

        {rangeError && (
          <p className="flex items-center gap-2 text-sm text-status-down">
            <AlertCircle size={14} />
            {rangeError}
          </p>
        )}
      </div>

      {/* Loading */}
      {isLoading && (
        <div className="rounded-2xl border border-border bg-surface p-10 text-center text-sm text-text-muted shadow-sm">
          Loading report data...
        </div>
      )}

      {/* Error */}
      {!isLoading && loadError && (
        <div className="flex items-center gap-3 rounded-2xl border border-border bg-surface p-10 text-sm text-status-down shadow-sm">
          <AlertCircle size={18} />
          {loadError}
        </div>
      )}

      {/* Report content */}
      {!isLoading && !loadError && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <StatCard
              label={
                hasRange
                  ? "Patients Added (range)"
                  : "Total Patients"
              }
              value={
                totalPatients === null
                  ? "—"
                  : hasRange
                    ? patientsAdded
                    : totalPatients
              }
              icon={<Users size={18} />}
              hint={
                totalPatients === null
                  ? "Restricted for sponsor role"
                  : hasRange
                    ? undefined
                    : "No date range selected"
              }
            />

            <StatCard
              label={
                hasRange
                  ? "Trials Added (range)"
                  : "Total Trials"
              }
              value={
                hasRange
                  ? trialsAdded
                  : totalTrials
              }
              icon={<FlaskConical size={18} />}
              hint={
                hasRange
                  ? undefined
                  : "No date range selected"
              }
            />

            <StatCard
              label="Trials With Criteria"
              value={trialsWithCriteria}
              icon={<ListChecks size={18} />}
              hint="Current total, not date-filtered"
            />
          </div>

          {/* Live hospital-wide eligibility evaluation metrics */}
          {matchSummary && (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label={
                    hasRange
                      ? "Evaluations Run (range)"
                      : "Evaluations Run"
                  }
                  value={matchSummary.total_evaluations}
                  icon={<Activity size={18} />}
                  hint={
                    hasRange
                      ? "Filtered by selected dates"
                      : "All persisted trial evaluations"
                  }
                />

                <StatCard
                  label="Eligible Matches"
                  value={matchSummary.eligible_count}
                  icon={<CheckCircle2 size={18} />}
                  hint={
                    matchSummary.total_evaluations > 0
                      ? `${Math.round(
                          (matchSummary.eligible_count /
                            matchSummary.total_evaluations) *
                            100
                        )}% of evaluated trials`
                      : "No evaluations yet"
                  }
                />

                <StatCard
                  label="Possibly Eligible"
                  value={matchSummary.possibly_eligible_count}
                  icon={<Clock3 size={18} />}
                  hint="Candidates needing minor lab/clinic check"
                />

                <StatCard
                  label="Patients Matched"
                  value={
                    matchSummary.patients_matched_count === null
                      ? "—"
                      : matchSummary.patients_matched_count
                  }
                  icon={<Users size={18} />}
                  hint={
                    matchSummary.patients_matched_count === null
                      ? "Restricted for sponsor role"
                      : "Distinct patients with Eligible / Possible matches"
                  }
                />
              </div>

              <div className="rounded-2xl border border-border bg-surface p-4 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-text">
                    Eligibility Outcome Breakdown
                  </span>
                  <span className="text-text-muted">
                    Eligible: {matchSummary.eligible_count} · Possibly Eligible:{" "}
                    {matchSummary.possibly_eligible_count} · Not Eligible:{" "}
                    {matchSummary.not_eligible_count}
                  </span>
                </div>

                <div className="mt-2.5 flex h-2.5 w-full overflow-hidden rounded-full bg-surface-alt">
                  {matchSummary.total_evaluations > 0 && (
                    <>
                      <div
                        className="bg-emerald-500 transition-all"
                        style={{
                          width: `${
                            (matchSummary.eligible_count /
                              matchSummary.total_evaluations) *
                            100
                          }%`,
                        }}
                      />
                      <div
                        className="bg-amber-400 transition-all"
                        style={{
                          width: `${
                            (matchSummary.possibly_eligible_count /
                              matchSummary.total_evaluations) *
                            100
                          }%`,
                        }}
                      />
                      <div
                        className="bg-slate-300 transition-all"
                        style={{
                          width: `${
                            (matchSummary.not_eligible_count /
                              matchSummary.total_evaluations) *
                            100
                          }%`,
                        }}
                      />
                    </>
                  )}
                </div>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}