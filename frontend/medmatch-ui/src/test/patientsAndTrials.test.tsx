import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import Patients from "../pages/Patients";
import ClinicalTrials from "../pages/ClinicalTrials";
import TrialUploadModal from "../components/common/TrialUploadModal";
import * as authContext from "../context/AuthContext";
import * as patientApi from "../api/patientApi";
import * as trialApi from "../api/trialApi";
import type { PatientResponse } from "../types/patient";
import type { TrialResponse } from "../types/trial";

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

const MOCK_PATIENT: PatientResponse = {
  id: "pat-1",
  hospital_id: "hosp-1",
  mrn: "SYN-MRN-001",
  first_name: "Meera",
  last_name: "Nair",
  age: 58,
  gender: "Female",
  diagnosis: "Stage IV NSCLC",
  cancer_type: "Non-Small Cell Lung Cancer",
  stage: "IV",
  phone: null,
  email: null,
  status: "ACTIVE",
  match_count: 1,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const MOCK_TRIAL: TrialResponse = {
  id: "trial-1",
  title: "Osimertinib EGFR Exon 19 Study",
  brief_summary: "Targeted tyrosine kinase inhibitor trial.",
  condition: "NSCLC",
  phase: "Phase 2",
  status: "Recruiting",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  criteria: [],
};

function mockUserRole(role: "HOSPITAL_ADMIN" | "PHYSICIAN") {
  vi.spyOn(authContext, "useAuth").mockReturnValue({
    user: {
      id: "user-1",
      firstName: "Test",
      lastName: "User",
      email: "user@testhosp.org",
      phone: "555-0100",
      role,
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

describe("Patient and Clinical Trial Workflows", () => {
  it("loads patient list and handles API loading failure gracefully", async () => {
    mockUserRole("HOSPITAL_ADMIN");
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: [MOCK_PATIENT],
      total: 1,
      page: 1,
      page_size: 20,
    });

    const { unmount } = render(
      <MemoryRouter>
        <Patients />
      </MemoryRouter>
    );

    expect(await screen.findByText("Meera Nair")).toBeInTheDocument();
    expect(screen.getByText("SYN-MRN-001")).toBeInTheDocument();
    unmount();

    vi.mocked(patientApi.listPatients).mockRejectedValueOnce(new Error("Network error"));
    render(
      <MemoryRouter>
        <Patients />
      </MemoryRouter>
    );

    expect(await screen.findByText("Could not load patients.")).toBeInTheDocument();
  });

  it("validates required patient creation fields before calling createPatient", async () => {
    const user = userEvent.setup();
    mockUserRole("HOSPITAL_ADMIN");
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: [],
      total: 0,
      page: 1,
      page_size: 20,
    });

    render(
      <MemoryRouter>
        <Patients />
      </MemoryRouter>
    );

    await user.click(await screen.findByRole("button", { name: /Add Patient/i }));
    const patientForm = document.getElementById("add-patient-form") as HTMLFormElement;
    expect(patientForm).not.toBeNull();
    fireEvent.submit(patientForm);

    expect(await screen.findByText("First name is required.")).toBeInTheDocument();
    expect(screen.getByText("Primary diagnosis is required.")).toBeInTheDocument();
    expect(patientApi.createPatient).not.toHaveBeenCalled();
  });

  it("renders clinical trials, enforces role-gated actions, and validates trial creation", async () => {
    const user = userEvent.setup();
    mockUserRole("PHYSICIAN");
    vi.mocked(trialApi.listTrials).mockResolvedValueOnce([MOCK_TRIAL]);

    const { unmount } = render(
      <MemoryRouter>
        <ClinicalTrials />
      </MemoryRouter>
    );

    expect(await screen.findByText("Osimertinib EGFR Exon 19 Study")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add Trial/i })).not.toBeInTheDocument();
    unmount();

    mockUserRole("HOSPITAL_ADMIN");
    vi.mocked(trialApi.listTrials).mockResolvedValueOnce([MOCK_TRIAL]);
    render(
      <MemoryRouter>
        <ClinicalTrials />
      </MemoryRouter>
    );

    const addButton = await screen.findByRole("button", { name: "Add Trial" });
    await user.click(addButton);
    await user.click(await screen.findByRole("button", { name: "Add trial" }));

    expect(await screen.findByText("Required")).toBeInTheDocument();
    expect(trialApi.createTrial).not.toHaveBeenCalled();
  });

  it("rejects non-PDF files locally and reports PDF upload API failure", async () => {
    const user = userEvent.setup();
    vi.mocked(trialApi.uploadTrialPdf).mockRejectedValueOnce(new Error("Upload failed"));

    render(
      <TrialUploadModal isOpen={true} onClose={vi.fn()} onQueued={vi.fn()} />
    );

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    expect(fileInput).not.toBeNull();

    const textFile = new File(["not a pdf"], "notes.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [textFile] } });
    expect(await screen.findByText("Only PDF files are accepted.")).toBeInTheDocument();

    const pdfFile = new File(["%PDF-1.4 mock"], "protocol.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [pdfFile] } });
    await user.click(screen.getByRole("button", { name: "Upload" }));

    await waitFor(() => {
      expect(screen.getByText("Upload failed. Please try again.")).toBeInTheDocument();
    });
  });
});
