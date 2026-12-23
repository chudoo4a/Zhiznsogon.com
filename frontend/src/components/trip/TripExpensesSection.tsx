import { useEffect, useMemo, useRef, useState } from "react";
import { Alert, Box, Checkbox, Chip, Divider, IconButton, MenuItem, TextField, Typography } from "@mui/material";
import { AppButton, AppCard } from "../ui";
import DeleteIcon from "@mui/icons-material/Delete";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import { apiFetch } from "../../api/client";

type Participant = { id: string; name: string; user_id?: string | null };
type Share = { participant_id: string; share_amount: number };
type Expense = { id: string; title: string; amount: number; currency: string; paid_by_participant_id: string | null; calculator_point_id?: string | null; created_at?: string; shares: Share[] };
type Balance = { participant_id: string; name: string; paid: number; owed: number; balance: number };
type Settlement = { from_participant_id: string; from_name: string; to_participant_id: string; to_name: string; amount: number };

export function TripExpensesSection({ tripId, canEdit, embedded = false, calculatorPointId = null, onChanged, onFocusCalculatorPoint, calculatorPoints = [] }: { tripId: string; canEdit: boolean; embedded?: boolean; calculatorPointId?: string | null; onChanged?: () => void; onFocusCalculatorPoint?: (pointId: string) => void; calculatorPoints?: Array<{ id: string; lat: number; lng: number }> }) {
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [balances, setBalances] = useState<Balance[]>([]);
  const [settlements, setSettlements] = useState<Settlement[]>([]);
  const [total, setTotal] = useState(0);
  const [currency, setCurrency] = useState("RUB");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const [newParticipant, setNewParticipant] = useState("");
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [paidBy, setPaidBy] = useState("");
  const [splitIds, setSplitIds] = useState<string[]>([]);
  const [editingExpenseId, setEditingExpenseId] = useState<string | null>(null);
  const editingExpenseIdRef = useRef<string | null>(null);
  useEffect(() => { editingExpenseIdRef.current = editingExpenseId; }, [editingExpenseId]);

  const byId = useMemo(() => Object.fromEntries(participants.map(p => [p.id, p.name])), [participants]);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const pointQ = calculatorPointId ? `?calculator_point_id=${encodeURIComponent(calculatorPointId)}` : "";
      const [pRes, eRes, sRes] = await Promise.all([
        apiFetch<{ participants: Participant[] }>(`/trips/${tripId}/expenses/participants`),
        apiFetch<{ expenses: Expense[] }>(`/trips/${tripId}/expenses${pointQ}`),
        apiFetch<{ total: number; currency: string; balances: Balance[]; settlements: Settlement[] }>(`/trips/${tripId}/expenses/summary${pointQ}`),
      ]);
      setParticipants(pRes.participants || []);
      setExpenses(eRes.expenses || []);
      setBalances(sRes.balances || []);
      setSettlements(sRes.settlements || []);
      setTotal(sRes.total || 0);
      setCurrency(sRes.currency || "RUB");
      const ids = (pRes.participants || []).map(p => p.id);
      setSplitIds(prev => {
        const validPrev = prev.filter(id => ids.includes(id));
        if (editingExpenseIdRef.current) return validPrev.length ? validPrev : ids;
        if (validPrev.length === 0) return ids; // по умолчанию делим на всех
        const newOnes = ids.filter(id => !prev.includes(id));
        return [...validPrev, ...newOnes];
      });
      setPaidBy(prev => {
        if (prev && ids.includes(prev)) return prev;
        return ids[0] || "";
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Не удалось загрузить расходы");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void load(); }, [tripId, calculatorPointId]);

  const addParticipant = async () => {
    const name = newParticipant.trim();
    if (!name) return;
    try {
      await apiFetch(`/trips/${tripId}/expenses/participants`, { method: "POST", body: JSON.stringify({ name }) });
      setNewParticipant("");
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка"); }
  };

  const removeParticipant = async (id: string) => {
    try { await apiFetch(`/trips/${tripId}/expenses/participants/${id}`, { method: "DELETE" }); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Ошибка"); }
  };

  const resetForm = () => {
    setTitle(""); setAmount(""); setEditingExpenseId(null);
    setSplitIds(participants.map(p => p.id));
  };

  const startEditExpense = (e: Expense) => {
    setEditingExpenseId(e.id);
    setTitle(e.title);
    setAmount(String(e.amount));
    setCurrency(e.currency || "RUB");
    setPaidBy(e.paid_by_participant_id || "");
    setSplitIds(e.shares.map(s => s.participant_id));
    setError(null);
  };

  const addExpense = async () => {
    const amt = Number(amount);
    if (!title.trim() || !Number.isFinite(amt) || amt <= 0 || !paidBy || splitIds.length === 0) {
      setError("Заполните название, сумму, кто платил и кого делим");
      return;
    }
    try {
      const existingPointId = editingExpenseId ? (expenses.find((x) => x.id === editingExpenseId)?.calculator_point_id ?? null) : null;
      const effectivePointId = calculatorPointId ?? existingPointId ?? null;
      const body = JSON.stringify({ title: title.trim(), amount: amt, currency, paid_by_participant_id: paidBy, participant_ids: splitIds, calculator_point_id: effectivePointId });
      if (editingExpenseId) {
        await apiFetch(`/trips/${tripId}/expenses/${editingExpenseId}`, { method: "PUT", body });
      } else {
        await apiFetch(`/trips/${tripId}/expenses`, { method: "POST", body });
      }
      setTitle(""); setAmount(""); setEditingExpenseId(null);
      await load();
      onChanged?.();
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка"); }
  };

  const removeExpense = async (id: string) => {
    try { await apiFetch(`/trips/${tripId}/expenses/${id}`, { method: "DELETE" }); await load(); onChanged?.(); }
    catch (e) { setError(e instanceof Error ? e.message : "Ошибка"); }
  };

  const toggleSplit = (id: string) => {
    setSplitIds(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  return (
    <AppCard sx={{ p: embedded ? 1 : 2, mt: embedded ? 0 : 2, bgcolor: embedded ? "transparent" : undefined, boxShadow: embedded ? "none" : undefined, border: embedded ? "none" : undefined }}>
      {!embedded && <Typography variant="h6" gutterBottom>Калькулятор расходов</Typography>}
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        Участники, расходы и расчёт кто кому сколько должен.
      </Typography>
      {error && <Alert severity="warning" sx={{ mb: 1 }} onClose={() => setError(null)}>{error}</Alert>}

      <Box sx={{ mb: 2 }}>
        <Typography variant="subtitle2" gutterBottom>Участники</Typography>
        <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap", mb: 1 }}>
          {participants.map(p => (
            <Chip key={p.id} label={p.name} onDelete={canEdit ? () => void removeParticipant(p.id) : undefined} />
          ))}
          {!participants.length && <Typography variant="body2" color="text.secondary">Пока нет участников</Typography>}
        </Box>
        {canEdit && (
          <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
            <TextField size="small" label="Имя участника" value={newParticipant} onChange={(e) => setNewParticipant(e.target.value)} />
            <AppButton variant="outlined" startIcon={<AddIcon />} onClick={() => void addParticipant()} disabled={!newParticipant.trim()}>Добавить</AppButton>
          </Box>
        )}
      </Box>

      <Divider sx={{ my: 1.5 }} />

      <Box sx={{ mb: 2 }}>
        <Typography variant="subtitle2" gutterBottom>{editingExpenseId ? "Редактировать расход" : "Добавить расход"}</Typography>
        {canEdit ? (
          <Box sx={{ display: "grid", gap: 1, gridTemplateColumns: { xs: "1fr", md: "2fr 1fr 1fr 1.5fr" } }}>
            <TextField size="small" label="Что оплатили" value={title} onChange={(e) => setTitle(e.target.value)} />
            <TextField size="small" label="Сумма" type="number" value={amount} onChange={(e) => setAmount(e.target.value)} />
            <TextField size="small" label="Валюта" value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} />
            <TextField size="small" select label="Кто заплатил" value={paidBy} onChange={(e) => setPaidBy(e.target.value)}>
              <MenuItem value="">—</MenuItem>
              {participants.map(p => <MenuItem key={p.id} value={p.id}>{p.name}</MenuItem>)}
            </TextField>
            <Box sx={{ gridColumn: "1 / -1" }}>
              <Typography variant="caption" color="text.secondary">Делим между:</Typography>
              <Box sx={{ display: "flex", gap: 0.5, flexWrap: "wrap" }}>
                {participants.map(p => (
                  <label key={p.id} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 13 }}>
                    <Checkbox size="small" checked={splitIds.includes(p.id)} onChange={() => toggleSplit(p.id)} />
                    {p.name}
                  </label>
                ))}
              </Box>
            </Box>
            <Box sx={{ gridColumn: "1 / -1" }}>
              <AppButton variant="contained" onClick={() => void addExpense()} disabled={!participants.length}>Добавить расход</AppButton>
            </Box>
          </Box>
        ) : (
          <Typography variant="body2" color="text.secondary">Только владелец поездки может добавлять расходы.</Typography>
        )}
      </Box>

      <Divider sx={{ my: 1.5 }} />

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "1.2fr 1fr" } }}>
        <Box>
          <Typography variant="subtitle2" gutterBottom>Расходы ({expenses.length})</Typography>
          {!expenses.length ? <Typography variant="body2" color="text.secondary">Расходов пока нет</Typography> : (
            <Box sx={{ display: "flex", flexDirection: "column", gap: 1 }}>
              {expenses.map(e => {
                const pointId = (e as any).calculator_point_id as string | null | undefined;
                const canFocus = !calculatorPointId && !!pointId && !!onFocusCalculatorPoint;
                return (
                <Box
                  key={e.id}
                  onClick={() => { if (canFocus && pointId) onFocusCalculatorPoint?.(pointId); }}
                  sx={{ p: 1, border: canFocus ? "1px solid #9bbad1" : "1px solid #dbe5ee", borderRadius: 1, bgcolor: canFocus ? "rgba(183,215,239,0.18)" : (embedded ? "rgba(248,251,253,0.55)" : "#f8fbfd"), cursor: canFocus ? "pointer" : "default", "&:hover": canFocus ? { bgcolor: "rgba(183,215,239,0.30)" } : undefined }}
                  title={canFocus ? "Показать калькулятор на карте" : undefined}
                >
                  <Box sx={{ display: "flex", justifyContent: "space-between", gap: 1, alignItems: "flex-start" }}>
                    <Box>
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>{e.title} — {e.amount.toFixed(2)} {e.currency}</Typography>
                      <Typography variant="caption" color="text.secondary">
                        Заплатил(а): {byId[e.paid_by_participant_id || ""] || "—"}; делим: {e.shares.map(s => byId[s.participant_id] || "?").join(", ")}
                      </Typography>
                      {canFocus && <Typography variant="caption" sx={{ display: "block", color: "#1a2b3c", mt: 0.25 }}>На карте: калькулятор точки</Typography>}
                    </Box>
                    {canEdit && <Box sx={{ display: "flex", gap: 0.5 }}>
                      <IconButton size="small" onClick={(ev) => { ev.stopPropagation(); startEditExpense(e); }} title="Редактировать"><EditIcon fontSize="small" /></IconButton>
                      <IconButton size="small" onClick={(ev) => { ev.stopPropagation(); void removeExpense(e.id); }} title="Удалить"><DeleteIcon fontSize="small" /></IconButton>
                    </Box>}
                  </Box>
                </Box>
              ); })}
            </Box>
          )}
        </Box>

        <Box>
          <Typography variant="subtitle2" gutterBottom>Итог</Typography>
          <Typography variant="body2" sx={{ mb: 1 }}>Всего: <strong>{total.toFixed(2)} {currency}</strong></Typography>
          <Box sx={{ mb: 1.5 }}>
            {balances.map(b => (
              <Typography key={b.participant_id} variant="body2" sx={{ color: b.balance > 0.009 ? "#1b7f3a" : b.balance < -0.009 ? "#b23b3b" : "text.secondary" }}>
                {b.name}: {b.balance > 0 ? `получит ${b.balance.toFixed(2)} ${currency}` : b.balance < 0 ? `должен ${Math.abs(b.balance).toFixed(2)} ${currency}` : "в расчёте"}
              </Typography>
            ))}
          </Box>
          <Typography variant="subtitle2" gutterBottom>Кто кому переводит</Typography>
          {!settlements.length ? <Typography variant="body2" color="text.secondary">Все в расчёте</Typography> : settlements.map((s, i) => (
            <Typography key={i} variant="body2">• {s.from_name} → {s.to_name}: <strong>{s.amount.toFixed(2)} {currency}</strong></Typography>
          ))}
        </Box>
      </Box>
      {loading && <Typography variant="caption" color="text.secondary">Обновление...</Typography>}
    </AppCard>
  );
}
