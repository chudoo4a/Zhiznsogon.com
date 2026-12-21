import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TripRoutePanel } from "./TripRoutePanel";

vi.mock("react-leaflet", () => ({
  MapContainer: ({ children }: any) => <div data-testid="map">{children}</div>,
}));
vi.mock("../map/BaseMapLayers", () => ({ BaseMapLayers: () => null }));
vi.mock("../map/CompassOverlay", () => ({ CompassOverlay: () => null }));
vi.mock("./TripMapHelpers", () => ({ InvalidateSizeOnChange: () => null }));
vi.mock("./TripRouteMapView", () => ({ TripRouteMapView: () => null }));
vi.mock("../../utils/geoSearch", () => ({ searchPlaces: vi.fn() }));

const baseProps = () => ({
  mapBox: { w: 800, h: 600 },
  center: [55.75, 37.61] as [number, number],
  mapZoom: 10,
  isOwner: true,
  isDrawingRoute: true,
  routePoints: [],
  drawnPoints: [{ lat: 1, lng: 2, manual: false }, { lat: 3, lng: 4, manual: false }],
  showRoutePoints: false,
  downsampledRoutePoints: [],
  mediaWithCoords: [],
  base: "http://localhost:8000",
  bindMediaId: null,
  drawnDistanceKm: 10,
  useRoadRouting: false,
  routingBusy: false,
  onPickMap: vi.fn(),
  onAddDrawPoint: vi.fn(),
  onUpdateDrawPoint: vi.fn(),
  onDeleteDrawPoint: vi.fn(),
  onMoveDrawPoint: vi.fn(),
  onUnbind: vi.fn(async () => {}),
  setActionError: vi.fn(),
  loadData: vi.fn(async () => {}),
  startDrawingRoute: vi.fn(),
  finishDrawingRoute: vi.fn(),
  clearDrawnRoute: vi.fn(),
  undoLastDrawnPoint: vi.fn(),
  saveDrawnRoute: vi.fn(),
  restoreOriginalRoute: vi.fn(),
  setMapExpanded: vi.fn(),
  startResize: vi.fn(),
  hasOriginalRoute: false,
});

describe("TripRoutePanel", () => {
  it("shows existing segments even when there are no manual points", () => {
    render(<TripRoutePanel {...baseProps()} routeSegments={[{ id: "s1", color: "#f00", pointIdxs: [0, 1], comment: "hi" }]} />);
    expect(screen.getByText(/Отрезок 1/)).toBeInTheDocument();
    expect(screen.getByText(/Основных точек с меткой нет/)).toBeInTheDocument();
  });

  it("does not show restore-original button (removed)", () => {
    render(<TripRoutePanel {...baseProps()} isDrawingRoute={false} hasOriginalRoute={true} />);
    expect(screen.queryByText("Восстановить исходный")).not.toBeInTheDocument();
  });

  it("shows main points when manual points exist", () => {
    render(<TripRoutePanel {...baseProps()} drawnPoints={[{ lat: 1, lng: 2, manual: true, label: "Moscow" }]} />);
    expect(screen.getByText(/Moscow/)).toBeInTheDocument();
    expect(screen.getByText(/Основные точки маршрута \(1\)/)).toBeInTheDocument();
  });
});
