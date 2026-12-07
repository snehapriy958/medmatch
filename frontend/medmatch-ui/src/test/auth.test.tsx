import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import ProtectedRoute from "../auth/ProtectedRoute";
import Sidebar from "../components/layout/Sidebar";
import { AuthProvider, useAuth } from "../context/AuthContext";
import * as authApi from "../api/authApi";
import type { CurrentUser } from "../types/auth";

vi.mock("../api/authApi", () => ({
  login: vi.fn(),
  getCurrentUser: vi.fn(),
}));

const MOCK_PHYSICIAN: CurrentUser = {
  id: "u-phys-1",
  firstName: "Priya",
  lastName: "Sharma",
  email: "priya@testhosp.org",
  phone: "555-0101",
  role: "PHYSICIAN",
  hospitalId: "hosp-1",
  status: "ACTIVE",
  enabled: true,
};

const MOCK_HOSPITAL_ADMIN: CurrentUser = {
  id: "u-admin-1",
  firstName: "Arjun",
  lastName: "Mehta",
  email: "admin@testhosp.org",
  phone: "555-0100",
  role: "HOSPITAL_ADMIN",
  hospitalId: "hosp-1",
  status: "ACTIVE",
  enabled: true,
};

function TestSessionControls() {
  const { user, logout } = useAuth();
  return (
    <div>
      <span data-testid="auth-user">{user?.email ?? "anonymous"}</span>
      <button type="button" onClick={logout}>
        Log out
      </button>
    </div>
  );
}

describe("Authentication and Role-Based Authorization", () => {
  it("redirects unauthenticated users to /login when accessing a protected route", () => {
    render(
      <MemoryRouter initialEntries={["/patients"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Page</div>} />
            <Route
              path="/patients"
              element={
                <ProtectedRoute route="/patients">
                  <div>Patients Content</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByText("Login Page")).toBeInTheDocument();
    expect(screen.queryByText("Patients Content")).not.toBeInTheDocument();
  });

  it("restores authenticated session when stored token is valid", async () => {
    localStorage.setItem("medmatch_access_token", "valid-synthetic-token");
    vi.mocked(authApi.getCurrentUser).mockResolvedValueOnce(MOCK_HOSPITAL_ADMIN);

    render(
      <MemoryRouter initialEntries={["/audit"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Page</div>} />
            <Route
              path="/audit"
              element={
                <ProtectedRoute route="/audit">
                  <div>Hospital Admin Audit View</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Hospital Admin Audit View")).toBeInTheDocument();
  });

  it("clears token and redirects to /login when stored session token is expired or invalid", async () => {
    localStorage.setItem("medmatch_access_token", "expired-synthetic-token");
    vi.mocked(authApi.getCurrentUser).mockRejectedValueOnce(new Error("401 Unauthorized"));

    render(
      <MemoryRouter initialEntries={["/patients"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Page</div>} />
            <Route
              path="/patients"
              element={
                <ProtectedRoute route="/patients">
                  <div>Patients Content</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Login Page")).toBeInTheDocument();
    expect(localStorage.getItem("medmatch_access_token")).toBeNull();
  });

  it("denies unauthorized role access to /audit and redirects to fallback dashboard", async () => {
    localStorage.setItem("medmatch_access_token", "valid-physician-token");
    vi.mocked(authApi.getCurrentUser).mockResolvedValueOnce(MOCK_PHYSICIAN);

    render(
      <MemoryRouter initialEntries={["/audit"]}>
        <AuthProvider>
          <Routes>
            <Route path="/" element={<div>Dashboard Fallback</div>} />
            <Route
              path="/audit"
              element={
                <ProtectedRoute route="/audit">
                  <div>Restricted Audit View</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Dashboard Fallback")).toBeInTheDocument();
    expect(screen.queryByText("Restricted Audit View")).not.toBeInTheDocument();
  });

  it("renders role-aware Sidebar links and clears stored token on logout", async () => {
    const user = userEvent.setup();
    localStorage.setItem("medmatch_access_token", "valid-physician-token");
    vi.mocked(authApi.getCurrentUser).mockResolvedValueOnce(MOCK_PHYSICIAN);

    render(
      <MemoryRouter>
        <AuthProvider>
          <Sidebar isOpen={true} onClose={vi.fn()} />
          <TestSessionControls />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("priya@testhosp.org")).toBeInTheDocument();
    expect(screen.getByText("Patients")).toBeInTheDocument();
    expect(screen.queryByText("Audit Logs")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Log out" }));
    expect(localStorage.getItem("medmatch_access_token")).toBeNull();
    expect(screen.getByTestId("auth-user")).toHaveTextContent("anonymous");
  });

  it("cancels pending session restoration safely if unmounted mid-flight", async () => {
    let resolveSession!: (val: CurrentUser) => void;
    localStorage.setItem("medmatch_access_token", "slow-token");
    vi.mocked(authApi.getCurrentUser).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveSession = resolve;
        })
    );

    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    const { unmount } = render(
      <MemoryRouter>
        <AuthProvider>
          <div>Child</div>
        </AuthProvider>
      </MemoryRouter>
    );

    unmount();
    resolveSession(MOCK_HOSPITAL_ADMIN);

    await waitFor(() => {
      expect(authApi.getCurrentUser).toHaveBeenCalledTimes(1);
    });
    expect(errorSpy).not.toHaveBeenCalled();
    errorSpy.mockRestore();
  });
});
