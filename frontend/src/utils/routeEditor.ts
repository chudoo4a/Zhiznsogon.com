import type { LatLng } from "./geo";

export type RouteEditorState = {
  isDrawing: boolean;
  points: LatLng[];
};

export function emptyRouteEditor(): RouteEditorState {
  return { isDrawing: false, points: [] };
}

export function startRouteEditing(existingPoints: LatLng[]): RouteEditorState {
  // edit only provided points (caller should pass downsampled points for large GPS routes)
  return { isDrawing: true, points: existingPoints.slice() };
}

export function stopRouteEditing(state: RouteEditorState): RouteEditorState {
  return { ...state, isDrawing: false };
}

export function addRoutePoint(state: RouteEditorState, lat: number, lng: number): RouteEditorState {
  if (!state.isDrawing) return state;
  return { ...state, points: [...state.points, { lat, lng }] };
}

export function updateRoutePoint(state: RouteEditorState, index: number, lat: number, lng: number): RouteEditorState {
  if (index < 0 || index >= state.points.length) return state;
  const points = state.points.slice();
  points[index] = { lat, lng };
  return { ...state, points };
}

export function undoLastRoutePoint(state: RouteEditorState): RouteEditorState {
  if (state.points.length === 0) return state;
  return { ...state, points: state.points.slice(0, -1) };
}

export function clearRouteEditor(): RouteEditorState {
  return { isDrawing: false, points: [] };
}

export function canSaveRoute(state: RouteEditorState): boolean {
  return !state.isDrawing && state.points.length >= 2;
}
