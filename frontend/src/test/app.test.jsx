import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import LoginPage from "../pages/LoginPage";
import { AppStatusBadge, IncidentStatusBadge, SeverityBadge } from "../components/StatusBadge";
import { ErrorState, MetricCard } from "../components/CommonStates";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    login: vi.fn().mockRejectedValue({ response: { data: { detail: "Invalid email or password." } } }),
    register: vi.fn(),
    user: null,
  }),
}));

describe("DevOps Sentinel UI components", () => {
  it("renders status, severity, and incident badges accurately", () => {
    render(
      <div>
        <AppStatusBadge status="UP" />
        <SeverityBadge severity="CRITICAL" />
        <IncidentStatusBadge status="RESOLVED" />
      </div>
    );
    expect(screen.getByText("UP")).toBeInTheDocument();
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
    expect(screen.getByText("RESOLVED")).toBeInTheDocument();
  });

  it("renders metric cards and error states with retry", async () => {
    const onRetry = vi.fn();
    render(
      <div>
        <MetricCard title="Applications UP" value={4} subtitle="Healthy" />
        <ErrorState message="Backend unreachable" onRetry={onRetry} />
      </div>
    );
    expect(screen.getByText("Applications UP")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("Backend unreachable")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("shows API error message on failed login", async () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    await userEvent.type(screen.getByLabelText(/email address/i), "test@example.com");
    await userEvent.type(screen.getByLabelText(/password/i), "BadPass1!");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Invalid email or password.");
    });
  });
});
