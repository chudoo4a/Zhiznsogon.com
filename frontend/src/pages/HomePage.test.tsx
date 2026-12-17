import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import HomePage from "./HomePage";

vi.mock("../api/client", () => ({
  apiFetch: vi.fn((url: string) => {
    if (url === "/trips") {
      return Promise.resolve({
        trips: [{ id: "1", name: "Test Trip", description: "desc" }],
      });
    }
    return Promise.resolve({});
  }),
  getApiBase: vi.fn(() => "http://localhost:8000"),
  getAuthToken: vi.fn(() => "t"),
}));

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "u1", username: "test", display_name: "Test", avatar_url: null, home_lat: null, home_lng: null },
    isAuthenticated: true,
    token: "t",
  }),
}));

vi.mock("react-leaflet", () => ({
  MapContainer: ({ children }: any) => <div data-testid="map">{children}</div>,
  TileLayer: () => null,
  Marker: ({ children }: any) => <div>{children}</div>,
  Popup: ({ children }: any) => <div>{children}</div>,
  Polyline: () => null,
  CircleMarker: ({ children }: any) => <div>{children}</div>,
  LayersControl: Object.assign(({ children }: any) => <div>{children}</div>, {
    BaseLayer: ({ children }: any) => <div>{children}</div>,
  }),
  useMap: () => ({ fitBounds: vi.fn(), setView: vi.fn() }),
}));

describe("HomePage", () => {
  it("renders trips list", async () => {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Test Trip")).toBeInTheDocument();
    });
  });
});
