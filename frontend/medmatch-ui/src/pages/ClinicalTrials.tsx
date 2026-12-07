import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  FlaskConical,
  ListChecks,
  FileText,
  Plus,
  Upload,
  Eye,
  Pencil,
  Trash2,
  AlertCircle,
  Search,
  LayoutGrid,
  List,
  ArrowUpRight,
} from "lucide-react";

import {
  listTrials,
  getTrial,
  createTrial,
  updateTrial,
  deleteTrial,
} from "../api/trialApi";

import { useAuth } from "../context/AuthContext";

import {
  canCreateTrial,
  canUploadTrial,
  canEditTrial,
  canDeleteTrial,
} from "../auth/permissions";

import StatCard from "../components/common/StatCard";
import TableCard from "../components/common/TableCard";
import ConfirmDialog from "../components/common/ConfirmDialog";

import TrialFormModal, {
  type TrialFormValues,
} from "../components/common/TrialFormModal";

import TrialDetailModal from "../components/common/TrialDetailModal";
import TrialUploadModal from "../components/common/TrialUploadModal";

import { extractApiErrorMessage } from "../utils/errors";
import { countBy, trialPhaseCounts, trialStatusCounts } from "../utils/chartData";

const DistributionChart = lazy(() => import("../components/common/DistributionChart"));
import type {
  TrialResponse,
  TrialCreate,
  TrialUpdate,
} from "../types/trial";

function extractErrorMessage(err: unknown, fallback: string): string {
  return extractApiErrorMessage(err, fallback, {
    401: "Your session has expired. Please log in again.",
    403: "You don't have permission to perform this action.",
    404: "Trial not found. It may have been removed.",
    415: "Only PDF files are accepted.",
  });
}

