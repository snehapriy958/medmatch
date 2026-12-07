import { useEffect, useMemo, useState, type FormEvent } from "react";
import axios from "axios";
import {
  ShieldAlert,
  AlertCircle,
  Search,
  User,
  Activity,
} from "lucide-react";

import { getRecentAuditLogs, getUserAuditLogs } from "../api/auditLogApi";
import { useAuth } from "../context/AuthContext";
import TableCard from "../components/common/TableCard";
import type { AuditLog } from "../types/auditLog";

const ADMIN_ROLES = ["SYSTEM_ADMIN", "HOSPITAL_ADMIN"];

function extractErrorMessage(
  err: unknown,
  fallback: string
): string {
  if (axios.isAxiosError(err)) {
    if (err.response?.status === 403) {
      return "You don't have permission to view audit logs.";
    }

    if (err.response?.status === 404) {
      return "No user found with that ID.";
    }
  }

  return fallback;
}

export default function AuditLogs() {
  const { user } = useAuth();

  const isAuthorized = user
    ? ADMIN_ROLES.includes(user.role)
    : false;

  const [mode, setMode] = useState<"recent" | "user">("recent");
  const [lookupUserId, setLookupUserId] = useState<string>("");
  const [inputValue, setInputValue] = useState<string>("");
  const [actionFilter, setActionFilter] = useState<string>("ALL");

  const [logs, setLogs] = useState<AuditLog[]>([]);

  /*
   * If an authorized user already exists when this page mounts,
   * the first API request is expected immediately.
   */
  const [isLoading, setIsLoading] = useState<boolean>(
    Boolean(isAuthorized)
  );

  const [loadError, setLoadError] = useState<string | null>(
    null
  );

  /*
   * Load recent audit logs across hospital/system or logs for a specific user.
   */
  useEffect(() => {
    if (!isAuthorized) {
      return;
    }

    if (mode === "user" && !lookupUserId) {
      return;
    }

    let cancelled = false;

    const request =
      mode === "recent"
        ? getRecentAuditLogs()
        : getUserAuditLogs(lookupUserId);

    request
      .then((result) => {
        if (cancelled) {
          return;
        }

        setLogs(result);
        setLoadError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }

        setLogs([]);
        setLoadError(
          extractErrorMessage(
            err,
            "Could not load audit logs."
          )
        );
      })
      .finally(() => {
        if (cancelled) {
          return;
        }

        setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isAuthorized, mode, lookupUserId]);

  const availableActions = useMemo(() => {
    const unique = new Set(logs.map((l) => l.action));
    return ["ALL", ...Array.from(unique).sort()];
  }, [logs]);

  const visibleLogs = useMemo(() => {
    if (actionFilter === "ALL") {
      return logs;
    }
    return logs.filter((l) => l.action === actionFilter);
  }, [logs, actionFilter]);

  function showAllRecent() {
    setMode("recent");
    setInputValue("");
    setLookupUserId("");
    setActionFilter("ALL");
    setIsLoading(true);
    setLoadError(null);
    setLogs([]);
  }

  function handleLookupSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();

    const trimmed = inputValue.trim();

    if (!trimmed) {
      showAllRecent();
      return;
    }

    setMode("user");
    setActionFilter("ALL");
    setIsLoading(true);
    setLoadError(null);
    setLogs([]);

    setLookupUserId(trimmed);
  }

  function viewUser(userId: string) {
    const trimmed = userId.trim();

    if (!trimmed) {
      return;
    }

    setMode("user");
    setInputValue(trimmed);
    setActionFilter("ALL");
    setIsLoading(true);
    setLoadError(null);
    setLogs([]);

    setLookupUserId(trimmed);
  }

  if (!isAuthorized) {
    return (
      <div className="flex items-start gap-3 rounded-2xl border border-border bg-surface p-10 shadow-sm">
        <ShieldAlert
          size={20}
          className="mt-0.5 shrink-0 text-status-down"
        />

        <div>
          <p className="text-sm font-medium text-text">
            You don't have access to Audit Logs
          </p>

          <p className="mt-1 text-sm text-text-muted">
            This page requires the System Administrator or
            Hospital Administrator role.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Page heading */}
      <div>
        <h1 className="text-xl font-semibold text-text">
          Audit Logs
        </h1>

        <p className="text-xs text-text-muted">
          Showing newest-first audit activity across authentication, clinical trials, patients, and AI eligibility evaluations.
        </p>
      </div>

      {/* User lookup & filters */}
      <form
        onSubmit={handleLookupSubmit}
        className="flex flex-wrap items-end gap-2.5 rounded-2xl border border-border bg-surface p-3.5 shadow-sm"
      >
        <div className="min-w-[240px] flex-1">
          <label
            htmlFor="audit-user-id"
            className="mb-1 block text-xs font-medium text-text"
          >
            Filter by User ID
          </label>

          <input
            id="audit-user-id"
            name="audit-user-id"
            value={inputValue}
            onChange={(e) =>
              setInputValue(e.target.value)
            }
            placeholder="Paste User UUID or leave empty for all recent"
            autoComplete="off"
            className="w-full rounded-lg border border-border px-3 py-2 font-mono text-xs focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>

        <div>
          <label
            htmlFor="audit-action-filter"
            className="mb-1 block text-xs font-medium text-text"
          >
            Action
          </label>
          <select
            id="audit-action-filter"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="rounded-lg border border-border bg-surface px-3 py-2 text-xs text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          >
            {availableActions.map((act) => (
              <option key={act} value={act}>
                {act === "ALL" ? "All Actions" : act}
              </option>
            ))}
          </select>
        </div>

        <button
          type="submit"
          className="flex items-center gap-1.5 rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-primary-dark"
        >
          <Search size={14} />
          Look up
        </button>

        <button
          type="button"
          onClick={showAllRecent}
          className={`flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium ${
            mode === "recent"
              ? "border-primary bg-primary-bg text-primary-dark"
              : "border-border text-text hover:bg-surface-alt"
          }`}
        >
          <Activity size={14} />
          All recent
        </button>

        {user && (
          <button
            type="button"
            onClick={() => viewUser(user.id)}
            className={`flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium ${
              mode === "user" && lookupUserId === user.id
                ? "border-primary bg-primary-bg text-primary-dark"
                : "border-border text-text hover:bg-surface-alt"
            }`}
          >
            <User size={14} />
            My own logs
          </button>
        )}
      </form>

      {/* Loading */}
      {isLoading && (
        <div className="rounded-2xl border border-border bg-surface p-10 text-center text-sm text-text-muted shadow-sm">
          Loading audit logs...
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
        visibleLogs.length === 0 && (
          <div className="rounded-2xl border border-border bg-surface p-10 text-center shadow-sm">
            <p className="text-sm font-medium text-text">
              No audit log entries
            </p>

            <p className="mt-1 text-sm text-text-muted">
              No matching audit entries recorded for this filter.
            </p>
          </div>
        )}

      {/* Audit table */}
      {!isLoading &&
        !loadError &&
        visibleLogs.length > 0 && (
          <TableCard
            title={`Audit Log Entries (${visibleLogs.length})`}
            bodyClassName="max-h-[calc(100vh-300px)] overflow-auto"
          >
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="sticky top-0 bg-surface-alt">
                <tr className="text-xs uppercase text-text-muted">
                  <th className="px-3.5 py-2">
                    Timestamp
                  </th>

                  <th className="px-3.5 py-2">
                    Action
                  </th>

                  <th className="px-3.5 py-2">
                    Resource
                  </th>

                  <th className="px-3.5 py-2">
                    Performed By
                  </th>

                  <th className="px-3.5 py-2">
                    IP Address
                  </th>

                  <th className="px-3.5 py-2">
                    Details
                  </th>
                </tr>
              </thead>

              <tbody>
                {visibleLogs.map((log) => (
                  <tr
                    key={log.id}
                    className="border-t border-border align-top hover:bg-surface-alt/50"
                  >
                    <td className="whitespace-nowrap px-3.5 py-2 text-xs text-text-muted">
                      {new Date(
                        log.createdAt
                      ).toLocaleString()}
                    </td>

                    <td className="px-3.5 py-2">
                      <span className="rounded-full bg-surface-alt px-2 py-0.5 text-xs font-medium text-text">
                        {log.action}
                      </span>
                    </td>

                    <td className="px-3.5 py-2 text-text-muted">
                      <p className="text-xs font-medium text-text">
                        {log.resourceType}
                      </p>

                      <p className="font-mono text-xs text-text-muted">
                        {log.resourceId ?? "—"}
                      </p>
                    </td>

                    <td className="px-3.5 py-2">
                      {log.performedById ? (
                        <button
                          type="button"
                          onClick={() =>
                            viewUser(log.performedById)
                          }
                          title="View this user's audit history"
                          className="font-mono text-xs text-primary hover:underline"
                        >
                          {log.performedById}
                        </button>
                      ) : (
                        <span className="text-xs text-text-muted">System</span>
                      )}
                    </td>

                    <td className="px-3.5 py-2 text-xs text-text-muted">
                      {log.ipAddress || "—"}
                    </td>

                    <td className="max-w-xs whitespace-pre-wrap break-words px-3.5 py-2 text-xs text-text-muted">
                      {log.details}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableCard>
        )}
    </div>
  );
}