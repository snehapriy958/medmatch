import axios from "axios";

export type HttpStatusMessages = Partial<Record<number, string>>;

/**
 * Extract a user-facing error message from an unknown thrown error (typically AxiosError).
 * Optionally reads FastAPI's `detail` string and applies per-status overrides before
 * falling back to the caller-supplied generic message.
 */
export function extractApiErrorMessage(
  err: unknown,
  fallback: string,
  statusMessages: HttpStatusMessages = {},
  includeDetail = true
): string {
  if (axios.isAxiosError(err)) {
    if (includeDetail) {
      const detail = (err.response?.data as { detail?: unknown } | undefined)?.detail;
      if (typeof detail === "string" && detail.trim()) {
        return detail;
      }
    }

    const status = err.response?.status;
    if (status !== undefined && statusMessages[status]) {
      return statusMessages[status] as string;
    }
  }

  return fallback;
}
