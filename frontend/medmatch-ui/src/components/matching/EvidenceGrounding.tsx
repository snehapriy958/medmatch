import type { CriterionVerdict } from "../../types/matching";

export default function EvidenceGrounding({
  sourceNote,
  sourceNoteId,
  verdicts,
}: {
  sourceNote: string;
  sourceNoteId: string;
  verdicts: CriterionVerdict[];
}) {
  if (!sourceNote || verdicts.length === 0) return null;

  const quotes = verdicts
    .filter((item) => item.grounded && item.evidence_quote && (!item.note_id || item.note_id === sourceNoteId))
    .map((item) => item.evidence_quote!.trim())
    .filter(Boolean)
    .sort((a, b) => b.length - a.length);

  return (
    <section className="rounded-lg border border-border bg-surface-alt p-2.5">
      <h3 className="mb-1 text-xs font-semibold text-text">Criterion evidence</h3>
      <ul className="mb-2 space-y-1 text-xs text-text-muted">
        {verdicts.map((item, index) => (
          <li key={`${item.criterion}-${index}`}>
            <span className="font-medium text-text">{item.criterion}</span>
            {" · "}{item.verdict}
            {item.grounded && item.evidence_quote ? (
              <span className="ml-1">“{item.evidence_quote}”</span>
            ) : (
              <span className="ml-1 text-status-unknown">Evidence not grounded</span>
            )}
          </li>
        ))}
      </ul>
      <h4 className="mb-1 text-xs font-semibold text-text">Source note</h4>
      <p className="max-h-40 overflow-y-auto whitespace-pre-wrap text-xs text-text-muted">
        {renderEvidenceHighlights(sourceNote, quotes)}
      </p>
    </section>
  );
}

function renderEvidenceHighlights(note: string, quotes: string[]) {
  if (quotes.length === 0) return note;
  const alternatives = quotes
    .map((quote) => quote.split(/\s+/).map(escapeRegex).join("\\s+"))
    .join("|");
  const parts = note.split(new RegExp(`(${alternatives})`, "g"));
  return parts.map((part, index) => {
    const normalizedPart = part.replace(/\s+/g, " ").trim();
    const highlighted = quotes.some((quote) => quote.replace(/\s+/g, " ").trim() === normalizedPart);
    return highlighted ? (
      <mark key={index} className="rounded bg-amber-200 px-0.5 text-amber-950">
        {part}
      </mark>
    ) : (
      <span key={index}>{part}</span>
    );
  });
}

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
