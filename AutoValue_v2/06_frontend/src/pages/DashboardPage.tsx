import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Cpu,
  Database,
  Eye,
  FileSearch,
  FlaskConical,
  Info,
  PlusCircle,
  Server,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";
import { autoValueApi } from "../api/client";
import { API_BASE_URL } from "../api/config";
import type { MetadataResponse } from "../api/types";
import type { BackendHealthState } from "../components/BackendStatusBadge";
import { useSessionRegistry } from "../context/SessionRegistryContext";
import { formatInr, getReviewStatusMeta } from "../utils/formatters";

export interface DashboardPageProps {
  healthState: BackendHealthState;
}

export function DashboardPage({ healthState }: DashboardPageProps): JSX.Element {
  const { status, health, error, lastCheckedAt } = healthState;
  const { sessions, latestSessionId } = useSessionRegistry();
  const [metadata, setMetadata] = useState<MetadataResponse | null>(null);

  useEffect(() => {
    if (status !== "online") return;
    const controller = new AbortController();
    autoValueApi
      .getMetadata(controller.signal)
      .then((data) => setMetadata(data))
      .catch(() => {
        // Keep metadata null cleanly on transient errors; health alert handles connectivity.
      });
    return () => controller.abort();
  }, [status]);

  return (
    <div className="space-y-6">
      {/* Greeting & Dashboard Banner */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-md bg-blue-50 text-blue-700 text-xs font-medium border border-blue-200">
              <Server className="h-3.5 w-3.5" />
              <span>AutoValue India • Backend: {API_BASE_URL}</span>
            </div>
            <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
              Welcome to AutoValue India
            </h2>
            <p className="text-sm text-slate-600 leading-relaxed">
              Manage governed used-car appraisals from tabular CatBoost base pricing through
              optional CarDD image inspection, human defect custody, and strict repair governance.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <Link
              to="/appraisals/ai-demo"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-colors shadow-sm"
            >
              <Sparkles className="h-4 w-4" />
              <span>AI-Only Demo</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/appraisals/new"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-white text-slate-700 text-sm font-medium border border-slate-300 hover:bg-slate-50 transition-colors"
            >
              <PlusCircle className="h-4 w-4" />
              <span>Governed Review</span>
            </Link>
            <Link
              to={latestSessionId ? `/appraisals/sessions/${latestSessionId}` : "/appraisals/history"}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-white text-slate-700 text-sm font-medium border border-slate-300 hover:bg-slate-50 transition-colors"
            >
              <FileSearch className="h-4 w-4" />
              <span>View Appraisal</span>
            </Link>
            <Link
              to="/model-lab"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 transition-colors"
            >
              <FlaskConical className="h-4 w-4" />
              <span>Model Laboratory</span>
            </Link>
          </div>
        </div>
      </section>

      {/* Offline backend warning */}
      {status === "offline" && (
        <section
          role="alert"
          className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3 text-amber-900"
        >
          <AlertCircle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
          <div className="text-sm space-y-1">
            <div className="font-semibold">Backend server is currently unreachable</div>
            <p className="text-amber-800">
              {error ?? "Could not connect to FastAPI."} Start the API server from{" "}
              <code className="px-1.5 py-0.5 rounded bg-amber-100 text-xs font-mono">
                AutoValue_v2/05_backend
              </code>{" "}
              with{" "}
              <code className="px-1.5 py-0.5 rounded bg-amber-100 text-xs font-mono">
                python -m uvicorn api_app:app --host 127.0.0.1 --port 8000
              </code>{" "}
              and click refresh in the header.
            </p>
          </div>
        </section>
      )}

      {/* Quick Actions Cards */}
      <section className="space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Quick Actions
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Link
            to="/appraisals/new"
            className="group bg-white border border-slate-200 hover:border-blue-400 rounded-xl p-5 shadow-sm transition-all flex flex-col justify-between"
          >
            <div className="space-y-2">
              <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 border border-blue-200 flex items-center justify-center">
                <PlusCircle className="h-5 w-5" />
              </div>
              <div className="text-base font-semibold text-slate-900">Value My Car</div>
              <p className="text-xs text-slate-600 leading-relaxed">
                Enter vehicle specifications, upload optional exterior/interior photos, complete
                human review, and generate a governed appraisal report.
              </p>
            </div>
            <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 group-hover:translate-x-0.5 transition-transform">
              <span>Start Valuation</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </Link>

          <Link
            to={latestSessionId ? `/appraisals/sessions/${latestSessionId}` : "/appraisals/history"}
            className="group bg-white border border-slate-200 hover:border-blue-400 rounded-xl p-5 shadow-sm transition-all flex flex-col justify-between"
          >
            <div className="space-y-2">
              <div className="h-10 w-10 rounded-lg bg-slate-100 text-slate-700 border border-slate-200 flex items-center justify-center">
                <FileSearch className="h-5 w-5" />
              </div>
              <div className="text-base font-semibold text-slate-900">View Appraisal</div>
              <p className="text-xs text-slate-600 leading-relaxed">
                {latestSessionId
                  ? `Open your most recent session (${latestSessionId.slice(0, 8)}…) or inspect any active session ID.`
                  : "Inspect active backend sessions by session ID from the current in-memory runtime."}
              </p>
            </div>
            <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 group-hover:text-blue-600 transition-colors">
              <span>{latestSessionId ? "Open Latest Session" : "Open Session Ledger"}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </Link>

          <Link
            to="/model-lab"
            className="group bg-white border border-slate-200 hover:border-blue-400 rounded-xl p-5 shadow-sm transition-all flex flex-col justify-between"
          >
            <div className="space-y-2">
              <div className="h-10 w-10 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 flex items-center justify-center">
                <FlaskConical className="h-5 w-5" />
              </div>
              <div className="text-base font-semibold text-slate-900">Model Laboratory</div>
              <p className="text-xs text-slate-600 leading-relaxed">
                Explore verified CatBoost benchmark leaderboards, CarDD validation scores, and
                dataset provenance directly from `/api/model-lab/evidence`.
              </p>
            </div>
            <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-700 group-hover:translate-x-0.5 transition-transform">
              <span>Inspect Model Evidence</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </Link>
        </div>
      </section>

      {/* Live Backend Tier Readiness */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Live Backend Readiness & Governance Status
          </h3>
          {lastCheckedAt && (
            <span className="text-xs text-slate-500">Last checked: {lastCheckedAt}</span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          {/* Tier 1 */}
          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-800 font-semibold text-sm">
                <Cpu className="h-4 w-4 text-blue-600" />
                <span>Tier 1: Pricing Ready</span>
              </div>
              <span
                className={`text-xs font-medium px-2 py-0.5 rounded-full border ${
                  health?.catboost_loaded
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : "bg-slate-100 text-slate-600 border-slate-200"
                }`}
              >
                {health ? (health.catboost_loaded ? "Verified" : "Offline") : "Standby"}
              </span>
            </div>
            <div className="text-xs text-slate-600 space-y-1.5">
              <div>
                <span className="text-slate-400">Model: </span>
                <span className="font-mono text-slate-800 break-all">
                  {health?.catboost_model_identifier ?? "—"}
                </span>
              </div>
              <div>
                <span className="text-slate-400">SHA-256: </span>
                <span className="font-mono text-slate-800">
                  {health?.catboost_sha256 ? `${health.catboost_sha256.slice(0, 12)}…` : "—"}
                </span>
              </div>
              {metadata && (
                <div>
                  <span className="text-slate-400">Vocabulary: </span>
                  <span className="font-medium text-slate-800">
                    {metadata.trained_brands.length} brands · {metadata.trained_models.length}{" "}
                    models
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Tier 2 */}
          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-800 font-semibold text-sm">
                <Eye className="h-4 w-4 text-blue-600" />
                <span>Tier 2: Perception</span>
              </div>
              <span
                className={`text-xs font-medium px-2 py-0.5 rounded-full border ${
                  health?.perception_configured
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : "bg-amber-50 text-amber-800 border-amber-200"
                }`}
              >
                {health
                  ? health.perception_configured
                    ? "CarDD Mounted"
                    : "Weights Absent"
                  : "Standby"}
              </span>
            </div>
            <div className="text-xs text-slate-600 space-y-1.5">
              <div>
                <span className="text-slate-400">Status: </span>
                <span className="font-mono text-slate-800">
                  {health
                    ? health.cardd_model_identifier ?? "PERCEPTION_UNAVAILABLE"
                    : "—"}
                </span>
              </div>
              <p className="text-slate-500 leading-relaxed">
                {health?.perception_configured
                  ? "Automated detections start PENDING_REVIEW and require human audit."
                  : "Uploaded photos enter transparent manual defect entry without fabricating AI detections."}
              </p>
            </div>
          </div>

          {/* Tier 3 */}
          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-800 font-semibold text-sm">
                <Wrench className="h-4 w-4 text-blue-600" />
                <span>Tier 3: Repair Policy</span>
              </div>
              <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                Strict Governance
              </span>
            </div>
            <div className="text-xs text-slate-600 space-y-1.5">
              <div>
                <span className="text-slate-400">Catalog: </span>
                <span className="font-mono text-slate-800 break-all">
                  {health?.repair_catalog_verification_status ?? "—"}
                </span>
              </div>
              <p className="text-slate-500 leading-relaxed">
                Placeholder repair figures stay informational only and never mutate base prices.
              </p>
            </div>
          </div>

          {/* Gemini & Custody */}
          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-800 font-semibold text-sm">
                <Sparkles className="h-4 w-4 text-blue-600" />
                <span>Explanation Layer</span>
              </div>
              <span
                className={`text-xs font-medium px-2 py-0.5 rounded-full border ${
                  health?.gemini_configured
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : "bg-slate-100 text-slate-700 border-slate-200"
                }`}
              >
                {health ? (health.gemini_configured ? "Gemini Live" : "Fallback Active") : "Standby"}
              </span>
            </div>
            <div className="text-xs text-slate-600 space-y-1.5">
              <div className="flex items-center gap-1.5 text-slate-700">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                <span>API key strictly server-side</span>
              </div>
              <p className="text-slate-500 leading-relaxed">
                {health?.gemini_configured
                  ? "Gemini summarizes already-governed outputs without recalculating prices."
                  : "Deterministic Markdown fallback generates structured summaries when key is absent."}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Current Runtime In-Memory Sessions + Memory Limitation Notice */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Active Runtime Sessions ({sessions.length})
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Only real appraisal sessions created or inspected during this browser session are
                shown.
              </p>
            </div>
            <Link
              to="/appraisals/history"
              className="text-xs font-semibold text-blue-600 hover:text-blue-700"
            >
              Open Lookup & Ledger →
            </Link>
          </div>

          {sessions.length === 0 ? (
            <div className="border border-dashed border-slate-300 rounded-lg p-6 text-center">
              <p className="text-sm font-medium text-slate-700">No appraisal sessions yet</p>
              <p className="text-xs text-slate-500 mt-1">
                Start a vehicle valuation to create a server-custodied session.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {sessions.slice(0, 5).map((item) => {
                const reviewMeta = getReviewStatusMeta(item.review_status);
                const brand = String(item.tier1_pricing.features_used.brand ?? "Vehicle");
                const model = String(item.tier1_pricing.features_used.model ?? "");
                return (
                  <div
                    key={item.session_id}
                    className="py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2"
                  >
                    <div>
                      <div className="text-sm font-semibold text-slate-900">
                        {brand} {model}{" "}
                        <span className="font-mono text-xs font-normal text-slate-500">
                          ({item.session_id.slice(0, 8)}…)
                        </span>
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5">
                        Base Price: {formatInr(item.tier1_pricing.predicted_base_price)} ·{" "}
                        {item.assessment_state}
                      </div>
                    </div>
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`text-xs font-medium px-2.5 py-0.5 rounded-full border ${reviewMeta.classes}`}
                      >
                        {reviewMeta.label}
                      </span>
                      <Link
                        to={`/appraisals/sessions/${item.session_id}`}
                        className="text-xs font-semibold text-blue-600 hover:text-blue-700"
                      >
                        Open →
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="lg:col-span-4 bg-slate-900 text-slate-100 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-blue-300 text-xs font-semibold uppercase tracking-wider">
            <Database className="h-4 w-4" />
            <span>In-Memory Scope Notice</span>
          </div>
          <h4 className="text-sm font-semibold text-white">No Persistent Database Yet</h4>
          <p className="text-xs text-slate-300 leading-relaxed">
            The current FastAPI backend keeps sessions in process memory to preserve Phase 7B/8
            custody guarantees cleanly. Restarting the backend clears active sessions.
          </p>
          <div className="flex items-start gap-2 rounded-lg bg-slate-800/80 border border-slate-700 p-3 text-[11px] text-slate-300 leading-relaxed">
            <Info className="h-4 w-4 text-blue-400 shrink-0 mt-0.5" />
            <span>
              Global totals, average valuations, saved cars, and user profiles are intentionally
              omitted rather than mocked.
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}
