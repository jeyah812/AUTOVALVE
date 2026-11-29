import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, ArrowRight, History, Info, Loader2, PlusCircle, Search } from "lucide-react";
import { autoValueApi } from "../api/client";
import { useSessionRegistry } from "../context/SessionRegistryContext";
import {
  formatInr,
  getAssessmentStateMeta,
  getReviewStatusMeta,
} from "../utils/formatters";

export function AppraisalHistoryPage(): JSX.Element {
  const navigate = useNavigate();
  const { sessions, upsertSession } = useSessionRegistry();
  const [lookupId, setLookupId] = useState("");
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);

  async function handleLookup(e: FormEvent) {
    e.preventDefault();
    const cleaned = lookupId.trim();
    if (!cleaned) return;
    setLookupLoading(true);
    setLookupError(null);
    try {
      const session = await autoValueApi.getSession(cleaned);
      upsertSession(session);
      navigate(`/appraisals/sessions/${session.session_id}`);
    } catch (err) {
      setLookupError(
        err instanceof Error ? err.message : `Session "${cleaned}" could not be retrieved.`
      );
    } finally {
      setLookupLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="bg-blue-50 border border-blue-200 rounded-xl p-5 flex items-start gap-3">
        <Info className="h-5 w-5 text-blue-700 shrink-0 mt-0.5" />
        <div className="space-y-1 text-xs text-blue-950 leading-relaxed">
          <div className="font-semibold text-sm">
            In-Memory Session Ledger (No Persistent Database)
          </div>
          <p>
            AutoValue India currently holds appraisal sessions strictly in backend server memory.
            Sessions listed below reflect real appraisals created or retrieved during this browser
            session; no synthetic saved cars or persistent history are simulated.
          </p>
        </div>
      </section>

      {/* Session ID lookup */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Lookup Existing Backend Session
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Retrieve any active in-memory session using its UUID via{" "}
              <code className="px-1 py-0.5 bg-slate-100 rounded font-mono">
                GET /api/appraisals/sessions/&#123;session_id&#125;
              </code>
              .
            </p>
          </div>
          <Link
            to="/appraisals/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 transition-colors shrink-0"
          >
            <PlusCircle className="h-4 w-4" />
            <span>New Appraisal</span>
          </Link>
        </div>

        <form onSubmit={handleLookup} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={lookupId}
              onChange={(e) => setLookupId(e.target.value)}
              placeholder="Enter backend session UUID (e.g. 8f4c12...)"
              className="w-full pl-9 pr-3 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <button
            type="submit"
            disabled={lookupLoading || !lookupId.trim()}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50 transition-colors"
          >
            {lookupLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            <span>Fetch Session</span>
          </button>
        </form>

        {lookupError && (
          <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 flex items-center gap-2 text-xs text-rose-800">
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
            <span>{lookupError}</span>
          </div>
        )}
      </section>

      {/* Runtime table */}
      <section className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-blue-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Runtime Sessions ({sessions.length})
            </h3>
          </div>
        </div>

        {sessions.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <p className="text-sm font-medium text-slate-700">
              No appraisal sessions created in this browser session
            </p>
            <p className="text-xs text-slate-500">
              Complete a vehicle valuation or look up an active backend session ID above.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3 font-semibold">Vehicle</th>
                  <th className="px-5 py-3 font-semibold">Session ID</th>
                  <th className="px-5 py-3 font-semibold">Base Price</th>
                  <th className="px-5 py-3 font-semibold">Assessment State</th>
                  <th className="px-5 py-3 font-semibold">Review Status</th>
                  <th className="px-5 py-3 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {sessions.map((item) => {
                  const brand = String(item.tier1_pricing.features_used.brand ?? "Vehicle");
                  const model = String(item.tier1_pricing.features_used.model ?? "");
                  const stateMeta = getAssessmentStateMeta(item.assessment_state);
                  const reviewMeta = getReviewStatusMeta(item.review_status);
                  return (
                    <tr key={item.session_id} className="hover:bg-slate-50">
                      <td className="px-5 py-3.5 font-semibold text-slate-900">
                        {brand} {model}
                      </td>
                      <td className="px-5 py-3.5 font-mono text-slate-600">
                        {item.session_id.slice(0, 12)}…
                      </td>
                      <td className="px-5 py-3.5 font-medium text-slate-900">
                        {formatInr(item.tier1_pricing.predicted_base_price)}
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full border text-[11px] font-medium ${stateMeta.classes}`}
                        >
                          {stateMeta.label}
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full border text-[11px] font-medium ${reviewMeta.classes}`}
                        >
                          {reviewMeta.label}
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        <Link
                          to={`/appraisals/sessions/${item.session_id}`}
                          className="inline-flex items-center gap-1 text-blue-600 font-semibold hover:text-blue-700"
                        >
                          <span>{item.final_report ? "View Report" : "Continue"}</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
