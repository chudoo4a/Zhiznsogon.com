import { AppModal } from "../ui";
import { TripExpensesSection } from "./TripExpensesSection";

export function TripExpensesModal({ tripId, canEdit, open, onClose }: { tripId: string; canEdit: boolean; open: boolean; onClose: () => void }) {
  return (
    <AppModal open={open} onClose={onClose} title="Калькулятор расходов" ariaLabel="Калькулятор расходов" maxWidth={1100}>
      <TripExpensesSection tripId={tripId} canEdit={canEdit} />
    </AppModal>
  );
}
