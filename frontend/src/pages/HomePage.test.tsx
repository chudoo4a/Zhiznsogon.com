import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import HomePage from "./HomePage";

vi.mock("../api/client", () => ({
  apiFetch: vi.fn(() =>
    Promise.resolve({
      trips: [{ id: "1", name: "Test Trip", description: "desc" }],
    })
  ),
}));

describe("HomePage", () => {
  it("renders trips list", async () => {
    render(<HomePage />);
    await waitFor(() => {
      expect(screen.getByText("Test Trip")).toBeInTheDocument();
    });
  });
});
