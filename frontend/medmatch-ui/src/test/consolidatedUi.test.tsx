import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import Dashboard from "../pages/Dashboard";
import Patients from "../pages/Patients";
import ClinicalTrials from "../pages/ClinicalTrials";
import Matching from "../pages/Matching";
import * as authContext from "../context/AuthContext";
import * as dashboardApi from "../api/dashboardApi";
import * as auditLogApi from "../api/auditLogApi";
import * as patientApi from "../api/patientApi";
import * as trialApi from "../api/trialApi";
import * as matchingApi from "../api/matchingApi";
import type { PatientResponse } from "../types/patient";
import type { TrialResponse } from "../types/trial";

vi.mock("../api/dashboardApi", () => ({
  getSystemDashboard: vi.fn(),
}));

vi.mock("../api/auditLogApi", () => ({
  getUserAuditLogs: vi.fn(),
  getRecentAuditLogs: vi.fn(),
}));

vi.mock("../api/patientApi", () => ({
  listPatients: vi.fn(),
  getPatient: vi.fn(),
  createPatient: vi.fn(),
  updatePatient: vi.fn(),
  deletePatient: vi.fn(),
  addPatientNote: vi.fn(),
  listPatientNotes: vi.fn(),
  listPatientMatches: vi.fn(),
}));

vi.mock("../api/trialApi", () => ({
  listTrials: vi.fn(),
  getTrial: vi.fn(),
  createTrial: vi.fn(),
  updateTrial: vi.fn(),
  deleteTrial: vi.fn(),
  uploadTrialPdf: vi.fn(),
  getTrialUploadStatus: vi.fn(),
}));

vi.mock("../api/matchingApi", () => ({
  searchTrials: vi.fn(),
  evaluateEligibility: vi.fn(),
  getMatchingSummary: vi.fn(),
}));

function makePatient(idx: number, overrides: Partial<PatientResponse> = {}): PatientResponse {
  return {
    id: `pat-${idx}`,
    hospital_id: "hosp-1",
    mrn: `SYN-${String(idx).padStart(3, "0")}`,
    first_name: `First${idx}`,
    last_name: `Last${String(idx).padStart(2, "0")}`,
    age: 40 + idx,
    gender: idx % 2 === 0 ? "Female" : "Male",
    diagnosis: idx % 2 === 0 ? "Stage IV NSCLC" : "Type 2 diabetes mellitus",
    cancer_type: idx % 2 === 0 ? "Lung Cancer" : "Non-Oncology",
    stage: idx % 2 === 0 ? "IV" : "Metabolic",
    phone: null,
    email: null,
    status: idx % 3 === 0 ? "INACTIVE" : "ACTIVE",
    match_count: idx % 2,
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    ...overrides,
  };
}

const TRIAL_FIXTURES: TrialResponse[] = [
  {
    id: "trial-1",
    title: "ALPHA-01 Targeted EGFR Trial",
    brief_summary: "Precision EGFR study.",
    condition: "NSCLC",
    phase: "PHASE 2",
    status: "RECRUITING",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    criteria: [],
  },
  {
    id: "trial-2",
    title: "BETA-02 Diabetes Study",
    brief_summary: "Metabolic kidney study.",
    condition: "Type 2 diabetes",
    phase: "PHASE 3",
    status: "ACTIVE",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    criteria: [],
  },
];

function mockSystemAdmin() {
  vi.spyOn(authContext, "useAuth").mockReturnValue({
    user: {
      id: "admin-1",
      firstName: "Demo",
      lastName: "Admin",
      email: "demo-contact-001@example.com",
      phone: "555-0100",
      role: "SYSTEM_ADMIN",
      hospitalId: "hosp-1",
      status: "ACTIVE",
      enabled: true,
    },
    isLoading: false,
    login: vi.fn(),
    refreshUser: vi.fn(),
    logout: vi.fn(),
  });
}

