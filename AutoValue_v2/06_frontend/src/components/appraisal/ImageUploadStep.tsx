import { useRef, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Camera,
  CheckCircle2,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
  UploadCloud,
} from "lucide-react";
import type { VehicleView } from "../../api/types";
import { formatViewLabel, validateImageClientSide } from "../../utils/formatters";

export interface SelectedUploadItem {
  id: string;
  file: File;
  view: VehicleView;
  previewUrl: string;
}

export interface ImageUploadStepProps {
  availableViews: VehicleView[];
  items: SelectedUploadItem[];
  perceptionConfigured: boolean | null;
  submitting: boolean;
  submitError: string | null;
  onAddFileForSlot: (file: File, view: VehicleView) => void;
  onReplaceItem: (id: string, file: File) => void;
  onRemoveItem: (id: string) => void;
  onChangeView: (id: string, view: VehicleView) => void;
  onBack: () => void;
  onAnalyse: () => void;
}

const PRIMARY_SLOTS: Array<{ view: VehicleView; title: string; hint: string }> = [
  { view: "front", title: "Front View", hint: "Bumper, grille, windshield & headlamps" },
  { view: "rear", title: "Rear View", hint: "Tailgate, rear bumper & tail lamps" },
  { view: "side_left", title: "Left Side", hint: "Doors, fenders & wheels (passenger/left)" },
  { view: "side_right", title: "Right Side", hint: "Doors, fenders & wheels (driver/right)" },
];

