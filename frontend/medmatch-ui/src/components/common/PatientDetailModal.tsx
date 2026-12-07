import { useState } from "react";
import { Sparkles, Phone, Mail, Calendar, CheckCircle2, HelpCircle, XCircle } from "lucide-react";

import Modal from "./Modal";
import type { PatientResponse, PatientNote, PatientMatch } from "../../types/patient";

interface PatientDetailModalProps {
  isOpen: boolean;
  patient: PatientResponse | null;
  notes: PatientNote[];
  matches: PatientMatch[];
  notesLoading: boolean;
  notesError: string | null;
  isAddingNote: boolean;
  addNoteError: string | null;
  onClose: () => void;
  onAddNote: (note: string) => void;
  onEdit: () => void;
}

const matchBadgeStyle: Record<string, { badge: string; icon: typeof CheckCircle2 }> = {
  Eligible: { badge: "bg-primary-bg text-primary-dark", icon: CheckCircle2 },
  "Possibly Eligible": { badge: "bg-amber-100 text-amber-700", icon: HelpCircle },
  "Not Eligible": { badge: "bg-red-50 text-status-down", icon: XCircle },
};

export default function PatientDetailModal({
  isOpen,
  patient,
  notes,
  matches,
  notesLoading,
  notesError,
  isAddingNote,
  addNoteError,
  onClose,
  onAddNote,
  onEdit,
}: PatientDetailModalProps) {
  const [noteText, setNoteText] = useState("");

  if (!patient) {
    return null;
  }

  const trimmed = noteText.trim();
  const noteTooShort = trimmed.length > 0 && trimmed.length < 10;

  function handleAddNote() {
    if (trimmed.length < 10 || isAddingNote) {
      return;
    }
    onAddNote(trimmed);
    setNoteText("");
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`${patient.first_name} ${patient.last_name}`}
      widthClassName="max-w-4xl"
    >
      <div className="space-y-4">
        {/* Status & Key Metadata */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-primary-bg px-2.5 py-0.5 text-xs font-medium text-primary-dark">
              {patient.status}
            </span>
            <span className="rounded-full bg-surface-alt px-2.5 py-0.5 text-xs font-medium text-text-muted">
              MRN: {patient.mrn}
            </span>
            <span className="flex items-center gap-1 rounded-full bg-primary-bg px-2.5 py-0.5 text-xs font-medium text-primary-dark">
              <Sparkles size={12} />
              {patient.match_count} potential {patient.match_count === 1 ? "match" : "matches"}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-text-muted">
            <span className="flex items-center gap-1">
              <Phone size={12} />
              {patient.phone ?? "No phone"}
            </span>
            <span className="flex items-center gap-1">
              <Mail size={12} />
              {patient.email ?? "No email"}
            </span>
            <span className="flex items-center gap-1">
              <Calendar size={12} />
              {new Date(patient.updated_at).toLocaleDateString()}
            </span>
          </div>
        </div>

        {/* Demographics */}
        <div className="grid grid-cols-2 gap-3 rounded-xl bg-surface-alt p-3 text-sm sm:grid-cols-5">
          <Detail label="Age" value={String(patient.age)} />
          <Detail label="Gender" value={patient.gender} />
          <Detail label="Diagnosis" value={patient.diagnosis} />
          <Detail label="Cancer type" value={patient.cancer_type ?? "—"} />
          <Detail label="Stage" value={patient.stage ?? "—"} />
        </div>

        {/* Two-column body: Matched Clinical Trials & Clinical Notes */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {/* Matched Trials */}
          <div className="flex flex-col rounded-xl border border-border p-3.5">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-text">
                Evaluated Clinical Trials ({matches.length})
              </h3>
            </div>

            {notesLoading ? (
              <p className="text-xs text-text-muted">Loading matches...</p>
            ) : matches.length === 0 ? (
              <p className="text-xs text-text-muted">
                No evaluated trial matches yet. Run AI Matching (Evaluate) with this patient selected to record trial matches.
              </p>
            ) : (
              <ul className="max-h-64 space-y-2 overflow-y-auto pr-1">
                {matches.map((match) => {
                  const style = matchBadgeStyle[match.overall_status] ?? matchBadgeStyle["Possibly Eligible"];
                  const Icon = style.icon;
                  return (
                    <li
                      key={match.id}
                      className="rounded-lg border border-border bg-surface-alt p-2.5 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-semibold text-text">
                          {match.trial_title ?? match.trial_id}
                        </p>
                        <span
                          className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${style.badge}`}
                        >
                          <Icon size={11} />
                          {match.overall_status}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-text-muted">
                        {match.trial_condition ?? "General"}
                        {match.trial_phase ? ` · ${match.trial_phase}` : ""}
                        {" · "}Confidence: {(match.confidence * 100).toFixed(0)}%
                      </p>
                      <p className="mt-1 line-clamp-2 text-text-muted">{match.explanation}</p>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {/* Clinical Notes */}
          <div className="flex flex-col rounded-xl border border-border p-3.5">
            <h3 className="mb-2 text-sm font-semibold text-text">
              Clinical Notes ({notes.length})
            </h3>

            {notesLoading && <p className="text-xs text-text-muted">Loading notes...</p>}
            {notesError && <p className="text-xs text-status-down">{notesError}</p>}

            {!notesLoading && !notesError && notes.length === 0 && (
              <p className="mb-2 text-xs text-text-muted">No notes yet for this patient.</p>
            )}

            {!notesLoading && notes.length > 0 && (
              <ul className="mb-3 max-h-36 space-y-2 overflow-y-auto pr-1">
                {notes.map((note) => (
                  <li key={note.id} className="rounded-lg bg-surface-alt p-2.5 text-xs">
                    <p className="text-text">{note.note}</p>
                    <p className="mt-1 text-[11px] text-text-muted">
                      {new Date(note.created_at).toLocaleString()}
                    </p>
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-auto space-y-2">
              <textarea
                value={noteText}
                onChange={(event) => setNoteText(event.target.value)}
                rows={2}
                placeholder="Add a clinical note (minimum 10 characters)..."
                className="w-full rounded-lg border border-border px-3 py-1.5 text-xs focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />

              {noteTooShort && (
                <p className="text-xs text-status-down">Note must be at least 10 characters.</p>
              )}
              {addNoteError && <p className="text-xs text-status-down">{addNoteError}</p>}

              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={handleAddNote}
                  disabled={isAddingNote || trimmed.length < 10}
                  className="rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-white hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {isAddingNote ? "Adding..." : "Add note"}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Footer actions */}
        <div className="flex justify-end gap-2 border-t border-border pt-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-border px-3.5 py-1.5 text-sm font-medium text-text hover:bg-surface-alt"
          >
            Close
          </button>
          <button
            type="button"
            onClick={onEdit}
            className="rounded-lg bg-primary px-3.5 py-1.5 text-sm font-medium text-white hover:bg-primary-dark"
          >
            Edit patient
          </button>
        </div>
      </div>
    </Modal>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[11px] text-text-muted">{label}</p>
      <p className="font-medium text-text">{value}</p>
    </div>
  );
}
