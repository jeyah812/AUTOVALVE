import { type FormEvent, useMemo, useState } from "react";
import { AlertCircle, ArrowRight, ChevronDown, ChevronUp, Info, Sparkles } from "lucide-react";
import type { MetadataResponse, VehicleSpecificationInput } from "../../api/types";

export interface VehicleSpecsStepProps {
  metadata: MetadataResponse;
  initialSpec: VehicleSpecificationInput;
  onNext: (spec: VehicleSpecificationInput) => void;
}

const CURRENT_YEAR = new Date().getFullYear();

export function VehicleSpecsStep({
  metadata,
  initialSpec,
  onNext,
}: VehicleSpecsStepProps): JSX.Element {
  const [brand, setBrand] = useState(initialSpec.brand);
  const [customBrandMode, setCustomBrandMode] = useState(
    !metadata.trained_brands.includes(initialSpec.brand) && Boolean(initialSpec.brand)
  );
  const [model, setModel] = useState(initialSpec.model);
  const [customModelMode, setCustomModelMode] = useState(
    !metadata.trained_models.includes(initialSpec.model) && Boolean(initialSpec.model)
  );
  const [manufacturingYear, setManufacturingYear] = useState<number>(
    Math.max(CURRENT_YEAR - 30, Math.min(CURRENT_YEAR, CURRENT_YEAR - initialSpec.vehicle_age))
  );
  const [kmDriven, setKmDriven] = useState<string>(String(initialSpec.km_driven));
  const [sellerType, setSellerType] = useState<VehicleSpecificationInput["seller_type"]>(
    initialSpec.seller_type
  );
  const [fuelType, setFuelType] = useState<VehicleSpecificationInput["fuel_type"]>(
    initialSpec.fuel_type
  );
  const [transmissionType, setTransmissionType] = useState<
    VehicleSpecificationInput["transmission_type"]
  >(initialSpec.transmission_type);

  const [showAdvanced, setShowAdvanced] = useState<boolean>(
    initialSpec.mileage != null ||
      initialSpec.engine != null ||
      initialSpec.max_power != null ||
      initialSpec.seats != null
  );
  const [mileage, setMileage] = useState<string>(
    initialSpec.mileage != null ? String(initialSpec.mileage) : ""
  );
  const [engine, setEngine] = useState<string>(
    initialSpec.engine != null ? String(initialSpec.engine) : ""
  );
  const [maxPower, setMaxPower] = useState<string>(
    initialSpec.max_power != null ? String(initialSpec.max_power) : ""
  );
  const [seats, setSeats] = useState<string>(
    initialSpec.seats != null ? String(initialSpec.seats) : ""
  );
  const [errors, setErrors] = useState<string[]>([]);

  const yearOptions = useMemo(() => {
    const years: number[] = [];
    for (let y = CURRENT_YEAR; y >= CURRENT_YEAR - 30; y -= 1) {
      years.push(y);
    }
    return years;
  }, []);

  const computedVehicleAge = CURRENT_YEAR - manufacturingYear;

  const isOovBrand =
    brand.trim().length > 0 &&
    !metadata.trained_brands.some((b) => b.toLowerCase() === brand.trim().toLowerCase());
  const isOovModel =
    model.trim().length > 0 &&
    !metadata.trained_models.some((m) => m.toLowerCase() === model.trim().toLowerCase());

  function applyPreset(presetSpec: VehicleSpecificationInput) {
    setBrand(presetSpec.brand);
    setCustomBrandMode(!metadata.trained_brands.includes(presetSpec.brand));
    setModel(presetSpec.model);
    setCustomModelMode(!metadata.trained_models.includes(presetSpec.model));
    setManufacturingYear(CURRENT_YEAR - presetSpec.vehicle_age);
    setKmDriven(String(presetSpec.km_driven));
    setSellerType(presetSpec.seller_type);
    setFuelType(presetSpec.fuel_type);
    setTransmissionType(presetSpec.transmission_type);
    setMileage(presetSpec.mileage != null ? String(presetSpec.mileage) : "");
    setEngine(presetSpec.engine != null ? String(presetSpec.engine) : "");
    setMaxPower(presetSpec.max_power != null ? String(presetSpec.max_power) : "");
    setSeats(presetSpec.seats != null ? String(presetSpec.seats) : "");
    if (
      presetSpec.mileage != null ||
      presetSpec.engine != null ||
      presetSpec.max_power != null ||
      presetSpec.seats != null
    ) {
      setShowAdvanced(true);
    }
    setErrors([]);
  }

  function validateOptionalNumber(
    raw: string,
    label: string,
    boundsKey: string
  ): { value: number | null; error?: string } {
    const trimmed = raw.trim();
    if (!trimmed) return { value: null };
    const num = Number(trimmed);
    const bounds = metadata.feature_bounds[boundsKey];
    if (!Number.isFinite(num)) {
      return { value: null, error: `${label} must be a valid number.` };
    }
    if (bounds && (num < bounds.min || num > bounds.max)) {
      return {
        value: null,
        error: `${label} must be between ${bounds.min} and ${bounds.max}.`,
      };
    }
    return { value: num };
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const validationErrors: string[] = [];

    const cleanedBrand = brand.trim();
    if (cleanedBrand.length < 2 || cleanedBrand.length > 50) {
      validationErrors.push("Brand must be between 2 and 50 characters.");
    }

    const cleanedModel = model.trim();
    if (cleanedModel.length < 1 || cleanedModel.length > 100) {
      validationErrors.push("Model is required (1 to 100 characters).");
    }

    const ageBounds = metadata.feature_bounds.vehicle_age ?? { min: 0, max: 30 };
    if (computedVehicleAge < ageBounds.min || computedVehicleAge > ageBounds.max) {
      validationErrors.push(
        `Manufacturing year must result in vehicle age between ${ageBounds.min} and ${ageBounds.max} years.`
      );
    }

    const kmNum = Number(kmDriven.trim());
    const kmBounds = metadata.feature_bounds.km_driven ?? { min: 100, max: 1000000 };
    if (!Number.isInteger(kmNum) || kmNum < kmBounds.min || kmNum > kmBounds.max) {
      validationErrors.push(
        `Kilometres driven must be a whole number between ${kmBounds.min.toLocaleString("en-IN")} and ${kmBounds.max.toLocaleString("en-IN")}.`
      );
    }

    const parsedMileage = validateOptionalNumber(mileage, "Mileage (kmpl)", "mileage");
    if (parsedMileage.error) validationErrors.push(parsedMileage.error);

    const parsedEngine = validateOptionalNumber(engine, "Engine (CC)", "engine");
    if (parsedEngine.error) validationErrors.push(parsedEngine.error);

    const parsedPower = validateOptionalNumber(maxPower, "Max power (bhp)", "max_power");
    if (parsedPower.error) validationErrors.push(parsedPower.error);

    const parsedSeats = validateOptionalNumber(seats, "Seats", "seats");
    if (parsedSeats.error) validationErrors.push(parsedSeats.error);

    if (validationErrors.length > 0) {
      setErrors(validationErrors);
      return;
    }

    setErrors([]);
    onNext({
      brand: cleanedBrand,
      model: cleanedModel,
      vehicle_age: computedVehicleAge,
      km_driven: kmNum,
      seller_type: sellerType,
      fuel_type: fuelType,
      transmission_type: transmissionType,
      mileage: parsedMileage.value,
      engine: parsedEngine.value,
      max_power: parsedPower.value,
      seats: parsedSeats.value,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {/* Quick Presets from /api/metadata */}
      {metadata.presets.length > 0 && (
        <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <Sparkles className="h-3.5 w-3.5 text-blue-600" />
            <span>Quick Validation Presets (From /api/metadata)</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {metadata.presets.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => applyPreset(preset.spec)}
                className="px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-blue-50 hover:border-blue-300 text-xs font-medium text-slate-700 hover:text-blue-800 transition-colors"
              >
                {preset.label}
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Main Intake Card */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-6">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Enter Vehicle Details</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Validated strictly against the Tier 1 CatBoost `VehicleSpecification` schema (`extra=&quot;forbid&quot;`).
          </p>
        </div>

        {errors.length > 0 && (
          <div
            role="alert"
            className="rounded-lg bg-rose-50 border border-rose-200 p-4 text-xs text-rose-900 space-y-1"
          >
            <div className="flex items-center gap-2 font-semibold">
              <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
              <span>Please fix the following input errors:</span>
            </div>
            <ul className="list-disc pl-6 space-y-0.5">
              {errors.map((err) => (
                <li key={err}>{err}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Brand */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="spec-brand" className="text-xs font-semibold text-slate-700">
                Brand *
              </label>
              <button
                type="button"
                onClick={() => {
                  setCustomBrandMode((prev) => !prev);
                  if (customBrandMode && metadata.trained_brands.length > 0) {
                    setBrand(metadata.trained_brands[0]);
                  }
                }}
                className="text-[11px] font-medium text-blue-600 hover:underline"
              >
                {customBrandMode ? "Use trained brand list" : "Enter custom brand (OOV)"}
              </button>
            </div>
            {customBrandMode ? (
              <input
                id="spec-brand"
                type="text"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                placeholder="e.g. Tesla"
                className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            ) : (
              <select
                id="spec-brand"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                {metadata.trained_brands.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Year of Manufacture */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="spec-year" className="text-xs font-semibold text-slate-700">
                Year of Manufacture *
              </label>
              <span className="text-[11px] text-slate-500">
                Mapped to `vehicle_age`: {computedVehicleAge} yrs
              </span>
            </div>
            <select
              id="spec-year"
              value={manufacturingYear}
              onChange={(e) => setManufacturingYear(Number(e.target.value))}
              className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {yearOptions.map((yr) => (
                <option key={yr} value={yr}>
                  {yr} ({CURRENT_YEAR - yr} yrs old)
                </option>
              ))}
            </select>
          </div>

          {/* Model + Trim note */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="spec-model" className="text-xs font-semibold text-slate-700">
                Model (incl. supported trim models) *
              </label>
              <button
                type="button"
                onClick={() => {
                  setCustomModelMode((prev) => !prev);
                  if (customModelMode && metadata.trained_models.length > 0) {
                    setModel(metadata.trained_models[0]);
                  }
                }}
                className="text-[11px] font-medium text-blue-600 hover:underline"
              >
                {customModelMode ? "Use trained model list" : "Enter custom model (OOV)"}
              </button>
            </div>
            {customModelMode ? (
              <input
                id="spec-model"
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="e.g. Model 3"
                className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            ) : (
              <select
                id="spec-model"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                {metadata.trained_models.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            )}
            <p className="text-[11px] text-slate-500">
              Trim variants supported in Cardekho (e.g. Dzire VXI/ZXI) appear inside `Model`; no
              separate `variant` field exists in the frozen schema.
            </p>
          </div>

          {/* Kilometres Driven */}
          <div className="space-y-1.5">
            <label htmlFor="spec-km" className="text-xs font-semibold text-slate-700">
              Kilometres Driven *
            </label>
            <input
              id="spec-km"
              type="number"
              min={100}
              max={1000000}
              step={1}
              value={kmDriven}
              onChange={(e) => setKmDriven(e.target.value)}
              placeholder="e.g. 42000"
              className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <p className="text-[11px] text-slate-500">Valid domain: 100 – 1,000,000 km.</p>
          </div>

          {/* Fuel Type */}
          <div className="space-y-1.5">
            <label htmlFor="spec-fuel" className="text-xs font-semibold text-slate-700">
              Fuel Type *
            </label>
            <select
              id="spec-fuel"
              value={fuelType}
              onChange={(e) =>
                setFuelType(e.target.value as VehicleSpecificationInput["fuel_type"])
              }
              className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {metadata.fuel_types.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          {/* Seller Type (Ownership Context) */}
          <div className="space-y-1.5">
            <label htmlFor="spec-seller" className="text-xs font-semibold text-slate-700">
              Seller Classification (Ownership Context) *
            </label>
            <select
              id="spec-seller"
              value={sellerType}
              onChange={(e) =>
                setSellerType(e.target.value as VehicleSpecificationInput["seller_type"])
              }
              className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {metadata.seller_types.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
            <p className="text-[11px] text-slate-500">
              Backend pricing uses `seller_type` (Individual / Dealer / Trustmark Dealer) rather
              than numeric owner count.
            </p>
          </div>

          {/* Transmission */}
          <div className="space-y-1.5">
            <label htmlFor="spec-transmission" className="text-xs font-semibold text-slate-700">
              Transmission *
            </label>
            <select
              id="spec-transmission"
              value={transmissionType}
              onChange={(e) =>
                setTransmissionType(
                  e.target.value as VehicleSpecificationInput["transmission_type"]
                )
              }
              className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {metadata.transmission_types.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          {/* Location & Vehicle Condition Honesty Box */}
          <div className="space-y-1.5">
            <div className="text-xs font-semibold text-slate-700">
              Location & Condition Policy
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-[11px] text-slate-600 space-y-1 leading-relaxed">
              <div>
                <span className="font-semibold text-slate-800">Location:</span> Pan-India CarDekho
                baseline (city is not an input in the frozen CatBoost schema).
              </div>
              <div>
                <span className="font-semibold text-slate-800">Vehicle Condition:</span> Assessed
                in Step 3 via photo inspection and mandatory human defect review, never via a
                coarse pre-pricing radio button.
              </div>
            </div>
          </div>
        </div>

        {(isOovBrand || isOovModel) && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 flex items-start gap-2.5 text-xs text-amber-900">
            <Info className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">Out-of-Vocabulary (OOV) Advisory: </span>
              The selected brand/model is outside the 32-brand / 120-model training vocabulary.
              CatBoost will still run cleanly and flag an OOV warning on the valuation report;
              supplying optional technical specs below is recommended for unseen models.
            </div>
          </div>
        )}

        {/* Optional Powertrain Specs */}
        <div className="border-t border-slate-200 pt-4">
          <button
            type="button"
            onClick={() => setShowAdvanced((prev) => !prev)}
            className="inline-flex items-center gap-2 text-xs font-semibold text-blue-600 hover:text-blue-700"
          >
            {showAdvanced ? (
              <ChevronUp className="h-4 w-4" />
            ) : (
              <ChevronDown className="h-4 w-4" />
            )}
            <span>
              Optional Technical Powertrain Specs (Leave blank to use pipeline median imputation)
            </span>
          </button>

          {showAdvanced && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-4">
              <div className="space-y-1">
                <label htmlFor="spec-mileage" className="text-xs font-medium text-slate-700">
                  Mileage (kmpl / km/kg)
                </label>
                <input
                  id="spec-mileage"
                  type="number"
                  step="0.01"
                  min={1}
                  max={60}
                  value={mileage}
                  onChange={(e) => setMileage(e.target.value)}
                  placeholder="Optional (1–60)"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="spec-engine" className="text-xs font-medium text-slate-700">
                  Engine (CC)
                </label>
                <input
                  id="spec-engine"
                  type="number"
                  step="1"
                  min={500}
                  max={8000}
                  value={engine}
                  onChange={(e) => setEngine(e.target.value)}
                  placeholder="Optional (500–8000)"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="spec-power" className="text-xs font-medium text-slate-700">
                  Max Power (bhp)
                </label>
                <input
                  id="spec-power"
                  type="number"
                  step="0.1"
                  min={15}
                  max={1000}
                  value={maxPower}
                  onChange={(e) => setMaxPower(e.target.value)}
                  placeholder="Optional (15–1000)"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="spec-seats" className="text-xs font-medium text-slate-700">
                  Seats
                </label>
                <input
                  id="spec-seats"
                  type="number"
                  step="1"
                  min={2}
                  max={14}
                  value={seats}
                  onChange={(e) => setSeats(e.target.value)}
                  placeholder="Optional (2–14)"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>
          )}
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            className="inline-flex items-center gap-2 px-6 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-colors shadow-sm"
          >
            <span>Next: Upload Images</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </section>
    </form>
  );
}
