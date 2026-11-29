import { BookOpen, Lock, ShieldCheck } from "lucide-react";

const TIERS = [
  {
    tier: "Tier 1 — Tabular Base Valuation",
    summary:
      "SHA-256 verified CatBoost regressor predicts log-price prior to any image perception, then seals an immutable PricingBaselineSnapshot. Optional numeric powertrain fields remain null-imputed when omitted.",
  },
  {
    tier: "Tier 2 — Visual Damage Perception & Mandatory Human Custody",
    summary:
      "CarDD 6-class YOLO11s perception flags candidate defects when authentic weights are provisioned. On CPU hosts without mounted weights, perception honestly reports PERCEPTION_UNAVAILABLE and enables manual defect entry without fabricating AI detections.",
  },
  {
    tier: "Tier 3 — Strict Repair Governance & Optional Gemini Summary",
    summary:
      "Unverified placeholder catalog costs remain strictly isolated under Informational Only status and never deduct from predicted base price. Gemini reads only governed report facts server-side, preserving a deterministic Markdown fallback.",
  },
];

export function MethodologyPage(): JSX.Element {
  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm">
        <div className="flex items-start gap-4">
          <div className="h-10 w-10 rounded-lg bg-[#0B1E3D] text-white flex items-center justify-center shrink-0">
            <BookOpen className="h-5 w-5" />
          </div>
          <div className="space-y-1.5 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>Frozen Phase 0–8 Engineering Specification</span>
            </div>
            <h2 className="text-lg font-semibold text-slate-900">
              AutoValue India Three-Tier Appraisal Governance
            </h2>
            <p className="text-sm text-slate-600 leading-relaxed">
              Valuation math, visual perception, human defect custody, and repair estimation live
              behind strict server-side invariants so the frontend can never override base pricing
              or bypass human review.
            </p>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        {TIERS.map((item) => (
          <div
            key={item.tier}
            className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm"
          >
            <h3 className="text-sm font-semibold text-slate-900">{item.tier}</h3>
            <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{item.summary}</p>
          </div>
        ))}
      </div>

      <div className="bg-slate-900 text-slate-200 rounded-xl p-5 flex items-start gap-3 text-xs leading-relaxed">
        <Lock className="h-4 w-4 text-blue-400 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-white">Secret Isolation Guarantee: </span>
          <span>
            `GEMINI_API_KEY` and `GEMINI_MODEL_ID` live solely in the backend environment
            (`.env` loaded server-side via `load_dotenv`). No credentials are bundled into Vite or
            exposed to browser state.
          </span>
        </div>
      </div>
    </div>
  );
}