export default function ClinicalTrials() {
  const { user } = useAuth();

  const [trials, setTrials] = useState<TrialResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [formMode, setFormMode] =
    useState<"create" | "edit">("create");

  const [formSubmitting, setFormSubmitting] =
    useState(false);

  const [formError, setFormError] =
    useState<string | null>(null);

  const [selectedTrial, setSelectedTrial] =
    useState<TrialResponse | null>(null);

  const [detailOpen, setDetailOpen] =
    useState(false);

  const [uploadOpen, setUploadOpen] =
    useState(false);

  const [deleteTarget, setDeleteTarget] =
    useState<TrialResponse | null>(null);

  const [isDeleting, setIsDeleting] =
    useState(false);

  const [deleteError, setDeleteError] =
    useState<string | null>(null);

  const [searchTerm, setSearchTerm] =
    useState("");
  const [phaseFilter, setPhaseFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");

  // ---------------------------------------------------------------------------
  // Permissions
  // ---------------------------------------------------------------------------

  const canCreate = user
    ? canCreateTrial(user.role)
    : false;

  const canUpload = user
    ? canUploadTrial(user.role)
    : false;

  const canEdit = user
    ? canEditTrial(user.role)
    : false;

  const canDelete = user
    ? canDeleteTrial(user.role)
    : false;

  // ---------------------------------------------------------------------------
  // Load trials
  // ---------------------------------------------------------------------------

  async function fetchTrials() {
    setIsLoading(true);
    setLoadError(null);

    try {
      const data = await listTrials();
      setTrials(data);
    } catch (err) {
      setLoadError(
        extractErrorMessage(
          err,
          "Could not load trials."
        )
      );
    } finally {
      setIsLoading(false);
    }
  }

  // Initial page load
  useEffect(() => {
    let cancelled = false;

    async function loadInitialTrials() {
      setIsLoading(true);
      setLoadError(null);

      try {
        const data = await listTrials();

        if (!cancelled) {
          setTrials(data);
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(
            extractErrorMessage(
              err,
              "Could not load trials."
            )
          );
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    loadInitialTrials();

    return () => {
      cancelled = true;
    };
  }, []);

  // ---------------------------------------------------------------------------
  // Create / Edit
  // ---------------------------------------------------------------------------

  function openCreateForm() {
    if (!canCreate) {
      return;
    }

    setFormMode("create");
    setSelectedTrial(null);
    setFormError(null);
    setFormOpen(true);
  }

  function openEditForm(trial: TrialResponse) {
    if (!canEdit) {
      return;
    }

    setSelectedTrial(trial);
    setFormMode("edit");
    setFormError(null);
    setFormOpen(true);
  }

  async function handleFormSubmit(
    values: TrialFormValues
  ) {
    setFormSubmitting(true);
    setFormError(null);

    try {
      if (formMode === "create") {
        if (!canCreate) {
          setFormError(
            "You don't have permission to create trials."
          );
          return;
        }

        const inclusionLines = (values.inclusion_criteria_text ?? "")
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .map((description) => ({ criteria_type: "INCLUSION" as const, description }));

        const exclusionLines = (values.exclusion_criteria_text ?? "")
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .map((description) => ({ criteria_type: "EXCLUSION" as const, description }));

        const criteria = [...inclusionLines, ...exclusionLines];

        const payload: TrialCreate = {
          title: values.title,
          brief_summary:
            values.brief_summary || undefined,
          condition:
            values.condition || undefined,
          phase:
            values.phase || undefined,
          status:
            values.status || undefined,
          criteria: criteria.length > 0 ? criteria : undefined,
        };

        const created =
          await createTrial(payload);

        setTrials((prev) => [
          created,
          ...prev,
        ]);
      } else {
        if (!canEdit) {
          setFormError(
            "You don't have permission to edit trials."
          );
          return;
        }

        if (!selectedTrial) {
          return;
        }

        const payload: TrialUpdate = {
          title:
            values.title || undefined,
          brief_summary:
            values.brief_summary || undefined,
          condition:
            values.condition || undefined,
          phase:
            values.phase || undefined,
          status:
            values.status || undefined,
        };

        const updated =
          await updateTrial(
            selectedTrial.id,
            payload
          );

        setTrials((prev) =>
          prev.map((trial) =>
            trial.id === updated.id
              ? updated
              : trial
          )
        );

        setSelectedTrial(updated);
      }

      setFormOpen(false);
    } catch (err) {
      setFormError(
        extractErrorMessage(
          err,
          "Could not save trial."
        )
      );
    } finally {
      setFormSubmitting(false);
    }
  }

  // ---------------------------------------------------------------------------
  // Detail
  // ---------------------------------------------------------------------------

  async function openDetail(
    trial: TrialResponse
  ) {
    setSelectedTrial(trial);
    setDetailOpen(true);

    try {
      const fresh =
        await getTrial(trial.id);

      setSelectedTrial(fresh);

      setTrials((prev) =>
        prev.map((item) =>
          item.id === fresh.id
            ? fresh
            : item
        )
      );
    } catch {
      // Keep displaying the trial already loaded from the list.
    }
  }

  // ---------------------------------------------------------------------------
  // Delete
  // ---------------------------------------------------------------------------

  function requestDelete(
    trial: TrialResponse
  ) {
    if (!canDelete) {
      return;
    }

    setDeleteError(null);
    setDeleteTarget(trial);
  }

  async function confirmDelete() {
    if (!canDelete) {
      return;
    }

    if (!deleteTarget) {
      return;
    }

    setIsDeleting(true);
    setDeleteError(null);

    try {
      await deleteTrial(
        deleteTarget.id
      );

      setTrials((prev) =>
        prev.filter(
          (trial) =>
            trial.id !==
            deleteTarget.id
        )
      );

      setDeleteTarget(null);

      if (
        selectedTrial?.id ===
        deleteTarget.id
      ) {
        setDetailOpen(false);
        setSelectedTrial(null);
      }
    } catch (err) {
      setDeleteError(
        extractErrorMessage(
          err,
          "Could not delete trial."
        )
      );
    } finally {
      setIsDeleting(false);
    }
  }

  // ---------------------------------------------------------------------------
  // Derived statistics
  // ---------------------------------------------------------------------------

  const totalTrials =
    trials.length;

  const trialsWithCriteria =
    trials.filter(
      (trial) =>
        trial.criteria.length > 0
    ).length;

  const totalCriteria =
    trials.reduce(
      (sum, trial) =>
        sum + trial.criteria.length,
      0
    );

  const filteredTrials = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return trials
      .filter((trial) => {
        const matchesQuery =
          !q ||
          [
            trial.title,
            trial.condition ?? "",
            trial.phase ?? "",
            trial.brief_summary ?? "",
          ].some((value) => value.toLowerCase().includes(q));
        return (
          matchesQuery &&
          (phaseFilter === "ALL" ||
            (trial.phase ?? "Not specified") === phaseFilter) &&
          (statusFilter === "ALL" ||
            (trial.status ?? "Not specified") === statusFilter)
        );
      })
      .sort((a, b) => a.title.localeCompare(b.title));
  }, [trials, searchTerm, phaseFilter, statusFilter]);

  const phases = [
    ...new Set(trials.map((trial) => trial.phase ?? "Not specified")),
  ].sort();
  const statuses = [
    ...new Set(trials.map((trial) => trial.status ?? "Not specified")),
  ].sort();

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="space-y-4">

      {/* Header */}

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold text-text">
            Clinical Trials
          </h1>

          <p className="text-xs text-text-muted">
            Manage trials for your hospital
          </p>
        </div>

        {(canUpload || canCreate) && (
          <div className="flex gap-2">

            {canUpload && (
              <button
                type="button"
                onClick={() =>
                  setUploadOpen(true)
                }
                className="flex items-center justify-center gap-2 rounded-lg border border-border px-4 py-2 text-sm font-medium text-text hover:bg-surface-alt"
              >
                <Upload size={16} />
                Upload PDF
              </button>
            )}

            {canCreate && (
              <button
                type="button"
                onClick={openCreateForm}
                className="flex items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-dark"
              >
                <Plus size={16} />
                Add Trial
              </button>
            )}

          </div>
        )}
      </div>

      {/* Statistics */}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">

        <StatCard
          label="Total Trials"
          value={totalTrials}
          icon={
            <FlaskConical size={18} />
          }
        />

        <StatCard
          label="Trials With Criteria"
          value={trialsWithCriteria}
          icon={
            <ListChecks size={18} />
          }
        />

        <StatCard
          label="Total Criteria"
          value={totalCriteria}
          icon={
            <FileText size={18} />
          }
        />

      </div>

      {!isLoading && !loadError && trials.length > 0 && (
        <Suspense
          fallback={
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              <div className="h-72 animate-pulse rounded-2xl bg-slate-100" />
              <div className="h-72 animate-pulse rounded-2xl bg-slate-100" />
              <div className="h-72 animate-pulse rounded-2xl bg-slate-100" />
            </div>
          }
        >
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <DistributionChart
              title="Trials by phase"
              data={trialPhaseCounts(trials)}
              variant="donut"
            />
            <DistributionChart
              title="Recruitment status"
              data={trialStatusCounts(trials)}
            />
            <DistributionChart
              title="Top conditions"
              data={countBy(trials, (trial) => trial.condition, 6)}
            />
          </div>
        </Suspense>
      )}

      {/* Loading */}

      {isLoading && (
        <div className="rounded-2xl border border-border bg-surface p-10 text-center text-sm text-text-muted shadow-sm">
          Loading trials...
        </div>
      )}

      {/* Error */}

      {!isLoading && loadError && (
        <div className="flex items-center gap-3 rounded-2xl border border-border bg-surface p-10 text-sm text-status-down shadow-sm">
          <AlertCircle size={18} />
          {loadError}
        </div>
      )}

      {/* Empty state */}

      {!isLoading &&
        !loadError &&
        trials.length === 0 && (
          <div className="rounded-2xl border border-border bg-surface p-10 text-center shadow-sm">

            <p className="text-sm font-medium text-text">
              No trials yet
            </p>

            <p className="mt-1 text-sm text-text-muted">
              {canCreate || canUpload
                ? "Add a trial manually or upload a trial PDF to get started."
                : "There are currently no clinical trials available."}
            </p>

            {(canCreate ||
              canUpload) && (
              <div className="mt-4 flex justify-center gap-3">

                {canUpload && (
                  <button
                    type="button"
                    onClick={() =>
                      setUploadOpen(true)
                    }
                    className="rounded-lg border border-border px-4 py-2 text-sm font-medium text-text hover:bg-surface-alt"
                  >
                    Upload PDF
                  </button>
                )}

                {canCreate && (
                  <button
                    type="button"
                    onClick={
                      openCreateForm
                    }
                    className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-dark"
                  >
                    Add Trial
                  </button>
                )}

              </div>
            )}

          </div>
        )}

      {/* Trial table */}

      {!isLoading &&
        !loadError &&
        trials.length > 0 && (
          <TableCard
            title={`Trials (${filteredTrials.length} of ${totalTrials})`}
            action={
              <div className="flex flex-wrap items-center gap-2">
                <label className="relative">
                  <Search
                    size={15}
                    className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted"
                  />
                  <input
                    type="search"
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    placeholder="Filter by title, condition, phase..."
                    className="w-56 rounded-lg border border-border bg-surface py-1.5 pl-9 pr-3 text-xs focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                </label>
                <select
                  aria-label="Filter by phase"
                  value={phaseFilter}
                  onChange={(e) => setPhaseFilter(e.target.value)}
                  className="rounded-lg border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="ALL">All phases</option>
                  {phases.map((phase) => (
                    <option key={phase}>{phase}</option>
                  ))}
                </select>
                <select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="rounded-lg border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="ALL">All statuses</option>
                  {statuses.map((status) => (
                    <option key={status}>{status}</option>
                  ))}
                </select>
                <div
                  className="inline-flex rounded-lg border border-border p-0.5"
                  aria-label="Trial layout"
                >
                  <button
                    type="button"
                    aria-label="Table view"
                    aria-pressed={viewMode === "table"}
                    onClick={() => setViewMode("table")}
                    className={`rounded p-1.5 ${
                      viewMode === "table"
                        ? "bg-primary-bg text-primary"
                        : "text-text-muted"
                    }`}
                  >
                    <List size={15} />
                  </button>
                  <button
                    type="button"
                    aria-label="Card view"
                    aria-pressed={viewMode === "cards"}
                    onClick={() => setViewMode("cards")}
                    className={`rounded p-1.5 ${
                      viewMode === "cards"
                        ? "bg-primary-bg text-primary"
                        : "text-text-muted"
                    }`}
                  >
                    <LayoutGrid size={15} />
                  </button>
                </div>
              </div>
            }
          >
            {viewMode === "cards" ? (
              <div className="grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-3">
                {filteredTrials.map((trial) => (
                  <article
                    key={trial.id}
                    className="rounded-xl border border-border p-4 transition hover:-translate-y-0.5 hover:shadow-md"
                  >
                    <button
                      type="button"
                      onClick={() => void openDetail(trial)}
                      className="text-left text-sm font-semibold text-text hover:text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary"
                    >
                      {trial.title}
                    </button>
                    <p className="mt-2 text-xs text-text-muted">
                      {trial.condition ?? "Condition not specified"}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <span className="rounded-full bg-primary-bg px-2.5 py-0.5 text-xs font-medium text-primary-dark">
                        {trial.phase ?? "Phase not specified"}
                      </span>
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        {trial.status ?? "Status not specified"}
                      </span>
                    </div>
                    <p className="mt-3 text-xs text-text-muted">
                      {trial.criteria.length} eligibility criteria
                    </p>
                    <Link
                      to={`/matching?trialId=${encodeURIComponent(trial.id)}`}
                      className="mt-4 inline-flex items-center gap-1 rounded-lg border border-primary/20 px-3 py-1.5 text-xs font-semibold text-primary hover:bg-primary-bg"
                    >
                      Find eligible patients <ArrowUpRight size={14} />
                    </Link>
                  </article>
                ))}
              </div>
            ) : (
            <table className="w-full min-w-[820px] text-left text-xs sm:text-sm">

              <thead className="sticky top-0 z-10 bg-surface">
                <tr className="text-[11px] uppercase text-text-muted">

                  <th className="px-4 py-2.5">
                    Title
                  </th>

                  <th className="px-4 py-2.5">
                    Condition
                  </th>

                  <th className="px-4 py-2.5">
                    Phase
                  </th>

                  <th className="px-4 py-2.5">
                    Status
                  </th>

                  <th className="px-4 py-2.5">
                    Criteria
                  </th>

                  <th className="px-4 py-2.5 text-right">
                    Actions
                  </th>

                </tr>
              </thead>

              <tbody>

                {filteredTrials.map(
                  (trial) => (
                    <tr
                      key={trial.id}
                      className="border-t border-border hover:bg-surface-alt/50"
                    >

                      <td className="max-w-md px-4 py-2 font-medium text-text">
                        <button
                          type="button"
                          onClick={() => void openDetail(trial)}
                          className="text-left hover:text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary"
                        >
                          <span className="line-clamp-2">{trial.title}</span>
                        </button>
                      </td>

                      <td className="px-4 py-2 text-text-muted">
                        {trial.condition ??
                          "—"}
                      </td>

                      <td className="px-4 py-2 text-text-muted">
                        {trial.phase ??
                          "—"}
                      </td>

                      <td className="px-4 py-2">

                        {trial.status ? (
                          <span className="rounded-full bg-primary-bg px-2 py-0.5 text-xs font-medium text-primary-dark">
                            {trial.status}
                          </span>
                        ) : (
                          <span className="text-text-muted">
                            —
                          </span>
                        )}

                      </td>

                      <td className="px-4 py-2 text-text-muted">
                        {trial.criteria.length}
                      </td>

                      <td className="px-4 py-2">

                        <div className="flex justify-end gap-2">
                          <Link
                            to={`/matching?trialId=${encodeURIComponent(trial.id)}`}
                            title="Find eligible patients"
                            aria-label={`Find eligible patients for ${trial.title}`}
                            className="rounded-lg p-1.5 text-primary hover:bg-primary-bg"
                          >
                            <ArrowUpRight size={16} />
                          </Link>

                          <button
                            type="button"
                            onClick={() =>
                              openDetail(
                                trial
                              )
                            }
                            title="View"
                            aria-label={`View ${trial.title}`}
                            className="rounded-lg p-1.5 text-text-muted hover:bg-surface-alt hover:text-primary"
                          >
                            <Eye size={16} />
                          </button>

                          {canEdit && (
                            <button
                              type="button"
                              onClick={() =>
                                openEditForm(
                                  trial
                                )
                              }
                              title="Edit"
                              aria-label={`Edit ${trial.title}`}
                              className="rounded-lg p-1.5 text-text-muted hover:bg-surface-alt hover:text-primary"
                            >
                              <Pencil
                                size={16}
                              />
                            </button>
                          )}

                          {canDelete && (
                            <button
                              type="button"
                              onClick={() =>
                                requestDelete(
                                  trial
                                )
                              }
                              title="Delete"
                              aria-label={`Delete ${trial.title}`}
                              className="rounded-lg p-1.5 text-text-muted hover:bg-surface-alt hover:text-status-down"
                            >
                              <Trash2
                                size={16}
                              />
                            </button>
                          )}

                        </div>

                      </td>

                    </tr>
                  )
                )}

              </tbody>

            </table>
            )}
          </TableCard>
        )}

      {!isLoading &&
        !loadError &&
        trials.length > 0 &&
        filteredTrials.length === 0 && (
          <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-text-muted">
            No trials match these filters. Clear a filter or search a different
            term.
          </p>
        )}

      {/* Modals */}

      {(canCreate ||
        canEdit) && (
        <TrialFormModal
          isOpen={formOpen}
          mode={formMode}
          trial={selectedTrial}
          isSubmitting={
            formSubmitting
          }
          errorMessage={formError}
          onClose={() =>
            setFormOpen(false)
          }
          onSubmit={
            handleFormSubmit
          }
        />
      )}

      <TrialDetailModal
        isOpen={detailOpen}
        trial={selectedTrial}
        onClose={() =>
          setDetailOpen(false)
        }
        onEdit={
          canEdit
            ? () => {
                if (
                  selectedTrial
                ) {
                  setDetailOpen(false);
                  openEditForm(
                    selectedTrial
                  );
                }
              }
            : undefined
        }
      />

      {canUpload && (
        <TrialUploadModal
          isOpen={uploadOpen}
          onClose={() =>
            setUploadOpen(false)
          }
          onQueued={
            fetchTrials
          }
        />
      )}

      {canDelete && (
        <ConfirmDialog
          isOpen={
            deleteTarget !== null
          }
          title="Delete trial"
          message={
            deleteTarget
              ? `This will permanently delete "${deleteTarget.title}". This action cannot be undone.${
                  deleteError
                    ? ` ${deleteError}`
                    : ""
                }`
              : ""
          }
          confirmLabel="Delete"
          isDanger
          isSubmitting={
            isDeleting
          }
          onConfirm={
            confirmDelete
          }
          onCancel={() =>
            setDeleteTarget(null)
          }
        />
      )}

    </div>
  );
}