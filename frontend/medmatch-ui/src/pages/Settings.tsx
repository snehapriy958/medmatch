import { useEffect, useState, type FormEvent } from "react";
import axios from "axios";
import {
  CheckCircle2,
  KeyRound,
  Plus,
  Save,
  Trash2,
  User,
  Users,
} from "lucide-react";

import {
  createHospitalUser,
  deleteHospitalUser,
  getHospitalById,
  listHospitals,
  listUsersByHospital,
  updateCurrentUser,
} from "../api/authApi";
import { useAuth } from "../context/AuthContext";
import type {
  CurrentUser,
  HospitalSummary,
  UserRole,
} from "../types/auth";

const ASSIGNABLE_ROLES: UserRole[] = [
  "PHYSICIAN",
  "RESEARCH_COORDINATOR",
  "HOSPITAL_ADMIN",
  "TRIAL_SPONSOR",
  "PATIENT",
];

function extractAuthError(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const msg = err.response?.data?.message ?? err.response?.data?.detail;
    if (typeof msg === "string" && msg.trim()) {
      return msg;
    }
  }
  return fallback;
}

export default function Settings() {
  const { user, refreshUser } = useAuth();

  const isSystemAdmin = user?.role === "SYSTEM_ADMIN";
  const isAdmin =
    user?.role === "SYSTEM_ADMIN" || user?.role === "HOSPITAL_ADMIN";

  // ── Profile & security state ──────────────────────────────────────────
  const [firstName, setFirstName] = useState(user?.firstName ?? "");
  const [lastName, setLastName] = useState(user?.lastName ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");

  const [showPasswordFields, setShowPasswordFields] = useState(false);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [savingProfile, setSavingProfile] = useState(false);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);

  // ── Hospital & User management state (admins only) ────────────────────
  const [hospitals, setHospitals] = useState<HospitalSummary[]>([]);
  const [selectedHospitalId, setSelectedHospitalId] = useState(
    user?.hospitalId ?? ""
  );
  const [hospitalUsers, setHospitalUsers] = useState<CurrentUser[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(Boolean(isAdmin));
  const [usersError, setUsersError] = useState<string | null>(null);

  const [showAddUser, setShowAddUser] = useState(false);
  const [newUserFirstName, setNewUserFirstName] = useState("");
  const [newUserLastName, setNewUserLastName] = useState("");
  const [newUserEmail, setNewUserEmail] = useState("");
  const [newUserPhone, setNewUserPhone] = useState("");
  const [newUserRole, setNewUserRole] = useState<UserRole>("PHYSICIAN");
  const [newUserPassword, setNewUserPassword] = useState("");
  const [creatingUser, setCreatingUser] = useState(false);
  const [userActionNotice, setUserActionNotice] = useState<string | null>(null);
  const [userActionError, setUserActionError] = useState<string | null>(null);

  // Load hospitals list (SYSTEM_ADMIN) or current hospital info (HOSPITAL_ADMIN)
  useEffect(() => {
    if (!user || !isAdmin) {
      return;
    }

    let cancelled = false;
    const req = isSystemAdmin
      ? listHospitals()
      : getHospitalById(user.hospitalId).then((h) => [h]);

    req
      .then((list) => {
        if (!cancelled) {
          setHospitals(list);
        }
      })
      .catch(() => {
        // Non-fatal: table still loads using user.hospitalId
      });

    return () => {
      cancelled = true;
    };
  }, [user, isAdmin, isSystemAdmin]);

  // Load users for the active hospital
  useEffect(() => {
    if (!isAdmin || !selectedHospitalId) {
      return;
    }

    let cancelled = false;

    listUsersByHospital(selectedHospitalId)
      .then((roster) => {
        if (!cancelled) {
          setHospitalUsers(roster);
          setUsersError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setUsersError(
            extractAuthError(err, "Could not load hospital users.")
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingUsers(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [isAdmin, selectedHospitalId]);

  async function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    setProfileSuccess(null);
    setProfileError(null);

    if (!firstName.trim() || !lastName.trim()) {
      setProfileError("First name and last name are required.");
      return;
    }

    if (showPasswordFields && (newPassword || currentPassword || confirmPassword)) {
      if (!currentPassword) {
        setProfileError("Enter your current password to change your password.");
        return;
      }
      if (newPassword.trim().length < 8) {
        setProfileError("New password must be at least 8 characters.");
        return;
      }
      if (newPassword !== confirmPassword) {
        setProfileError("New password and confirmation do not match.");
        return;
      }
    }

    setSavingProfile(true);
    try {
      await updateCurrentUser({
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        phone: phone.trim() || undefined,
        ...(showPasswordFields && newPassword
          ? { currentPassword, newPassword: newPassword.trim() }
          : {}),
      });
      await refreshUser();
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setShowPasswordFields(false);
      setProfileSuccess("Profile changes saved.");
    } catch (err) {
      setProfileError(extractAuthError(err, "Failed to update profile."));
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleCreateUser(e: FormEvent) {
    e.preventDefault();
    setUserActionNotice(null);
    setUserActionError(null);

    if (newUserPassword.trim().length < 8) {
      setUserActionError("Password must be at least 8 characters.");
      return;
    }

    setCreatingUser(true);
    try {
      const created = await createHospitalUser({
        firstName: newUserFirstName.trim(),
        lastName: newUserLastName.trim(),
        email: newUserEmail.trim(),
        password: newUserPassword.trim(),
        phone: newUserPhone.trim() || undefined,
        hospitalId: selectedHospitalId,
        role: newUserRole,
      });
      setHospitalUsers((prev) => [...prev, created]);
      setNewUserFirstName("");
      setNewUserLastName("");
      setNewUserEmail("");
      setNewUserPhone("");
      setNewUserPassword("");
      setShowAddUser(false);
      setUserActionNotice(`Added ${created.email} (${created.role}).`);
    } catch (err) {
      setUserActionError(extractAuthError(err, "Failed to create user."));
    } finally {
      setCreatingUser(false);
    }
  }

  async function handleDeleteUser(target: CurrentUser) {
    if (!window.confirm(`Delete user ${target.email}?`)) {
      return;
    }
    setUserActionNotice(null);
    setUserActionError(null);

    try {
      await deleteHospitalUser(target.id);
      setHospitalUsers((prev) => prev.filter((u) => u.id !== target.id));
      setUserActionNotice(`Removed ${target.email}.`);
    } catch (err) {
      setUserActionError(extractAuthError(err, "Failed to delete user."));
    }
  }

  const activeHospital = hospitals.find((h) => h.id === selectedHospitalId);
  const userHospital = hospitals.find((h) => h.id === user?.hospitalId);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-text">Settings</h1>
        <p className="text-xs text-text-muted">
          Manage your profile, password, and{isAdmin ? " hospital user accounts." : " account details."}
        </p>
      </div>

      {user && (
        <div
          className={`grid grid-cols-1 gap-4 ${
            isAdmin ? "lg:grid-cols-12" : "max-w-2xl"
          }`}
        >
          {/* Profile & Security Card */}
          <form
            onSubmit={handleSaveProfile}
            className={`rounded-2xl border border-border bg-surface p-4 shadow-sm ${
              isAdmin ? "lg:col-span-5" : ""
            }`}
          >
            <div className="mb-3 flex items-center justify-between border-b border-border pb-2.5">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-bg text-primary">
                  <User size={16} />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-text">
                    Profile & Security
                  </h2>
                  <p className="text-xs text-text-muted">
                    {user.role.replaceAll("_", " ")} · {user.status}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  setShowPasswordFields((prev) => !prev);
                  setProfileError(null);
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-1 text-xs font-medium text-text hover:bg-surface-alt"
              >
                <KeyRound size={13} />
                {showPasswordFields ? "Hide Password" : "Change Password"}
              </button>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-text-muted">
                  First name
                </label>
                <input
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  required
                  className="w-full rounded-lg border border-border px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-text-muted">
                  Last name
                </label>
                <input
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  required
                  className="w-full rounded-lg border border-border px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-text-muted">
                  Email
                </label>
                <input
                  value={user.email}
                  disabled
                  className="w-full rounded-lg border border-border bg-surface-alt px-3 py-1.5 text-sm text-text-muted"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-text-muted">
                  Phone
                </label>
                <input
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="Optional phone"
                  className="w-full rounded-lg border border-border px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>

              <div className="sm:col-span-2">
                <p className="text-xs text-text-muted">
                  Hospital:{" "}
                  <span className="font-medium text-text">
                    {userHospital
                      ? `${userHospital.name} (${userHospital.code})`
                      : user.hospitalId}
                  </span>
                </p>
              </div>
            </div>

            {showPasswordFields && (
              <div className="mt-3 space-y-2.5 border-t border-border pt-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-text-muted">
                    Current password
                  </label>
                  <input
                    type="password"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    className="w-full rounded-lg border border-border px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                </div>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-text-muted">
                      New password (min 8)
                    </label>
                    <input
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="w-full rounded-lg border border-border px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-text-muted">
                      Confirm new password
                    </label>
                    <input
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      className="w-full rounded-lg border border-border px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                    />
                  </div>
                </div>
              </div>
            )}

            {profileError && (
              <p className="mt-2.5 rounded-lg bg-red-50 px-3 py-1.5 text-xs text-status-down">
                {profileError}
              </p>
            )}

            {profileSuccess && (
              <p className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">
                <CheckCircle2 size={14} />
                {profileSuccess}
              </p>
            )}

            <div className="mt-3 flex justify-end">
              <button
                type="submit"
                disabled={savingProfile}
                className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-primary-dark disabled:opacity-60"
              >
                <Save size={14} />
                {savingProfile ? "Saving..." : "Save Changes"}
              </button>
            </div>
          </form>

          {/* Admin User Management Card */}
          {isAdmin && (
            <div className="rounded-2xl border border-border bg-surface p-4 shadow-sm lg:col-span-7">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2.5">
                <div className="flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-bg text-primary">
                    <Users size={16} />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-text">
                      Hospital Users ({hospitalUsers.length})
                    </h2>
                    <p className="text-xs text-text-muted">
                      {activeHospital
                        ? `${activeHospital.name} (${activeHospital.code})`
                        : "Active hospital roster"}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {isSystemAdmin && hospitals.length > 0 && (
                    <select
                      aria-label="Select hospital"
                      value={selectedHospitalId}
                      onChange={(e) => {
                        setLoadingUsers(true);
                        setSelectedHospitalId(e.target.value);
                        setUserActionNotice(null);
                        setUserActionError(null);
                      }}
                      className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                    >
                      {hospitals.map((h) => (
                        <option key={h.id} value={h.id}>
                          {h.name} ({h.code})
                        </option>
                      ))}
                    </select>
                  )}

                  <button
                    type="button"
                    onClick={() => {
                      setShowAddUser((prev) => !prev);
                      setUserActionError(null);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-white hover:bg-primary-dark"
                  >
                    <Plus size={14} />
                    {showAddUser ? "Cancel" : "Add User"}
                  </button>
                </div>
              </div>

              {showAddUser && (
                <form
                  onSubmit={handleCreateUser}
                  className="mb-3 grid grid-cols-1 gap-2 rounded-xl border border-border bg-surface-alt p-3 sm:grid-cols-3"
                >
                  <input
                    placeholder="First name *"
                    required
                    value={newUserFirstName}
                    onChange={(e) => setNewUserFirstName(e.target.value)}
                    className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs focus:border-primary focus:outline-none"
                  />
                  <input
                    placeholder="Last name *"
                    required
                    value={newUserLastName}
                    onChange={(e) => setNewUserLastName(e.target.value)}
                    className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs focus:border-primary focus:outline-none"
                  />
                  <input
                    type="email"
                    placeholder="Email *"
                    required
                    value={newUserEmail}
                    onChange={(e) => setNewUserEmail(e.target.value)}
                    className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs focus:border-primary focus:outline-none"
                  />
                  <input
                    placeholder="Phone (optional)"
                    value={newUserPhone}
                    onChange={(e) => setNewUserPhone(e.target.value)}
                    className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs focus:border-primary focus:outline-none"
                  />
                  <select
                    value={newUserRole}
                    onChange={(e) => setNewUserRole(e.target.value as UserRole)}
                    className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs focus:border-primary focus:outline-none"
                  >
                    {ASSIGNABLE_ROLES.map((r) => (
                      <option key={r} value={r}>
                        {r.replaceAll("_", " ")}
                      </option>
                    ))}
                  </select>
                  <div className="flex gap-2">
                    <input
                      type="password"
                      placeholder="Password (min 8) *"
                      required
                      value={newUserPassword}
                      onChange={(e) => setNewUserPassword(e.target.value)}
                      className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs focus:border-primary focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={creatingUser}
                      className="rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-white hover:bg-primary-dark disabled:opacity-60"
                    >
                      {creatingUser ? "..." : "Create"}
                    </button>
                  </div>
                </form>
              )}

              {userActionError && (
                <p className="mb-2 rounded-lg bg-red-50 px-3 py-1.5 text-xs text-status-down">
                  {userActionError}
                </p>
              )}
              {userActionNotice && (
                <p className="mb-2 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">
                  {userActionNotice}
                </p>
              )}

              {loadingUsers ? (
                <p className="py-6 text-center text-xs text-text-muted">
                  Loading hospital users...
                </p>
              ) : usersError ? (
                <p className="py-6 text-center text-xs text-status-down">
                  {usersError}
                </p>
              ) : (
                <div className="max-h-[calc(100vh-310px)] overflow-auto rounded-xl border border-border">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-surface-alt text-text-muted uppercase">
                      <tr>
                        <th className="px-3 py-2">Name</th>
                        <th className="px-3 py-2">Email</th>
                        <th className="px-3 py-2">Role</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {hospitalUsers.map((u) => (
                        <tr key={u.id} className="hover:bg-surface-alt/50">
                          <td className="px-3 py-2 font-medium text-text">
                            {u.firstName} {u.lastName}
                          </td>
                          <td className="px-3 py-2 font-mono text-text-muted">
                            {u.email}
                          </td>
                          <td className="px-3 py-2">
                            <span className="rounded-full bg-primary-bg px-2 py-0.5 text-[11px] font-medium text-primary-dark">
                              {u.role.replaceAll("_", " ")}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-text-muted">
                            {u.status}
                          </td>
                          <td className="px-3 py-2 text-right">
                            <button
                              type="button"
                              disabled={u.id === user.id}
                              onClick={() => handleDeleteUser(u)}
                              title={
                                u.id === user.id
                                  ? "Cannot delete your own active account"
                                  : "Remove user"
                              }
                              className="inline-flex items-center rounded p-1 text-text-muted hover:bg-red-50 hover:text-status-down disabled:opacity-30"
                            >
                              <Trash2 size={14} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
