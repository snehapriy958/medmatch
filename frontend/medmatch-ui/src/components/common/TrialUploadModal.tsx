import { useEffect, useRef, useState, type ChangeEvent } from "react";
import axios from "axios";
import { UploadCloud, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import Modal from "./Modal";
import { getTrialUploadStatus, uploadTrialPdf } from "../../api/trialApi";
import type { TrialUploadResponse } from "../../types/trial";

interface TrialUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onQueued: () => void;
}

const TERMINAL_STATUSES = new Set(["SUCCESS", "FAILURE", "REVOKED"]);

export default function TrialUploadModal({
  isOpen,
  onClose,
  onQueued,
}: TrialUploadModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TrialUploadResponse | null>(null);
  const [taskStatus, setTaskStatus] = useState<string | null>(null);
  const [taskError, setTaskError] = useState<string | null>(null);
  const onQueuedRef = useRef(onQueued);

  useEffect(() => {
    onQueuedRef.current = onQueued;
  }, [onQueued]);

  useEffect(() => {
    if (!isOpen || !result?.task_id) {
      return;
    }

    const currentStatus = (taskStatus ?? result.status).toUpperCase();
    if (TERMINAL_STATUSES.has(currentStatus)) {
      return;
    }

    let cancelled = false;

    const timer = window.setTimeout(async () => {
      try {
        const statusRes = await getTrialUploadStatus(result.task_id);
        if (cancelled) {
          return;
        }
        setTaskStatus(statusRes.status);
        if (statusRes.error) {
          setTaskError(statusRes.error);
        }
        if (statusRes.status.toUpperCase() === "SUCCESS") {
          onQueuedRef.current();
        }
      } catch {
        // Keep polling on transient errors until user closes modal
      }
    }, 2000);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [isOpen, result, taskStatus]);

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const selected = e.target.files?.[0] ?? null;
    setError(null);
    setResult(null);
    setTaskStatus(null);
    setTaskError(null);
    if (selected && selected.type !== "application/pdf") {
      setError("Only PDF files are accepted.");
      setFile(null);
      return;
    }
    setFile(selected);
  }

  async function handleUpload() {
    if (!file) return;
    setIsUploading(true);
    setError(null);
    setTaskStatus(null);
    setTaskError(null);
    try {
      const res = await uploadTrialPdf(file);
      setResult(res);
      setTaskStatus(res.status);
      onQueued();
    } catch (err) {
      if (axios.isAxiosError(err) && err.response?.status === 415) {
        setError("Only PDF files are accepted.");
      } else {
        setError("Upload failed. Please try again.");
      }
    } finally {
      setIsUploading(false);
    }
  }

  function handleClose() {
    setFile(null);
    setResult(null);
    setError(null);
    setTaskStatus(null);
    setTaskError(null);
    onClose();
  }

  const displayStatus = taskStatus ?? result?.status ?? "queued";
  const normalizedStatus = displayStatus.toUpperCase();
  const isSuccess = normalizedStatus === "SUCCESS";
  const isFailure = normalizedStatus === "FAILURE" || normalizedStatus === "REVOKED";

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title="Upload Trial PDF" widthClassName="max-w-lg">
      <div className="space-y-4">
        {!result && (
          <>
            <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-border p-8 text-center hover:border-primary">
              <UploadCloud size={28} className="text-primary" />
              <span className="text-sm font-medium text-text">
                {file ? file.name : "Click to select a PDF"}
              </span>
              <span className="text-xs text-text-muted">PDF files only</span>
              <input
                type="file"
                accept="application/pdf"
                className="hidden"
                onChange={handleFileChange}
              />
            </label>

            {error && (
              <p className="flex items-center gap-2 text-sm text-status-down">
                <AlertCircle size={14} />
                {error}
              </p>
            )}

            <div className="flex justify-end gap-3">
              <button
                onClick={handleClose}
                className="rounded-lg border border-border px-4 py-2 text-sm font-medium text-text hover:bg-surface-alt"
              >
                Cancel
              </button>
              <button
                onClick={handleUpload}
                disabled={!file || isUploading}
                className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-dark disabled:opacity-60"
              >
                {isUploading ? "Uploading..." : "Upload"}
              </button>
            </div>
          </>
        )}

        {result && (
          <div className={`space-y-3 rounded-xl p-4 ${isFailure ? "bg-red-50" : "bg-primary-bg"}`}>
            <div className={`flex items-center gap-2 ${isFailure ? "text-status-down" : "text-primary-dark"}`}>
              {isSuccess ? (
                <CheckCircle2 size={18} />
              ) : isFailure ? (
                <AlertCircle size={18} />
              ) : (
                <Loader2 size={18} className="animate-spin" />
              )}
              <p className="text-sm font-medium">
                {isSuccess
                  ? "Trial PDF processed successfully"
                  : isFailure
                    ? "Trial PDF processing failed"
                    : "Processing trial PDF..."}
              </p>
            </div>
            <p className="text-xs text-text-muted">
              Task ID: <span className="font-mono">{result.task_id}</span> · Status:{" "}
              <span className="font-medium">{displayStatus}</span>
            </p>
            <p className="text-xs text-text-muted">
              {isSuccess
                ? "The trial and its eligibility criteria have been extracted and added to the list."
                : isFailure
                  ? (taskError ?? "Extraction failed in the background worker.")
                  : "Extraction is running in the background; this modal checks status automatically."}
            </p>
            <div className="flex justify-end">
              <button
                onClick={handleClose}
                className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-dark"
              >
                Done
              </button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
