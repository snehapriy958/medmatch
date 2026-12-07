import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import Matching from "../pages/Matching";
import EvaluationDashboard from "../pages/EvaluationDashboard";
import * as matchingApi from "../api/matchingApi";
import * as patientApi from "../api/patientApi";
import * as evaluationApi from "../api/evaluationApi";
import type { PatientNote, PatientResponse } from "../types/patient";

vi.mock("../api/matchingApi", () => ({
  searchTrials: vi.fn(),
  evaluateEligibility: vi.fn(),
  getMatchingSummary: vi.fn(),
}));

vi.mock("../api/patientApi", () => ({
  listPatients: vi.fn(),
  listPatientNotes: vi.fn(),
}));

vi.mock("../api/evaluationApi", () => ({
  getEvaluationSummary: vi.fn(),
  getEvaluationOverview: vi.fn(),
  getEvaluationPerformance: vi.fn(),
  getEvaluationSafety: vi.fn(),
  getEvaluationAblations: vi.fn(),
}));

const PATIENTS_FIXTURE: PatientResponse[] = [
  {
    id: "pat-a",
    hospital_id: "hosp-1",
    mrn: "SYN-A",
    first_name: "Asha",
    last_name: "Rao",
    age: 61,
    gender: "Female",
    diagnosis: "NSCLC Stage IV",
    cancer_type: "Non-Small Cell Lung Cancer",
    stage: "IV",
    phone: null,
    email: null,
    status: "ACTIVE",
    match_count: 0,
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
  },
  {
    id: "pat-b",
    hospital_id: "hosp-1",
    mrn: "SYN-B",
    first_name: "Kabir",
    last_name: "Sen",
    age: 54,
    gender: "Male",
    diagnosis: "Melanoma BRAF V600E",
    cancer_type: "Melanoma",
    stage: "III",
    phone: null,
    email: null,
    status: "ACTIVE",
    match_count: 0,
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
  },
];

