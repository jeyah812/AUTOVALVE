import { useEffect, useState } from "react";
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  Database,
  Eye,
  FlaskConical,
  Image as ImageIcon,
  Info,
  Loader2,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { autoValueApi, resolveApiUrl } from "../api/client";
import type { ModelLabEvidenceResponse } from "../api/types";
import { formatInr, formatNumber } from "../utils/formatters";

export function ModelLaboratoryPage(): JSX.Element {
  const [evidence, setEvidence] = useState<ModelLabEvidenceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    autoValueApi
      .getModelLabEvidence(controller.signal)
      .then((data) => {
        setEvidence(data);
        setError(null);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : "Failed to load model evidence.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, []);

  if (loading) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-10 flex items-center justify-center gap-3 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        <span>Loading verified experimental evidence from /api/model-lab/evidence…</span>
      </div>
    );
  }

  if (error || !evidence) {
    return (
      <div
        role="alert"
        className="bg-rose-50 border border-rose-200 rounded-xl p-6 flex items-start gap-3 text-rose-900"
      >
        <AlertCircle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
        <div className="text-sm space-y-1">
          <div className="font-semibold">Unable to load Model Laboratory evidence</div>
          <p className="text-rose-800">{error ?? "Unknown API error."}</p>
        </div>
      </div>
    );
  }

  const pricingChartData = evidence.pricing_leaderboard.map((row) => ({
    model: row.model.replace(" Regressor", "").replace(" Regression", ""),
    mae_inr: Math.round(row.mae_inr),
    rmse_inr: Math.round(row.rmse_inr),
    r2: row.r2,
  }));

  const yoloChartData = [
    {
      metric: "Precision",
      val_810: Number((evidence.yolo_validation.val_810_metrics.precision * 100).toFixed(1)),
      test_374: Number((evidence.yolo_validation.test_374_metrics.precision * 100).toFixed(1)),
    },
    {
      metric: "Recall",
      val_810: Number((evidence.yolo_validation.val_810_metrics.recall * 100).toFixed(1)),
      test_374: Number((evidence.yolo_validation.test_374_metrics.recall * 100).toFixed(1)),
    },
    {
      metric: "mAP@50",
      val_810: Number((evidence.yolo_validation.val_810_metrics.map50 * 100).toFixed(1)),
      test_374: Number((evidence.yolo_validation.test_374_metrics.map50 * 100).toFixed(1)),
    },
    {
      metric: "mAP@50-95",
      val_810: Number((evidence.yolo_validation.val_810_metrics.map50_95 * 100).toFixed(1)),
      test_374: Number((evidence.yolo_validation.test_374_metrics.map50_95 * 100).toFixed(1)),
    },
  ];

  const colabSample = evidence.yolo_validation.colab_t4_20_image_sample;
  const selectedModel = evidence.pricing_leaderboard.find(
    (m) => m.status === "SELECTED_PRODUCTION"
  );

  return (
    <div className="space-y-6">
      {/* Epistemic Distinction Banner */}
      <section className="bg-blue-50 border border-blue-200 rounded-xl p-5 flex items-start gap-3">
        <Info className="h-5 w-5 text-blue-700 shrink-0 mt-0.5" />
        <div className="space-y-1 text-sm text-blue-950">
          <div className="font-semibold">
            Historical Experimental Benchmark Evidence (Distinct from Live Session Telemetry)
          </div>
          <p className="text-xs text-blue-900 leading-relaxed">
            Every number below is served live from{" "}
            <code className="px-1.5 py-0.5 rounded bg-blue-100 font-mono">
              GET /api/model-lab/evidence
            </code>{" "}
            representing frozen Phase 3–5 offline validation runs and sample CSV checks — not live
            production customer traffic.
          </p>
        </div>
      </section>

      {/* Key Summary Strip */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Selected Pricing Model
          </div>
          <div className="text-lg font-bold text-slate-900 mt-1">
            {selectedModel?.model ?? "CatBoost Regressor"}
          </div>
          <div className="text-xs text-emerald-700 font-medium mt-1">
            Holdout R²: {selectedModel ? selectedModel.r2.toFixed(4) : "—"} · MAE:{" "}
            {selectedModel ? formatInr(selectedModel.mae_inr) : "—"}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            CarDekho Modeling Dataset
          </div>
          <div className="text-lg font-bold text-slate-900 mt-1">
            {formatNumber(evidence.datasets.cardekho.modeling_rows)} rows
          </div>
          <div className="text-xs text-slate-600 mt-1">
            {formatNumber(evidence.datasets.cardekho.train_rows)} train /{" "}
            {formatNumber(evidence.datasets.cardekho.test_rows)} test ({evidence.datasets.cardekho.split})
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            CarDD Held-Out Test2017
          </div>
          <div className="text-lg font-bold text-slate-900 mt-1">
            mAP@50 {(evidence.yolo_validation.test_374_metrics.map50 * 100).toFixed(1)}%
          </div>
          <div className="text-xs text-slate-600 mt-1">
            Precision {(evidence.yolo_validation.test_374_metrics.precision * 100).toFixed(1)}% ·
            Recall {(evidence.yolo_validation.test_374_metrics.recall * 100).toFixed(1)}%
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Repair Catalog Coverage
          </div>
          <div className="text-lg font-bold text-slate-900 mt-1">
            {evidence.repair_catalog_status.populated_combinations} /{" "}
            {evidence.repair_catalog_status.total_combinations} classes×severity
          </div>
          <div className="text-xs text-amber-700 font-medium mt-1">
            {evidence.repair_catalog_status.verification_status}
          </div>
        </div>
      </section>

      {/* Pricing Model Performance & Baseline Comparison */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
              <BarChart3 className="h-5 w-5 text-blue-600" />
              <h2>Pricing Model Performance & Baseline Comparison</h2>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Target transform: {evidence.datasets.cardekho.target_transform}. Lower MAE and RMSE
              indicate tighter INR valuation error.
            </p>
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={pricingChartData} margin={{ top: 10, right: 20, left: 10, bottom: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis
                dataKey="model"
                tick={{ fontSize: 11, fill: "#475569" }}
                interval={0}
                angle={-12}
                textAnchor="end"
                height={52}
              />
              <YAxis
                tick={{ fontSize: 11, fill: "#475569" }}
                tickFormatter={(v) => `₹${Math.round(Number(v) / 1000)}k`}
              />
              <Tooltip
                formatter={(value: number, name: string) => [
                  formatInr(value),
                  name === "mae_inr" ? "MAE (INR)" : "RMSE (INR)",
                ]}
              />
              <Legend />
              <Bar dataKey="mae_inr" name="MAE (INR)" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Bar dataKey="rmse_inr" name="RMSE (INR)" fill="#0F172A" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Full Leaderboard Table */}
        <div className="overflow-x-auto border border-slate-200 rounded-lg">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 uppercase tracking-wider">
              <tr>
                <th className="px-4 py-2.5 font-semibold">Model</th>
                <th className="px-4 py-2.5 font-semibold">MAE</th>
                <th className="px-4 py-2.5 font-semibold">RMSE</th>
                <th className="px-4 py-2.5 font-semibold">R²</th>
                <th className="px-4 py-2.5 font-semibold">Governance Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {evidence.pricing_leaderboard.map((row) => (
                <tr key={row.model} className="hover:bg-slate-50/70">
                  <td className="px-4 py-2.5 font-medium text-slate-900">{row.model}</td>
                  <td className="px-4 py-2.5 text-slate-700">{formatInr(row.mae_inr)}</td>
                  <td className="px-4 py-2.5 text-slate-700">{formatInr(row.rmse_inr)}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-800">{row.r2.toFixed(4)}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                        row.status === "SELECTED_PRODUCTION"
                          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                          : row.status === "EXCLUDED"
                          ? "bg-rose-50 text-rose-700 border-rose-200"
                          : "bg-slate-100 text-slate-700 border-slate-200"
                      }`}
                    >
                      {row.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Exp 2 Hybrid Ablation Exclusion Note */}
        <div className="rounded-lg bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-xs text-amber-950">
          <ShieldAlert className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Exp 2 Hybrid Ablation Exclusion: </span>
            <span>{evidence.exp2_hybrid_exclusion.note}</span>
          </div>
        </div>
      </section>

      {/* CarDD Damage Detection Metrics */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
            <Eye className="h-5 w-5 text-blue-600" />
            <h2>CarDD YOLO11s Validation vs Held-Out Test2017</h2>
          </div>
          <p className="text-xs text-slate-500">
            Held-out benchmark: {evidence.datasets.cardd.heldout_test_split}. Values displayed in
            percentage points.
          </p>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={yoloChartData} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="metric" tick={{ fontSize: 12, fill: "#475569" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} unit="%" />
                <Tooltip formatter={(value: number) => `${value}%`} />
                <Legend />
                <Bar
                  dataKey="val_810"
                  name="Val Split (810 images)"
                  fill="#64748B"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="test_374"
                  name="Test2017 Split (374 images)"
                  fill="#2563EB"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3.5 text-xs space-y-1.5">
            <div>
              <span className="font-semibold text-slate-700">Authentic CarDD SHA-256: </span>
              <span className="font-mono text-emerald-700 break-all">
                {evidence.yolo_validation.authentic_sha256}
              </span>
            </div>
            <div>
              <span className="font-semibold text-slate-700">Rejected Local COCO SHA-256: </span>
              <span className="font-mono text-rose-700 break-all">
                {evidence.yolo_validation.rejected_local_coco_sha256}
              </span>
            </div>
          </div>
        </div>

        {/* 20-image Colab T4 Sample + Weak Classes */}
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
            <FlaskConical className="h-5 w-5 text-blue-600" />
            <h2>Colab T4 20-Image Diagnostic Sample</h2>
          </div>
          <p className="text-xs text-slate-600 leading-relaxed">{colabSample.scope_note}</p>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Detections (TP / FP / FN)</div>
              <div className="text-sm font-bold text-slate-900 mt-0.5">
                {colabSample.detections} ({colabSample.tp} / {colabSample.fp} / {colabSample.fn})
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Sample Precision / Recall</div>
              <div className="text-sm font-bold text-slate-900 mt-0.5">
                {(colabSample.precision * 100).toFixed(1)}% /{" "}
                {(colabSample.recall * 100).toFixed(1)}%
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Sample F1 Score</div>
              <div className="text-sm font-bold text-slate-900 mt-0.5">
                {(colabSample.f1 * 100).toFixed(1)}%
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Mean Call Latency</div>
              <div className="text-sm font-bold text-slate-900 mt-0.5">
                {colabSample.mean_wall_clock_call_ms.toFixed(1)} ms
              </div>
            </div>
          </div>

          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-950 space-y-1">
            <div className="font-semibold">Observed Weak-Class Recall in 20-Image Sample</div>
            <div>
              Scratch recall: {(colabSample.weak_classes.scratch_recall * 100).toFixed(1)}% · Crack
              recall: {(colabSample.weak_classes.crack_recall * 100).toFixed(1)}%
            </div>
            <p className="text-amber-800 pt-1">
              Human inspection remains mandatory to catch subtle surface scratches or cracks.
            </p>
          </div>
        </div>
      </section>

      {/* Datasets & Repair Catalog */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
            <Database className="h-5 w-5 text-blue-600" />
            <h2>Dataset Provenance & Split Integrity</h2>
          </div>

          <div className="space-y-3 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-4 space-y-1">
              <div className="font-semibold text-slate-900">CarDekho (Tabular Pricing)</div>
              <p className="text-slate-600">
                Raw: {formatNumber(evidence.datasets.cardekho.raw_rows)} → Cleaned:{" "}
                {formatNumber(evidence.datasets.cardekho.cleaned_rows)} → Modeling:{" "}
                {formatNumber(evidence.datasets.cardekho.modeling_rows)} ({evidence.datasets.cardekho.train_rows} train /{" "}
                {evidence.datasets.cardekho.test_rows} test). Duplicate twin overlap:{" "}
                {evidence.datasets.cardekho.duplicate_twin_overlap.count} pairs (MAE delta{" "}
                {formatInr(evidence.datasets.cardekho.duplicate_twin_overlap.mae_delta_inr)}).
              </p>
            </div>

            <div className="rounded-lg bg-slate-50 border border-slate-200 p-4 space-y-1">
              <div className="font-semibold text-slate-900">CarDD (Damage Perception)</div>
              <p className="text-slate-600">
                {formatNumber(evidence.datasets.cardd.total_images)} images,{" "}
                {formatNumber(evidence.datasets.cardd.total_annotations)} annotations across 6
                classes: {evidence.datasets.cardd.classes.join(", ")}.
              </p>
            </div>

            <div className="rounded-lg bg-rose-50 border border-rose-200 p-4 space-y-1">
              <div className="font-semibold text-rose-900">DVM-CAR (Excluded from Pricing)</div>
              <p className="text-rose-800">
                {formatNumber(evidence.datasets.dvm_car.ads)} ads /{" "}
                {formatNumber(evidence.datasets.dvm_car.images)} images —{" "}
                {evidence.datasets.dvm_car.pricing_status}.
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
            <Wrench className="h-5 w-5 text-blue-600" />
            <h2>Repair Catalog & Governance Status</h2>
          </div>

          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg bg-slate-50 border border-slate-200 p-3.5">
              <span className="text-slate-600">Catalog Version</span>
              <span className="font-mono font-semibold text-slate-900">
                {evidence.repair_catalog_status.version}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-50 border border-slate-200 p-3.5">
              <span className="text-slate-600">Verification Status</span>
              <span className="font-mono font-semibold text-amber-700">
                {evidence.repair_catalog_status.verification_status}
              </span>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3.5 space-y-1">
              <div className="text-slate-600 font-medium">
                Missing Catalog Combinations (
                {evidence.repair_catalog_status.missing_combinations.length}):
              </div>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {evidence.repair_catalog_status.missing_combinations.map((combo) => (
                  <span
                    key={combo}
                    className="px-2 py-0.5 rounded bg-white border border-slate-300 font-mono text-[11px] text-slate-700"
                  >
                    {combo}
                  </span>
                ))}
              </div>
            </div>
            <div className="rounded-lg bg-blue-50 border border-blue-200 p-3.5 text-blue-950">
              {evidence.repair_catalog_status.governance_policy}
            </div>
          </div>
        </div>
      </section>

      {/* CatBoost Validation Sample Tests */}
      {evidence.catboost_sample_tests.length > 0 && (
        <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            <h2>Phase 3 Validation Prediction Samples (CATBOOST_PREDICTION_TESTS.csv)</h2>
          </div>
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="min-w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  {Object.keys(evidence.catboost_sample_tests[0]).map((col) => (
                    <th key={col} className="px-3 py-2 font-semibold whitespace-nowrap">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {evidence.catboost_sample_tests.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    {Object.keys(evidence.catboost_sample_tests[0]).map((col) => (
                      <td key={col} className="px-3 py-2 text-slate-700 whitespace-nowrap font-mono">
                        {row[col]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Available Diagnostic / Validation Images */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2 text-slate-900 font-semibold text-base">
          <ImageIcon className="h-5 w-5 text-blue-600" />
          <h2>
            Approved Diagnostic Perception Examples (
            {evidence.yolo_validation.example_images.length})
          </h2>
        </div>

        {evidence.yolo_validation.example_images.length === 0 ? (
          <p className="text-xs text-slate-500">
            No sample diagnostic images returned by `/api/model-lab/evidence`.
          </p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {evidence.yolo_validation.example_images.map((img) => (
              <div
                key={img.file_name}
                className="border border-slate-200 rounded-lg overflow-hidden bg-slate-50"
              >
                <img
                  src={resolveApiUrl(img.url)}
                  alt={img.file_name}
                  className="w-full h-48 object-cover bg-slate-200"
                  loading="lazy"
                />
                <div className="px-3 py-2 text-[11px] font-mono text-slate-700 truncate border-t border-slate-200 bg-white">
                  {img.file_name}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