describe("Consolidated UI Enhancements", () => {
  it("renders system dashboard distribution charts and usersByRole breakdown", async () => {
    mockSystemAdmin();
    vi.mocked(dashboardApi.getSystemDashboard).mockResolvedValueOnce({
      metrics: [
        {
          title: "Total Users",
          value: 12,
          growthPercentage: 0,
          comparison: "Current",
          icon: "USERS",
        },
      ],
      usersByRole: {
        SYSTEM_ADMIN: 1,
        PHYSICIAN: 4,
        RESEARCH_COORDINATOR: 3,
      },
      topHospitals: [
        {
          hospitalId: "hosp-1",
          hospitalName: "Apollo Test Hospital",
          totalUsers: 8,
          totalPatients: 14,
          activeTrials: 6,
          matchesGenerated: 20,
        },
      ],
      auditSummary: {
        totalEvents: 25,
        userActivities: 10,
        dataAccess: 0,
        configurationChanges: 0,
        securityEvents: 0,
      },
      systemHealth: {
        authServiceStatus: "UP",
        aiServiceStatus: "UP",
        databaseStatus: "UP",
        redisStatus: "UP",
        vectorSearchStatus: "UP",
        overallStatus: "HEALTHY",
      },
    });
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: [makePatient(1), makePatient(2)],
      total: 2,
      page: 1,
      page_size: 20,
    });
    vi.mocked(trialApi.listTrials).mockResolvedValueOnce(TRIAL_FIXTURES);
    vi.mocked(auditLogApi.getUserAuditLogs).mockResolvedValueOnce([
      {
        id: "audit-1",
        performedById: "admin-1",
        action: "LOGIN_SUCCESS",
        resourceType: "USER",
        resourceId: "admin-1",
        details: "Login succeeded",
        ipAddress: "127.0.0.1",
        createdAt: new Date().toISOString(),
      },
    ]);

    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    );

    expect(
      await screen.findByText("Patients by diagnosis", {}, { timeout: 5000 })
    ).toBeInTheDocument();
    expect(screen.getByText("Trials by phase")).toBeInTheDocument();
    expect(screen.getByText("Users by role")).toBeInTheDocument();
    expect(screen.getByText("RESEARCH COORDINATOR")).toBeInTheDocument();
    expect(screen.getByText("LOGIN SUCCESS")).toBeInTheDocument();
  });

  it("supports patient diagnosis/status filters, pagination, and patient-to-matching deep links", async () => {
    const user = userEvent.setup();
    mockSystemAdmin();
    const patients = Array.from({ length: 12 }, (_, idx) => makePatient(idx + 1));
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients,
      total: 12,
      page: 1,
      page_size: 20,
    });

    render(
      <MemoryRouter>
        <Patients />
      </MemoryRouter>
    );

    expect(await screen.findByText("Page 1 of 2")).toBeInTheDocument();
    const deepLink = screen.getByLabelText("Find matching trials for First1 Last01");
    expect(deepLink).toHaveAttribute("href", "/matching?patientId=pat-1");

    await user.click(screen.getByRole("button", { name: "Next page" }));
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Filter by diagnosis"), "Stage IV NSCLC");
    expect(screen.getByText("Patients (6 of 12)")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Filter by status"), "INACTIVE");
    expect(screen.getByText("Patients (2 of 12)")).toBeInTheDocument();
  });

  it("supports clinical trial phase/status filters, card/table toggle, and trial-to-matching deep links", async () => {
    const user = userEvent.setup();
    mockSystemAdmin();
    vi.mocked(trialApi.listTrials).mockResolvedValueOnce(TRIAL_FIXTURES);

    render(
      <MemoryRouter>
        <ClinicalTrials />
      </MemoryRouter>
    );

    expect(await screen.findByText("ALPHA-01 Targeted EGFR Trial")).toBeInTheDocument();
    expect(
      screen.getByLabelText("Find eligible patients for ALPHA-01 Targeted EGFR Trial")
    ).toHaveAttribute("href", "/matching?trialId=trial-1");

    await user.click(screen.getByRole("button", { name: "Card view" }));
    expect(screen.getAllByText("Find eligible patients")).toHaveLength(2);

    await user.selectOptions(screen.getByLabelText("Filter by phase"), "PHASE 3");
    expect(screen.queryByText("ALPHA-01 Targeted EGFR Trial")).not.toBeInTheDocument();
    expect(screen.getByText("BETA-02 Diabetes Study")).toBeInTheDocument();
  });

  it("preselects linked patient and displays trial context banner from Matching URL params", async () => {
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: [makePatient(1)],
      total: 1,
      page: 1,
      page_size: 20,
    });
    vi.mocked(patientApi.listPatientNotes).mockResolvedValueOnce([
      {
        id: "note-1",
        patient_id: "pat-1",
        note: "Confirmed Stage IV NSCLC with EGFR exon 19 deletion and ECOG 1.",
        created_at: "2026-12-01T00:00:00Z",
      },
    ]);
    vi.mocked(trialApi.getTrial).mockResolvedValueOnce(TRIAL_FIXTURES[0]);
    vi.mocked(matchingApi.evaluateEligibility).mockResolvedValueOnce({ results: [] });

    render(
      <MemoryRouter initialEntries={["/matching?patientId=pat-1&trialId=trial-1"]}>
        <Routes>
          <Route path="/matching" element={<Matching />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText("Trial context")).toBeInTheDocument();
    expect(screen.getByText("ALPHA-01 Targeted EGFR Trial")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByLabelText("Patient note")).toHaveValue(
        "Confirmed Stage IV NSCLC with EGFR exon 19 deletion and ECOG 1."
      );
    });
  });
});
