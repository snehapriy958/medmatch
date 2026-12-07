import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import { Link } from "react-router-dom";
import {
  Users,
  UserCheck,
  Sparkles,
  Plus,
  Eye,
  Pencil,
  Trash2,
  AlertCircle,
  Search,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import {
  listPatients,
  getPatient,
  createPatient,
  updatePatient,
  deletePatient,
  addPatientNote,
  listPatientNotes,
  listPatientMatches,
} from "../api/patientApi";

import { useAuth } from "../context/AuthContext";

import StatCard from "../components/common/StatCard";
import TableCard from "../components/common/TableCard";
import ConfirmDialog from "../components/common/ConfirmDialog";
import PatientFormModal, {
  type CreateFormValues,
  type EditFormValues,
} from "../components/common/PatientFormModal";
import PatientDetailModal from "../components/common/PatientDetailModal";

import { toApiAge } from "../utils/patientFormUtils";
import { countBy, patientAgeBands } from "../utils/chartData";

const DistributionChart = lazy(() => import("../components/common/DistributionChart"));

import type {
  PatientResponse,
  PatientCreate,
  PatientUpdate,
  PatientNote,
  PatientMatch,
} from "../types/patient";

import { extractApiErrorMessage } from "../utils/errors";

const ADMIN_ROLES = [
  "SYSTEM_ADMIN",
  "HOSPITAL_ADMIN",
];

function extractErrorMessage(err: unknown, fallback: string): string {
  return extractApiErrorMessage(err, fallback, {
    403: "You don't have permission to perform this action.",
    404: "Patient not found. It may have been removed.",
  });
}

export default function Patients() {
  const { user } = useAuth();

  const canDelete = user
    ? ADMIN_ROLES.includes(user.role)
    : false;

  const [patients, setPatients] =
    useState<PatientResponse[]>([]);

  const [isLoading, setIsLoading] =
    useState(true);

  const [loadError, setLoadError] =
    useState<string | null>(null);

  // ------------------------------------------------------------
  // Create / Edit state
  // ------------------------------------------------------------

  const [formOpen, setFormOpen] =
    useState(false);

  const [formMode, setFormMode] =
    useState<"create" | "edit">("create");

  const [formSubmitting, setFormSubmitting] =
    useState(false);

  const [formError, setFormError] =
    useState<string | null>(null);

  // Non-blocking warning shown when the patient record saved
  // successfully but the accompanying clinical note could not be
  // saved (two separate API calls under the hood).
  const [noteWarning, setNoteWarning] =
    useState<string | null>(null);

  // ------------------------------------------------------------
  // Patient detail state
  // ------------------------------------------------------------

  const [selectedPatient, setSelectedPatient] =
    useState<PatientResponse | null>(null);

  const [detailOpen, setDetailOpen] =
    useState(false);

  // ------------------------------------------------------------
  // Clinical notes state
  // ------------------------------------------------------------

  const [notes, setNotes] =
    useState<PatientNote[]>([]);

  const [matches, setMatches] =
    useState<PatientMatch[]>([]);

  const [searchTerm, setSearchTerm] =
    useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [diagnosisFilter, setDiagnosisFilter] = useState("ALL");
  const [stageFilter, setStageFilter] = useState("ALL");
  const [sortOrder, setSortOrder] = useState("name");
  const [page, setPage] = useState(1);

  const [notesLoading, setNotesLoading] =
    useState(false);

  const [notesError, setNotesError] =
    useState<string | null>(null);

  const [isAddingNote, setIsAddingNote] =
    useState(false);

  const [addNoteError, setAddNoteError] =
    useState<string | null>(null);

  // ------------------------------------------------------------
  // Delete state
  // ------------------------------------------------------------

  const [deleteTarget, setDeleteTarget] =
    useState<PatientResponse | null>(null);

  const [isDeleting, setIsDeleting] =
    useState(false);

  const [deleteError, setDeleteError] =
    useState<string | null>(null);

  // ------------------------------------------------------------
  // Load patients
  // ------------------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    async function loadPatients() {
      try {
        const res = await listPatients();

        if (cancelled) {
          return;
        }

        setPatients(res.patients);
        setLoadError(null);
      } catch (err) {
        if (cancelled) {
          return;
        }

        setLoadError(
          extractErrorMessage(
            err,
            "Could not load patients."
          )
        );
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    void loadPatients();

    return () => {
      cancelled = true;
    };
  }, []);

  // ------------------------------------------------------------
  // Create / Edit
  // ------------------------------------------------------------

  function openCreateForm() {
    setFormMode("create");
    setSelectedPatient(null);
    setFormError(null);
    setFormOpen(true);
  }

  function openEditForm(
    patient: PatientResponse
  ) {
    setSelectedPatient(patient);
    setFormMode("edit");
    setFormError(null);
    setFormOpen(true);
  }

  async function handleCreateSubmit(
    values: CreateFormValues
  ) {
    setFormSubmitting(true);
    setFormError(null);
    setNoteWarning(null);

    // NOTE: `clinical_notes` and `is_oncology` are UI-only fields.
    // The backend PatientCreate schema does not accept them, so they
    // are intentionally left out of `cleaned` and never sent as part
    // of the patient payload. Clinical notes are instead persisted
    // via the separate /patients/{id}/notes endpoint below, since a
    // note requires a patient id that doesn't exist until creation
    // succeeds.
    try {
      const cleaned: PatientCreate = {
        mrn: values.mrn,
        first_name: values.first_name,
        last_name: values.last_name,
        age: toApiAge(values.age),
        gender: values.gender,
        diagnosis: values.diagnosis,
        cancer_type:
          values.cancer_type || undefined,
        stage:
          values.stage || undefined,
        phone:
          values.phone || undefined,
        email:
          values.email || undefined,
      };

      const created =
        await createPatient(cleaned);

      setPatients((prev) => [
        created,
        ...prev,
      ]);

      const noteText = values.clinical_notes?.trim();

      if (noteText && noteText.length >= 10) {
        try {
          await addPatientNote(created.id, {
            note: noteText,
          });
        } catch (noteErr) {
          setNoteWarning(
            `Patient was created, but the clinical note could not be saved: ${extractErrorMessage(
              noteErr,
              "Unknown error."
            )} You can add it from the patient's detail view.`
          );
        }
      }

      setFormOpen(false);
    } catch (err) {
      setFormError(
        extractErrorMessage(
          err,
          "Could not create patient."
        )
      );
    } finally {
      setFormSubmitting(false);
    }
  }

  async function handleEditSubmit(
    values: EditFormValues
  ) {
    if (!selectedPatient) {
      return;
    }

    setFormSubmitting(true);
    setFormError(null);
    setNoteWarning(null);

    // Same UI-only-field note as handleCreateSubmit: `clinical_notes`
    // and `is_oncology` are never sent as part of PatientUpdate.
    try {
      const cleaned: PatientUpdate = {
        first_name: values.first_name,
        last_name: values.last_name,
        age: toApiAge(values.age),
        gender: values.gender,
        diagnosis: values.diagnosis,
        status: values.status,
        cancer_type:
          values.cancer_type || undefined,
        stage:
          values.stage || undefined,
        phone:
          values.phone || undefined,
        email:
          values.email || undefined,
      };

      const updated =
        await updatePatient(
          selectedPatient.id,
          cleaned
        );

      setPatients((prev) =>
        prev.map((p) =>
          p.id === updated.id
            ? updated
            : p
        )
      );

      setSelectedPatient((current) =>
        current?.id === updated.id
          ? updated
          : current
      );

      const noteText = values.clinical_notes?.trim();

      if (noteText && noteText.length >= 10) {
        try {
          const createdNote = await addPatientNote(
            updated.id,
            { note: noteText }
          );

          setNotes((prev) => [
            createdNote,
            ...prev,
          ]);
        } catch (noteErr) {
          setNoteWarning(
            `Patient was updated, but the clinical note could not be saved: ${extractErrorMessage(
              noteErr,
              "Unknown error."
            )} You can add it from the patient's detail view.`
          );
        }
      }

      setFormOpen(false);
    } catch (err) {
      setFormError(
        extractErrorMessage(
          err,
          "Could not update patient."
        )
      );
    } finally {
      setFormSubmitting(false);
    }
  }

  // ------------------------------------------------------------
  // Patient details + notes
  // ------------------------------------------------------------

  const openDetail = useCallback(
    async (patient: PatientResponse) => {
      setSelectedPatient(patient);
      setDetailOpen(true);

      setNotes([]);
      setMatches([]);
      setNotesError(null);
      setNotesLoading(true);
      setAddNoteError(null);

      try {
        const [
          fresh,
          patientNotes,
          patientMatches,
        ] = await Promise.all([
          getPatient(patient.id),
          listPatientNotes(patient.id),
          listPatientMatches(patient.id).catch(() => []),
        ]);

        setSelectedPatient(fresh);

        setPatients((prev) =>
          prev.map((p) =>
            p.id === fresh.id
              ? fresh
              : p
          )
        );

        setNotes(patientNotes);
        setMatches(patientMatches);
      } catch (err) {
        setNotesError(
          extractErrorMessage(
            err,
            "Could not load patient details or clinical notes."
          )
        );
      } finally {
        setNotesLoading(false);
      }
    },
    []
  );

  // ------------------------------------------------------------
  // Open patient selected from global search
  //
  // Navbar stores the selected patient ID in:
  // sessionStorage:
  // "medmatch_selected_patient"
  //
  // This effect reads that ID after the Patients page
  // has loaded and opens the existing detail modal.
  // ------------------------------------------------------------

  useEffect(() => {
    const selectedPatientId =
      sessionStorage.getItem(
        "medmatch_selected_patient"
      );

    if (
      !selectedPatientId ||
      isLoading ||
      patients.length === 0
    ) {
      return;
    }

    const patient = patients.find(
      (p) =>
        p.id === selectedPatientId
    );

    if (!patient) {
      sessionStorage.removeItem(
        "medmatch_selected_patient"
      );

      return;
    }

    // Consume the selection immediately so
    // the modal does not reopen after later
    // patient state updates.
    sessionStorage.removeItem(
      "medmatch_selected_patient"
    );

    // Wait until the current effect/render cycle
    // completes before changing modal state.
    const timer = window.setTimeout(() => {
      void openDetail(patient);
    }, 0);

    return () => {
      window.clearTimeout(timer);
    };
  }, [
    isLoading,
    patients,
    openDetail,
  ]);

  // ------------------------------------------------------------
  // Add clinical note
  // ------------------------------------------------------------

  async function handleAddNote(
    note: string
  ) {
    if (!selectedPatient) {
      return;
    }

    setIsAddingNote(true);
    setAddNoteError(null);

    try {
      const created =
        await addPatientNote(
          selectedPatient.id,
          { note }
        );

      setNotes((prev) => [
        created,
        ...prev,
      ]);
    } catch (err) {
      setAddNoteError(
        extractErrorMessage(
          err,
          "Could not add note."
        )
      );
    } finally {
      setIsAddingNote(false);
    }
  }

  // ------------------------------------------------------------
  // Delete
  // ------------------------------------------------------------

  function requestDelete(
    patient: PatientResponse
  ) {
    setDeleteError(null);
    setDeleteTarget(patient);
  }

  async function confirmDelete() {
    if (!deleteTarget) {
      return;
    }

    setIsDeleting(true);
    setDeleteError(null);

    try {
      await deletePatient(
        deleteTarget.id
      );

      setPatients((prev) =>
        prev.filter(
          (p) =>
            p.id !== deleteTarget.id
        )
      );

      setDeleteTarget(null);

      if (
        selectedPatient?.id ===
        deleteTarget.id
      ) {
        setDetailOpen(false);
        setSelectedPatient(null);
      }
    } catch (err) {
      setDeleteError(
        extractErrorMessage(
          err,
          "Could not delete patient."
        )
      );
    } finally {
      setIsDeleting(false);
    }
  }

  // ------------------------------------------------------------
  // Derived statistics
  // ------------------------------------------------------------

  const totalPatients =
    patients.length;

  const activeCount =
    patients.filter(
      (p) =>
        p.status === "ACTIVE"
    ).length;

  const totalMatches =
    patients.reduce(
      (sum, p) =>
        sum + p.match_count,
      0
    );

  const filteredPatients = useMemo(() => {
    const query = searchTerm.trim().toLowerCase();
    return patients
      .filter((patient) => {
        const matchesQuery =
          !query ||
          [
            patient.first_name,
            patient.last_name,
            patient.mrn,
            patient.diagnosis,
          ].some((value) => value.toLowerCase().includes(query));
        return (
          matchesQuery &&
          (statusFilter === "ALL" || patient.status === statusFilter) &&
          (diagnosisFilter === "ALL" || patient.diagnosis === diagnosisFilter) &&
          (stageFilter === "ALL" ||
            (patient.stage ?? "Not specified") === stageFilter)
        );
      })
      .sort((a, b) => {
        if (sortOrder === "age") return a.age - b.age;
        if (sortOrder === "diagnosis")
          return a.diagnosis.localeCompare(b.diagnosis);
        return `${a.last_name} ${a.first_name}`.localeCompare(
          `${b.last_name} ${b.first_name}`
        );
      });
  }, [
    patients,
    searchTerm,
    statusFilter,
    diagnosisFilter,
    stageFilter,
    sortOrder,
  ]);

  const pageSize = 10;
  const pageCount = Math.max(1, Math.ceil(filteredPatients.length / pageSize));
  const safePage = Math.min(page, pageCount);
  const pagePatients = filteredPatients.slice(
    (safePage - 1) * pageSize,
    safePage * pageSize
  );
  const diagnoses = [
    ...new Set(patients.map((patient) => patient.diagnosis)),
  ].sort();
  const stages = [
    ...new Set(patients.map((patient) => patient.stage || "Not specified")),
  ].sort();

  // ------------------------------------------------------------
  // Render
  // ------------------------------------------------------------

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold text-text">
            Patients
          </h1>

          <p className="text-xs text-text-muted">
            Manage patient records for
            your hospital
          </p>
        </div>

        <button
          type="button"
          onClick={openCreateForm}
          className="flex items-center justify-center gap-2 rounded-lg bg-primary px-3.5 py-1.5 text-sm font-medium text-white hover:bg-primary-dark"
        >
          <Plus size={16} />
          Add Patient
        </button>
      </div>

      {noteWarning && (
        <div className="flex items-start justify-between gap-3 rounded-2xl border border-border bg-surface p-4 text-sm text-status-down shadow-sm">
          <div className="flex items-start gap-2">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <span>{noteWarning}</span>
          </div>

          <button
            type="button"
            onClick={() => setNoteWarning(null)}
            className="shrink-0 text-xs font-medium text-text-muted hover:text-text"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          label="Total Patients"
          value={totalPatients}
          icon={<Users size={18} />}
        />

        <StatCard
          label="Active Patients"
          value={activeCount}
          icon={<UserCheck size={18} />}
        />

        <StatCard
          label="AI Matches Generated"
          value={totalMatches}
          icon={<Sparkles size={18} />}
        />
      </div>

      {!isLoading && !loadError && patients.length > 0 && (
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
              title="Patients by diagnosis"
              data={countBy(patients, (patient) => patient.diagnosis, 5)}
            />
            <DistributionChart
              title="Age distribution"
              data={patientAgeBands(patients)}
            />
            <DistributionChart
              title="Patient status"
              data={countBy(patients, (patient) => patient.status)}
              variant="donut"
            />
          </div>
        </Suspense>
      )}

      {isLoading && (
        <div className="rounded-2xl border border-border bg-surface p-10 text-center text-sm text-text-muted shadow-sm">
          Loading patients...
        </div>
      )}

      {!isLoading &&
        loadError && (
          <div className="flex items-center gap-3 rounded-2xl border border-border bg-surface p-10 text-sm text-status-down shadow-sm">
            <AlertCircle size={18} />
            {loadError}
          </div>
        )}

      {!isLoading &&
        !loadError &&
        patients.length === 0 && (
          <div className="rounded-2xl border border-border bg-surface p-10 text-center shadow-sm">
            <p className="text-sm font-medium text-text">
              No patients yet
            </p>

            <p className="mt-1 text-sm text-text-muted">
              Add your first patient to
              start generating AI trial
              matches.
            </p>

            <button
              type="button"
              onClick={openCreateForm}
              className="mt-4 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-dark"
            >
              Add Patient
            </button>
          </div>
        )}

      {!isLoading &&
        !loadError &&
        patients.length > 0 && (
          <TableCard
            title={`Patients (${filteredPatients.length} of ${totalPatients})`}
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
                    onChange={(e) => {
                      setSearchTerm(e.target.value);
                      setPage(1);
                    }}
                    placeholder="Filter by name, MRN, diagnosis..."
                    className="w-52 rounded-lg border border-border bg-surface py-1.5 pl-9 pr-3 text-xs focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                </label>
                <select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="ALL">All statuses</option>
                  {[...new Set(patients.map((patient) => patient.status))].map(
                    (status) => (
                      <option key={status}>{status}</option>
                    )
                  )}
                </select>
                <select
                  aria-label="Filter by diagnosis"
                  value={diagnosisFilter}
                  onChange={(e) => {
                    setDiagnosisFilter(e.target.value);
                    setPage(1);
                  }}
                  className="max-w-44 rounded-lg border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="ALL">All diagnoses</option>
                  {diagnoses.map((diagnosis) => (
                    <option key={diagnosis}>{diagnosis}</option>
                  ))}
                </select>
                <select
                  aria-label="Filter by stage"
                  value={stageFilter}
                  onChange={(e) => {
                    setStageFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="ALL">All stages</option>
                  {stages.map((stage) => (
                    <option key={stage}>{stage}</option>
                  ))}
                </select>
                <select
                  aria-label="Sort patients"
                  value={sortOrder}
                  onChange={(e) => setSortOrder(e.target.value)}
                  className="rounded-lg border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="name">Sort: name</option>
                  <option value="age">Sort: age</option>
                  <option value="diagnosis">Sort: diagnosis</option>
                </select>
              </div>
            }
          >
            <table className="w-full min-w-[820px] text-left text-xs sm:text-sm">
              <thead className="sticky top-0 z-10 bg-surface">
                <tr className="text-[11px] uppercase text-text-muted">
                  <th className="px-4 py-2.5">
                    MRN
                  </th>

                  <th className="px-4 py-2.5">
                    Patient
                  </th>

                  <th className="px-4 py-2.5">
                    Age/Gender
                  </th>

                  <th className="px-4 py-2.5">
                    Diagnosis
                  </th>

                  <th className="px-4 py-2.5">
                    Stage
                  </th>

                  <th className="px-4 py-2.5">
                    Status
                  </th>

                  <th className="px-4 py-2.5">
                    Potential Matches
                  </th>

                  <th className="px-4 py-2.5 text-right">
                    Actions
                  </th>
                </tr>
              </thead>

              <tbody>
                {pagePatients.map((p) => (
                  <tr
                    key={p.id}
                    className="border-t border-border hover:bg-surface-alt/50"
                  >
                    <td className="px-4 py-2 text-text-muted">
                      {p.mrn}
                    </td>

                    <td className="px-4 py-2 font-medium text-text">
                      <button
                        type="button"
                        onClick={() => openDetail(p)}
                        className="rounded text-left hover:text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary"
                      >
                        {p.first_name} {p.last_name}
                      </button>
                    </td>

                    <td className="px-4 py-2 text-text-muted">
                      {p.age} /{" "}
                      {p.gender}
                    </td>

                    <td className="px-4 py-2 text-text-muted">
                      {p.diagnosis}
                    </td>

                    <td className="px-4 py-2 text-text-muted">
                      {p.stage ?? "—"}
                    </td>

                    <td className="px-4 py-2">
                      <span className="rounded-full bg-primary-bg px-2 py-0.5 text-xs font-medium text-primary-dark">
                        {p.status}
                      </span>
                    </td>

                    <td className="px-4 py-2">
                      <span
                        className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
                          p.match_count > 0
                            ? "bg-primary-bg text-primary-dark"
                            : "bg-surface-alt text-text-muted"
                        }`}
                      >
                        {p.match_count}
                      </span>
                    </td>

                    <td className="px-4 py-2">
                      <div className="flex justify-end gap-2">
                        <Link
                          to={`/matching?patientId=${encodeURIComponent(p.id)}`}
                          onClick={(event) => event.stopPropagation()}
                          title="Find matching trials"
                          aria-label={`Find matching trials for ${p.first_name} ${p.last_name}`}
                          className="rounded-lg p-1.5 text-primary hover:bg-primary-bg"
                        >
                          <ArrowUpRight size={16} />
                        </Link>
                        <button
                          type="button"
                          onClick={() =>
                            openDetail(p)
                          }
                          title="View"
                          className="rounded-lg p-1.5 text-text-muted hover:bg-surface-alt hover:text-primary"
                        >
                          <Eye size={16} />
                        </button>

                        <button
                          type="button"
                          onClick={() =>
                            openEditForm(p)
                          }
                          title="Edit"
                          className="rounded-lg p-1.5 text-text-muted hover:bg-surface-alt hover:text-primary"
                        >
                          <Pencil size={16} />
                        </button>

                        {canDelete && (
                          <button
                            type="button"
                            onClick={() =>
                              requestDelete(p)
                            }
                            title="Delete"
                            className="rounded-lg p-1.5 text-text-muted hover:bg-surface-alt hover:text-status-down"
                          >
                            <Trash2 size={16} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableCard>
        )}

      {!isLoading &&
        !loadError &&
        patients.length > 0 &&
        filteredPatients.length === 0 && (
          <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-text-muted">
            No patients match these filters. Clear a filter or search a different
            term.
          </p>
        )}

      {!isLoading && !loadError && filteredPatients.length > pageSize && (
        <div className="flex items-center justify-end gap-2 text-sm text-text-muted">
          <span>
            Page {safePage} of {pageCount}
          </span>
          <button
            type="button"
            aria-label="Previous page"
            disabled={safePage <= 1}
            onClick={() => setPage((current) => Math.max(1, current - 1))}
            className="rounded-lg border border-border bg-surface p-2 disabled:opacity-40"
          >
            <ChevronLeft size={16} />
          </button>
          <button
            type="button"
            aria-label="Next page"
            disabled={safePage >= pageCount}
            onClick={() =>
              setPage((current) => Math.min(pageCount, current + 1))
            }
            className="rounded-lg border border-border bg-surface p-2 disabled:opacity-40"
          >
            <ChevronRight size={16} />
          </button>
        </div>
      )}

      <PatientFormModal
        isOpen={formOpen}
        mode={formMode}
        patient={selectedPatient}
        isSubmitting={formSubmitting}
        errorMessage={formError}
        onClose={() =>
          setFormOpen(false)
        }
        onSubmitCreate={
          handleCreateSubmit
        }
        onSubmitEdit={
          handleEditSubmit
        }
      />

      <PatientDetailModal
        isOpen={detailOpen}
        patient={selectedPatient}
        notes={notes}
        matches={matches}
        notesLoading={notesLoading}
        notesError={notesError}
        isAddingNote={isAddingNote}
        addNoteError={addNoteError}
        onClose={() =>
          setDetailOpen(false)
        }
        onAddNote={handleAddNote}
        onEdit={() => {
          if (selectedPatient) {
            setDetailOpen(false);
            openEditForm(
              selectedPatient
            );
          }
        }}
      />

      <ConfirmDialog
        isOpen={
          deleteTarget !== null
        }
        title="Delete patient"
        message={
          deleteTarget
            ? `This will permanently delete ${deleteTarget.first_name} ${deleteTarget.last_name} (MRN ${deleteTarget.mrn}). This action cannot be undone.${
                deleteError
                  ? ` ${deleteError}`
                  : ""
              }`
            : ""
        }
        confirmLabel="Delete"
        isDanger
        isSubmitting={isDeleting}
        onConfirm={confirmDelete}
        onCancel={() =>
          setDeleteTarget(null)
        }
      />
    </div>
  );
}