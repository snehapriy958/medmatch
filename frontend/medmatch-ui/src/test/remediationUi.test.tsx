import axios from "axios";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as authApi from "../api/authApi";
import * as matchingApi from "../api/matchingApi";
import * as patientApi from "../api/patientApi";
import Modal from "../components/common/Modal";
import * as authContext from "../context/AuthContext";
import Matching from "../pages/Matching";
import Settings from "../pages/Settings";

vi.mock("../api/authApi", () => ({
  getHospitalById: vi.fn(),
  listHospitals: vi.fn(),
  listUsersByHospital: vi.fn(),
  createHospitalUser: vi.fn(),
  deleteHospitalUser: vi.fn(),
  updateCurrentUser: vi.fn(),
}));

vi.mock("../api/patientApi", () => ({
  listPatients: vi.fn(),
  listPatientNotes: vi.fn(),
}));

vi.mock("../api/matchingApi", () => ({
  searchTrials: vi.fn(),
  evaluateEligibility: vi.fn(),
}));

function makeAxiosStatusError(status: number, message: string) {
  const err = new axios.AxiosError(`Request failed with status code ${status}`);
  Object.defineProperty(err, "isAxiosError", { value: true });
  err.response = {
    status,
    statusText: "Error",
    headers: {},
    config: {} as never,
    data: {
      error: "UpstreamError",
      message,
      status_code: status,
    },
  };
  return err;
}

describe("Final acceptance defect remediation UI checks", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("displays authenticated user's hospital name and preserves it when SYSTEM_ADMIN switches managed hospital (DEF-005)", async () => {
    vi.spyOn(authContext, "useAuth").mockReturnValue({
      user: {
        id: "admin-1",
        firstName: "System",
        lastName: "Admin",
        email: "sysadmin@synth.example",
        phone: "555-0100",
        role: "SYSTEM_ADMIN",
        hospitalId: "11111111-1111-1111-1111-111111111111",
        status: "ACTIVE",
        enabled: true,
      },
      isLoading: false,
      login: vi.fn(),
      refreshUser: vi.fn(),
      logout: vi.fn(),
    });

    vi.mocked(authApi.listHospitals).mockResolvedValue([
      {
        id: "11111111-1111-1111-1111-111111111111",
        code: "SYN_ALPHA",
        name: "Alpha Synthetic Hospital",
        address: null,
        active: true,
      },
      {
        id: "22222222-2222-2222-2222-222222222222",
        code: "SYN_BETA",
        name: "Beta Synthetic Hospital",
        address: null,
        active: true,
      },
    ]);
    vi.mocked(authApi.listUsersByHospital).mockResolvedValue([]);

    render(
      <MemoryRouter>
        <Settings />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText("Alpha Synthetic Hospital (SYN_ALPHA)").length).toBeGreaterThanOrEqual(1);
    });
    const profileForm = screen.getByText("Profile & Security").closest("form");
    expect(profileForm).not.toBeNull();
    expect(profileForm).toHaveTextContent("Alpha Synthetic Hospital (SYN_ALPHA)");
    expect(profileForm).not.toHaveTextContent("11111111-1111-1111-1111-111111111111");

    const user = userEvent.setup();
    await user.selectOptions(
      screen.getByLabelText("Select hospital"),
      "22222222-2222-2222-2222-222222222222"
    );

    await waitFor(() => {
      expect(authApi.listUsersByHospital).toHaveBeenCalledWith(
        "22222222-2222-2222-2222-222222222222"
      );
    });
    expect(profileForm).toHaveTextContent("Alpha Synthetic Hospital (SYN_ALPHA)");
    expect(profileForm).not.toHaveTextContent("Beta Synthetic Hospital");
  });

  it("renders accessible dialog semantics on Modal and closes on Escape (DEF-005)", () => {
    const onClose = vi.fn();
    render(
      <Modal isOpen={true} onClose={onClose} title="Patient Record Details">
        <p>Modal content body</p>
      </Modal>
    );

    const dialog = screen.getByRole("dialog", { name: "Patient Record Details" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAttribute("aria-labelledby");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it.each([
    [429, "AI service rate limit reached. Please wait and try again.", /rate limit/i],
    [502, "AI service returned an invalid eligibility response. Please try again.", /unreadable response/i],
    [503, "LLM service is not configured.", /not configured|temporarily unavailable/i],
    [504, "Eligibility evaluation timed out. Please try again.", /timed out/i],
  ])(
    "maps Matching HTTP %i errors cleanly without exposing raw stack traces (DEF-004)",
    async (status, serverMessage, expectedText) => {
      vi.spyOn(authContext, "useAuth").mockReturnValue({
        user: {
          id: "doc-1",
          firstName: "Clinician",
          lastName: "Alpha",
          email: "phys@synth.example",
          phone: "555-0102",
          role: "PHYSICIAN",
          hospitalId: "11111111-1111-1111-1111-111111111111",
          status: "ACTIVE",
          enabled: true,
        },
        isLoading: false,
        login: vi.fn(),
        refreshUser: vi.fn(),
        logout: vi.fn(),
      });

      vi.mocked(patientApi.listPatients).mockResolvedValue({
        patients: [],
        total: 0,
        page: 1,
        page_size: 20,
      });
      vi.mocked(matchingApi.evaluateEligibility).mockRejectedValueOnce(
        makeAxiosStatusError(status, serverMessage)
      );

      render(
        <MemoryRouter>
          <Matching />
        </MemoryRouter>
      );

      const user = userEvent.setup();
      await user.click(screen.getByRole("button", { name: /^Evaluate$/i }));
      await user.type(
        screen.getByLabelText(/Patient note/i),
        "58-year-old patient with Stage IV NSCLC, EGFR exon 19 deletion, ECOG 1."
      );
      await user.click(screen.getByRole("button", { name: /Evaluate eligibility/i }));

      await waitFor(() => {
        expect(screen.getByText(expectedText)).toBeInTheDocument();
      });
    }
  );
});
