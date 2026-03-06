import { create } from "zustand";

export type Timeframe = "H1" | "H4" | "D";

interface DashboardState {
  selectedTimeframe: Timeframe;
  visibleIndicators: Set<string>;
  panelCollapse: Record<string, boolean>;
  selectedSignalId: string | null;

  setTimeframe: (tf: Timeframe) => void;
  toggleIndicator: (indicator: string) => void;
  togglePanel: (panelId: string) => void;
  selectSignal: (signalId: string | null) => void;
}

export const useDashboardStore = create<DashboardState>()((set) => ({
  selectedTimeframe: "H1",
  visibleIndicators: new Set<string>(),
  panelCollapse: {},
  selectedSignalId: null,

  setTimeframe: (tf) => set({ selectedTimeframe: tf }),

  toggleIndicator: (indicator) =>
    set((state) => {
      const next = new Set(state.visibleIndicators);
      if (next.has(indicator)) {
        next.delete(indicator);
      } else {
        next.add(indicator);
      }
      return { visibleIndicators: next };
    }),

  togglePanel: (panelId) =>
    set((state) => ({
      panelCollapse: {
        ...state.panelCollapse,
        [panelId]: !state.panelCollapse[panelId],
      },
    })),

  selectSignal: (signalId) => set({ selectedSignalId: signalId }),
}));
