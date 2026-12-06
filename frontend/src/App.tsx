import { useCallback, useEffect, useState } from "react";
import { fetchHealth, fetchRunById, fetchRuns } from "./api/client";
import { ComparisonView } from "./components/ComparisonView";
import { FindingsView } from "./components/FindingsView";
import { OverviewView } from "./components/OverviewView";
import { Sidebar, type ScreenId } from "./components/Sidebar";
import { UploadView } from "./components/UploadView";
import type {
  HealthResponse,
  ProcurementAnalysisReport,
  RunSummaryItem,
} from "./types/procurement";

export function App() {
  const [activeScreen, setActiveScreen] = useState<ScreenId>("upload");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [runs, setRuns] = useState<RunSummaryItem[]>([]);
  const [report, setReport] = useState<ProcurementAnalysisReport | null>(null);

  const refreshMetadata = useCallback(async () => {
    try {
      const [h, r] = await Promise.all([fetchHealth(), fetchRuns()]);
      setHealth(h);
      setRuns(r);
    } catch {
      // Backend may still be starting up
    }
  }, []);

  useEffect(() => {
    refreshMetadata();
  }, [refreshMetadata]);

  function handleAnalysisComplete(newReport: ProcurementAnalysisReport) {
    setReport(newReport);
    setActiveScreen("overview");
    refreshMetadata();
  }

  async function handleSelectRun(runId: string) {
    try {
      const loaded = await fetchRunById(runId);
      setReport(loaded);
      if (activeScreen === "upload") {
        setActiveScreen("overview");
      }
    } catch {
      // ignore failed run load
    }
  }

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <Sidebar
        activeScreen={activeScreen}
        onNavigate={setActiveScreen}
        health={health}
        runs={runs}
        activeRunId={report?.run_id ?? null}
        onSelectRun={handleSelectRun}
      />

      <main className="flex-1 min-w-0 p-6 lg:p-8 overflow-y-auto">
        {activeScreen === "overview" && (
          <OverviewView report={report} onNavigate={setActiveScreen} />
        )}
        {activeScreen === "upload" && (
          <UploadView onAnalysisComplete={handleAnalysisComplete} />
        )}
        {activeScreen === "comparison" && <ComparisonView report={report} />}
        {activeScreen === "findings" && <FindingsView report={report} />}
      </main>
    </div>
  );
}

export default App;