describe("Matching Workflow, Async Race Safety, and Evaluation Dashboard", () => {
  it("runs evaluation showing loading state, structured Eligible result, and abstention (Possibly Eligible with missing info)", async () => {
    const user = userEvent.setup();
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: PATIENTS_FIXTURE,
      total: 2,
      page: 1,
      page_size: 20,
    });
    vi.mocked(patientApi.listPatientNotes).mockResolvedValueOnce([
      {
        id: "note-a1",
        patient_id: "pat-a",
        note: "61F confirmed stage IV non-small cell lung cancer with EGFR exon 19 deletion and ECOG 1.",
        created_at: "2026-12-02T00:00:00Z",
      },
    ]);

    let resolveEval!: (value: Awaited<ReturnType<typeof matchingApi.evaluateEligibility>>) => void;
    vi.mocked(matchingApi.evaluateEligibility).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveEval = resolve;
        })
    );

    render(
      <MemoryRouter>
        <Matching />
      </MemoryRouter>
    );

    const patientSelect = await screen.findByLabelText(/Patient \(selecting saves matches to record\)/i);
    await waitFor(() => expect(patientSelect).not.toBeDisabled());
    await user.selectOptions(patientSelect, "pat-a");

    await waitFor(() => {
      expect(screen.getByLabelText("Patient note")).toHaveValue(
        "61F confirmed stage IV non-small cell lung cancer with EGFR exon 19 deletion and ECOG 1."
      );
    });

    await user.click(screen.getByRole("button", { name: /Evaluate eligibility/i }));
    expect(await screen.findByRole("button", { name: /Evaluating.../i })).toBeDisabled();

    resolveEval({
      results: [
        {
          eligibility: "Eligible",
          trial_title: "Targeted EGFR Trial",
          trial_ids_evaluated: ["t-1"],
          summary: "Confirmed Stage IV NSCLC with EGFR exon 19 deletion.",
          matched_inclusion: ["Confirmed NSCLC"],
          failed_inclusion: [],
          satisfied_exclusion: ["No untreated CNS metastases"],
          triggered_exclusion: [],
          missing_information: [],
          recommendation: "Proceed with trial screening.",
          matched_criteria: ["Confirmed NSCLC"],
          failed_criteria: [],
          criterion_verdicts: [
            {
              criterion: "Confirmed NSCLC",
              verdict: "MET",
              evidence_quote: "confirmed stage IV non-small cell lung cancer",
              note_id: "note-a1",
              grounded: true,
            },
          ],
          confidence: 0.94,
          reasoning: "Patient satisfies all inclusion criteria.",
        },
        {
          eligibility: "Possibly Eligible",
          trial_title: "Brain Metastasis Exclusion Trial",
          trial_ids_evaluated: ["t-2"],
          summary: "Missing baseline CNS imaging required for final clearance.",
          matched_inclusion: ["Confirmed NSCLC"],
          failed_inclusion: [],
          satisfied_exclusion: [],
          triggered_exclusion: [],
          missing_information: ["Baseline brain MRI not documented"],
          recommendation: "Abstain pending CNS imaging review.",
          matched_criteria: ["Confirmed NSCLC"],
          failed_criteria: [],
          criterion_verdicts: [],
          confidence: 0.42,
          reasoning: "Abstaining until CNS imaging result is recorded.",
        },
      ],
    });

    expect((await screen.findAllByText("Targeted EGFR Trial")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Brain Metastasis Exclusion Trial").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Possibly Eligible").length).toBeGreaterThanOrEqual(1);
  });

  it("handles empty search results and evaluation API errors", async () => {
    const user = userEvent.setup();
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: [],
      total: 0,
      page: 1,
      page_size: 20,
    });
    vi.mocked(matchingApi.searchTrials).mockResolvedValueOnce({
      query: "55-year-old male with stage III adenocarcinoma seeking trial options.",
      total_matches: 0,
      returned_matches: 0,
      similarity_threshold: 0.75,
      matches: [],
    });
    vi.mocked(matchingApi.evaluateEligibility).mockRejectedValueOnce(new Error("Service unavailable"));

    render(
      <MemoryRouter>
        <Matching />
      </MemoryRouter>
    );

    const noteField = await screen.findByLabelText("Patient note");
    await user.type(
      noteField,
      "55-year-old male with stage III adenocarcinoma seeking trial options."
    );

    await user.click(screen.getByRole("button", { name: "Search" }));
    await user.click(screen.getByRole("button", { name: /Search trials/i }));
    expect(await screen.findByText("No matching criteria found")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Evaluate" }));
    await user.click(screen.getByRole("button", { name: /Evaluate eligibility/i }));
    expect(
      await screen.findByText(/Could not evaluate eligibility/i)
    ).toBeInTheDocument();
  });

  it("prevents stale patient note responses from overwriting a newer patient selection", async () => {
    const user = userEvent.setup();
    vi.mocked(patientApi.listPatients).mockResolvedValueOnce({
      patients: PATIENTS_FIXTURE,
      total: 2,
      page: 1,
      page_size: 20,
    });

    let resolvePatientA!: (notes: PatientNote[]) => void;
    let resolvePatientB!: (notes: PatientNote[]) => void;

    vi.mocked(patientApi.listPatientNotes).mockImplementation((patientId: string) => {
      if (patientId === "pat-a") {
        return new Promise((resolve) => {
          resolvePatientA = resolve;
        });
      }
      return new Promise((resolve) => {
        resolvePatientB = resolve;
      });
    });

    render(
      <MemoryRouter>
        <Matching />
      </MemoryRouter>
    );

    const patientSelect = await screen.findByLabelText(/Patient \(selecting saves matches to record\)/i);
    await waitFor(() => expect(patientSelect).not.toBeDisabled());

    await user.selectOptions(patientSelect, "pat-a");
    await user.selectOptions(patientSelect, "pat-b");

    resolvePatientB([
      {
        id: "note-b1",
        patient_id: "pat-b",
        note: "Newer Patient B melanoma BRAF V600E clinical summary.",
        created_at: "2026-12-03T00:00:00Z",
      },
    ]);

    await waitFor(() => {
      expect(screen.getByLabelText("Patient note")).toHaveValue(
        "Newer Patient B melanoma BRAF V600E clinical summary."
      );
    });

    // Late resolution from Patient A must be discarded
    resolvePatientA([
      {
        id: "note-a-stale",
        patient_id: "pat-a",
        note: "STALE PATIENT A NOTE THAT MUST NOT OVERWRITE",
        created_at: "2026-12-01T00:00:00Z",
      },
    ]);

    await waitFor(() => {
      expect(screen.getByLabelText("Patient note")).toHaveValue(
        "Newer Patient B melanoma BRAF V600E clinical summary."
      );
    });
  });

  it("handles unmount during pending patient load cleanly without state updates", async () => {
    let rejectPatients!: (err: Error) => void;
    vi.mocked(patientApi.listPatients).mockImplementationOnce(
      () =>
        new Promise((_, reject) => {
          rejectPatients = reject;
        })
    );
    const errSpy = vi.spyOn(console, "error").mockImplementation(() => {});

    const { unmount } = render(
      <MemoryRouter>
        <Matching />
      </MemoryRouter>
    );

    unmount();
    rejectPatients(new Error("Network canceled after unmount"));

    await waitFor(() => {
      expect(patientApi.listPatients).toHaveBeenCalledTimes(1);
    });
    errSpy.mockRestore();
  });

  it("renders benchmark results in EvaluationDashboard and flags unavailable artifacts safely without fabricating zeros", async () => {
    vi.mocked(evaluationApi.getEvaluationSummary).mockResolvedValueOnce({
      title: "Public Benchmark & Production Summary",
      available: false,
      message: "Evaluation JSON files not mounted in offline container.",
      source_document: "docs/RETRIEVAL_DESIGN.md",
      default_production_retrieval_mode: "dense",
      retrieval_rows: [
        {
          dataset: "TREC CT 2021",
          environment: "Postgres pgvector",
          config: "hybrid_rrf",
          split: "test",
          queries: 45,
          ndcg_at_10: 0.423,
          ndcg_at_10_ci: [0.351, 0.494],
          p_at_10: 0.41,
          recall_at_100: 0.244,
          recall_at_100_ci: [0.19, 0.3],
          mrr: 0.35,
          p50_ms: null,
          p95_ms: null,
          note: "In-memory reproduction without Postgres socket",
        },
      ],
      stage2_rows: [],
      caveats: ["Latency unavailable offline"],
    });
    vi.mocked(evaluationApi.getEvaluationOverview).mockRejectedValueOnce(new Error("Offline"));
    vi.mocked(evaluationApi.getEvaluationPerformance).mockRejectedValueOnce(new Error("Offline"));
    vi.mocked(evaluationApi.getEvaluationSafety).mockRejectedValueOnce(new Error("Offline"));
    vi.mocked(evaluationApi.getEvaluationAblations).mockRejectedValueOnce(new Error("Offline"));

    render(
      <MemoryRouter>
        <EvaluationDashboard />
      </MemoryRouter>
    );

    expect(await screen.findByText("Benchmark Artifacts Unavailable in Container")).toBeInTheDocument();
    expect(screen.getByText("TREC CT 2021")).toBeInTheDocument();
    expect(screen.getByText("In-memory")).toBeInTheDocument();
    expect(screen.queryByText("0ms / 0ms")).not.toBeInTheDocument();
  });
});
