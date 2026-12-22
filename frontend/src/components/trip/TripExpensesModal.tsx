import { AppModal } from "../ui";
import { TripExpensesSection } from "./TripExpensesSection";

export function TripExpensesModal({ tripId, canEdit, open, onClose, calculatorPointId = null, title, onChanged }: { tripId: string; canEdit: boolean; open: boolean; onClose: () => void; calculatorPointId?: string | null; title?: string; onChanged?: () => void }) {
  return (
    <AppModal open={open} onClose={onClose} title={title || (calculatorPointId ? "Калькулятор точки" : "Калькулятор расходов")} ariaLabel="Калькулятор расходов" maxWidth={1100}>
      <TripExpensesSection tripId={tripId} canEdit={canEdit} calculatorPointId={calculatorPointId} onChanged={onChanged} />
    </AppModal>
  );
}
