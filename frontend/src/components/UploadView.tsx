import { useState, type FormEvent } from "react";
import { AlertCircle, FileText, Loader2, Play, UploadCloud } from "lucide-react";
import { analyzeDocuments, runSyntheticDemo } from "../api/client";
import type { ProcurementAnalysisReport } from "../types/procurement";

interface UploadViewProps {
  onAnalysisComplete: (report: ProcurementAnalysisReport) => void;
}

export function UploadView({ onAnalysisComplete }: UploadViewProps) {
  const [projectName, setProjectName] = useState("Northbridge Civic Center HVAC Package");
  const [specFile, setSpecFile] = useState<File | null>(null);
  const [bidFiles, setBidFiles] = useState<File[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!specFile) {
      setError("Please select a project specification PDF.");
      return;
    }
    if (bidFiles.length < 2) {
      setError("Please select at least two vendor quotation/submittal PDFs.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const report = await analyzeDocuments(projectName, specFile, bidFiles);
      onAnalysisComplete(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  async function handleRunDemo() {
    setError(null);
    setLoading(true);
    try {
      const report = await runSyntheticDemo();
      onAnalysisComplete(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run synthetic demo.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Document Upload & Analysis</h1>
        <p className="text-sm text-slate-600 mt-1">
          Ingest 1 project specification PDF and 2+ vendor quotation/submittal PDFs page-by-page.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 flex items-start gap-2.5">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>{error}</div>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5"
      >
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
            Project Name
          </label>
          <input
            type="text"
            value={projectName}
            onChange={(e) => setProjectName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="e.g., Northbridge Civic Center HVAC"
            disabled={loading}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="border border-dashed border-slate-300 rounded-lg p-4 bg-slate-50/70">
            <label className="block text-xs font-semibold text-slate-700 mb-2">
              1. Project Specification PDF
            </label>
            <input
              type="file"
              accept=".pdf,application/pdf"
              disabled={loading}
              onChange={(e) => setSpecFile(e.target.files?.[0] ?? null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
            />
            {specFile && (
              <div className="mt-2 text-xs text-slate-700 flex items-center gap-1.5 font-mono">
                <FileText className="w-3.5 h-3.5 text-blue-600" />
                {specFile.name}
              </div>
            )}
          </div>

          <div className="border border-dashed border-slate-300 rounded-lg p-4 bg-slate-50/70">
            <label className="block text-xs font-semibold text-slate-700 mb-2">
              2. Vendor Quotation / Submittal PDFs (2+)
            </label>
            <input
              type="file"
              accept=".pdf,application/pdf"
              multiple
              disabled={loading}
              onChange={(e) => setBidFiles(Array.from(e.target.files ?? []))}
              className="block w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
            />
            {bidFiles.length > 0 && (
              <ul className="mt-2 space-y-1 text-xs text-slate-700 font-mono">
                {bidFiles.map((f) => (
                  <li key={f.name} className="flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 text-blue-600" />
                    {f.name}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 disabled:opacity-60"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Running Specialist Agents...
              </>
            ) : (
              <>
                <UploadCloud className="w-4 h-4" />
                Run Bid-to-Spec Analysis
              </>
            )}
          </button>
        </div>
      </form>

      <div className="bg-slate-900 text-slate-100 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-sm font-semibold">Synthetic Procurement Demo Package</div>
          <p className="text-xs text-slate-400 mt-0.5">
            Runs the real FastAPI pipeline (<code className="text-slate-300">POST /demo/run</code>) on
            synthetic HVAC spec &amp; vendor PDFs. All demo companies and figures are fictional.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRunDemo}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-white text-slate-900 text-xs font-semibold hover:bg-slate-100 disabled:opacity-60"
        >
          {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
          Load &amp; Run Synthetic Demo
        </button>
      </div>
    </div>
  );
}
