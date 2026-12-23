import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "../api/client";

export type CalculatorPoint = { id: string; lat: number; lng: number; name?: string | null; expenses_count?: number; total_amount?: number; currency?: string; expenses_preview?: Array<{ id: string; title: string; amount: number; currency: string }> };

export function useTripCalculatorPoints(opts: {
  tripId: string | undefined;
  setActionError: (msg: string | null) => void;
  activeCalculatorPointId: string | null;
  setActiveCalculatorPointId: (v: string | null) => void;
  setExpensesOpen: (v: boolean) => void;
  setExpensesRefreshKey: (fn: (k: number) => number) => void;
}) {
  const { tripId, setActionError, activeCalculatorPointId, setActiveCalculatorPointId, setExpensesOpen, setExpensesRefreshKey } = opts;
  const [calculatorPoints, setCalculatorPoints] = useState<CalculatorPoint[]>([]);

  const loadCalculatorPoints = useCallback(async (): Promise<CalculatorPoint[]> => {
    if (!tripId) return [];
    try {
      const r = await apiFetch<{ points: CalculatorPoint[] }>(`/trips/${tripId}/expenses/calculator-points`);
      const pts = r.points || [];
      setCalculatorPoints(pts);
      return pts;
    } catch {
      return [];
    }
  }, [tripId]);

  useEffect(() => { void loadCalculatorPoints(); }, [loadCalculatorPoints]);

  const deleteCalculatorPoint = useCallback(async (pointId: string) => {
    if (!tripId) return;
    if (!window.confirm("Удалить калькулятор точки с карты?")) return;
    try {
      await apiFetch(`/trips/${tripId}/expenses/calculator-points/${encodeURIComponent(pointId)}`, { method: "DELETE" });
      setCalculatorPoints((prev) => prev.filter((p) => p.id !== pointId));
      if (activeCalculatorPointId === pointId) {
        setActiveCalculatorPointId(null);
        setExpensesOpen(false);
      }
      setExpensesRefreshKey((k) => k + 1);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось удалить калькулятор точки");
    }
  }, [tripId, activeCalculatorPointId, setActiveCalculatorPointId, setExpensesOpen, setExpensesRefreshKey, setActionError]);

  const createCalculatorPointAt = useCallback(async (lat: number, lng: number) => {
    if (!tripId) return null;
    try {
      const r = await apiFetch<{ point: CalculatorPoint }>(`/trips/${tripId}/expenses/calculator-points`, {
        method: "POST",
        body: JSON.stringify({ lat, lng, name: "Калькулятор точки" }),
      });
      setCalculatorPoints((prev) => [r.point, ...prev.filter((p) => p.id !== r.point.id)]);
      return r.point;
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось создать калькулятор точки");
      return null;
    }
  }, [tripId, setActionError]);

  return { calculatorPoints, setCalculatorPoints, loadCalculatorPoints, deleteCalculatorPoint, createCalculatorPointAt };
}
