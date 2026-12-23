import { AppButton, AppModal } from "../ui";

type RouteSegment = { id: string; pointIdxs: number[]; color: string; comment?: string | null };

export function TripRouteSegmentModal(props: {
  activeSegmentId: string | null;
  routeSegments: RouteSegment[];
  setActiveSegmentId: (v: string | null) => void;
  updateRouteSegmentComment: (segId: string, comment: string) => void;
  deleteRouteSegment: (segId: string) => void;
}) {
  const { activeSegmentId, routeSegments } = props;
  if (!activeSegmentId) return null;
  const seg = routeSegments.find((s) => s.id === activeSegmentId);
  if (!seg) return null;
  const idx = routeSegments.findIndex((s) => s.id === activeSegmentId);
  return (
    <AppModal
      open
      onClose={() => props.setActiveSegmentId(null)}
      ariaLabel={`Отрезок ${idx + 1}`}
      maxWidth={520}
      zIndex={3000}
      showCloseButton={false}
      title={
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ width: 14, height: 14, borderRadius: 3, background: seg.color, display: "inline-block" }} />
          <strong>Отрезок {idx + 1}</strong>
          <span style={{ color: "#5b6a75", fontSize: 12 }}>({seg.pointIdxs.length} точек)</span>
        </div>
      }
    >
      <label style={{ display: "block", fontSize: 13, marginBottom: 6, color: "#1a2b3c" }}>Комментарий</label>
      <textarea
        value={seg.comment || ""}
        onChange={(e) => props.updateRouteSegmentComment(seg.id, e.target.value)}
        rows={5}
        style={{ width: "100%", boxSizing: "border-box", padding: 8, border: "1px solid #9bbad1", borderRadius: 6, resize: "vertical", background: "#fff" }}
        placeholder="Комментарий к отрезку..."
      />
      <div style={{ marginTop: 10, display: "flex", gap: 8, justifyContent: "flex-end" }}>
        <AppButton size="small" variant="outlined" color="error" onClick={() => { props.deleteRouteSegment(seg.id); }}>Удалить отрезок</AppButton>
        <AppButton size="small" variant="contained" onClick={() => props.setActiveSegmentId(null)}>Закрыть</AppButton>
      </div>
    </AppModal>
  );
}