export function ImageUploadStep({
  availableViews,
  items,
  perceptionConfigured,
  submitting,
  submitError,
  onAddFileForSlot,
  onReplaceItem,
  onRemoveItem,
  onChangeView,
  onBack,
  onAnalyse,
}: ImageUploadStepProps): JSX.Element {
  const [validationError, setValidationError] = useState<string | null>(null);
  const additionalInputRef = useRef<HTMLInputElement | null>(null);

  function handleValidatedFile(
    file: File | undefined,
    onValid: (f: File) => void
  ) {
    if (!file) return;
    const err = validateImageClientSide(file);
    if (err) {
      setValidationError(err);
      return;
    }
    setValidationError(null);
    onValid(file);
  }

  const slotItemMap = new Map<VehicleView, SelectedUploadItem>();
  const extraItems: SelectedUploadItem[] = [];

  for (const item of items) {
    if (
      PRIMARY_SLOTS.some((slot) => slot.view === item.view) &&
      !slotItemMap.has(item.view)
    ) {
      slotItemMap.set(item.view, item);
    } else {
      extraItems.push(item);
    }
  }

  return (
    <div className="space-y-6">
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Upload Vehicle Images</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Upload clear photos from key angles (JPEG, PNG, or WebP, up to 15 MiB each), or
              proceed directly without photos in manual inspection mode.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-100 border border-slate-200 text-xs font-medium text-slate-700 shrink-0">
            <Camera className="h-3.5 w-3.5 text-blue-600" />
            <span>{items.length} photo(s) attached</span>
          </span>
        </div>

        {perceptionConfigured === false && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-950 leading-relaxed">
            <span className="font-semibold">Local CPU Mode (`PERCEPTION_UNAVAILABLE`): </span>
            CarDD YOLO weights are not mounted on this backend runtime. Uploaded images will still
            be validated, SHA-256 checked for duplicates, and stored with the session for human
            manual defect inspection.
          </div>
        )}

        {(validationError || submitError) && (
          <div
            role="alert"
            className="rounded-lg bg-rose-50 border border-rose-200 p-3.5 flex items-start gap-2.5 text-xs text-rose-900"
          >
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
            <span>{validationError ?? submitError}</span>
          </div>
        )}

        {/* 4 Primary Angle Slots */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {PRIMARY_SLOTS.map((slot) => {
            const currentItem = slotItemMap.get(slot.view);
            return (
              <div
                key={slot.view}
                className="border border-slate-200 rounded-xl overflow-hidden bg-slate-50 flex flex-col justify-between"
              >
                {currentItem ? (
                  <>
                    <div className="relative h-40 bg-slate-200">
                      <img
                        src={currentItem.previewUrl}
                        alt={slot.title}
                        className="w-full h-full object-cover"
                      />
                      <button
                        type="button"
                        onClick={() => onRemoveItem(currentItem.id)}
                        title="Remove image"
                        aria-label={`Remove ${slot.title}`}
                        className="absolute top-2 right-2 h-7 w-7 rounded-full bg-slate-900/80 text-white hover:bg-rose-600 flex items-center justify-center transition-colors"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="p-3 bg-white border-t border-slate-200 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900 truncate">
                          {slot.title}
                        </span>
                        <span className="text-[10px] font-mono text-slate-500">
                          {(currentItem.file.size / 1024).toFixed(0)} KB
                        </span>
                      </div>
                      <label className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:underline cursor-pointer">
                        <RefreshCw className="h-3 w-3" />
                        <span>Replace photo</span>
                        <input
                          type="file"
                          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                          className="sr-only"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            e.target.value = "";
                            handleValidatedFile(f, (valid) =>
                              onReplaceItem(currentItem.id, valid)
                            );
                          }}
                        />
                      </label>
                    </div>
                  </>
                ) : (
                  <label className="p-4 h-full min-h-[210px] flex flex-col items-center justify-center text-center cursor-pointer hover:bg-blue-50/50 transition-colors">
                    <div className="h-10 w-10 rounded-full bg-white border border-slate-200 flex items-center justify-center text-blue-600 mb-2.5 shadow-sm">
                      <UploadCloud className="h-5 w-5" />
                    </div>
                    <span className="text-xs font-semibold text-slate-900">{slot.title}</span>
                    <span className="text-[11px] text-slate-500 mt-1">{slot.hint}</span>
                    <span className="mt-3 text-[11px] font-medium text-blue-600">
                      Click to upload
                    </span>
                    <input
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                      className="sr-only"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        e.target.value = "";
                        handleValidatedFile(f, (valid) =>
                          onAddFileForSlot(valid, slot.view)
                        );
                      }}
                    />
                  </label>
                )}
              </div>
            );
          })}
        </div>

        {/* Additional Images & View Selector */}
        <div className="border-t border-slate-200 pt-5 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Additional Angles (Engine Bay, Interior, Extra Damage Close-ups)
              </h3>
              <p className="text-xs text-slate-500">
                Assign any backend `VehicleView` to each additional image before submission.
              </p>
            </div>
            <div>
              <input
                ref={additionalInputRef}
                type="file"
                multiple
                accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                className="sr-only"
                onChange={(e) => {
                  const files = Array.from(e.target.files ?? []);
                  e.target.value = "";
                  for (const file of files) {
                    const err = validateImageClientSide(file);
                    if (err) {
                      setValidationError(err);
                      break;
                    }
                    setValidationError(null);
                    onAddFileForSlot(file, "unspecified");
                  }
                }}
              />
              <button
                type="button"
                onClick={() => additionalInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
              >
                <Plus className="h-4 w-4 text-blue-600" />
                <span>Add Additional Images</span>
              </button>
            </div>
          </div>

          {extraItems.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {extraItems.map((item) => (
                <div
                  key={item.id}
                  className="border border-slate-200 rounded-lg p-3 bg-slate-50 flex items-center gap-3"
                >
                  <img
                    src={item.previewUrl}
                    alt={item.file.name}
                    className="h-16 w-20 rounded object-cover bg-slate-200 shrink-0"
                  />
                  <div className="flex-1 min-w-0 space-y-1.5">
                    <div className="text-xs font-medium text-slate-900 truncate">
                      {item.file.name}
                    </div>
                    <select
                      value={item.view}
                      aria-label={`Select view for ${item.file.name}`}
                      onChange={(e) =>
                        onChangeView(item.id, e.target.value as VehicleView)
                      }
                      className="w-full px-2 py-1 text-xs border border-slate-300 rounded bg-white"
                    >
                      {availableViews.map((v) => (
                        <option key={v} value={v}>
                          {formatViewLabel(v)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    onClick={() => onRemoveItem(item.id)}
                    aria-label={`Remove ${item.file.name}`}
                    className="p-1.5 rounded text-slate-400 hover:text-rose-600 hover:bg-white transition-colors"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Instructions Box */}
        <div className="rounded-xl bg-blue-50/70 border border-blue-200 p-4 space-y-2">
          <div className="text-xs font-semibold text-blue-950">Tips for Reliable Inspection</div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs text-blue-900">
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
              <span>Well-lit daylight exterior views</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
              <span>Valid JPEG, PNG, or WebP (≤ 15 MiB)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
              <span>Optional: skip photos for manual review</span>
            </div>
          </div>
        </div>

        {/* Navigation Buttons */}
        <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-between gap-3 pt-2">
          <button
            type="button"
            disabled={submitting}
            onClick={onBack}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Back to Specs</span>
          </button>

          <button
            type="button"
            disabled={submitting}
            onClick={onAnalyse}
            className="inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 disabled:opacity-60 transition-colors shadow-sm"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Running Tier 1 Pricing & Creating Session…</span>
              </>
            ) : (
              <>
                <span>
                  {items.length > 0
                    ? "Analyse Vehicle"
                    : "Continue Without Photos (Manual Review)"}
                </span>
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </section>
    </div>
  );
}
