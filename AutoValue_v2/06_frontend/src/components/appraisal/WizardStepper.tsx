import { Check } from "lucide-react";

export type WizardStepNumber = 1 | 2 | 3 | 4;

const STEPS: Array<{ step: WizardStepNumber; label: string; subtitle: string }> = [
  { step: 1, label: "Vehicle Details", subtitle: "Tier 1 specs" },
  { step: 2, label: "Upload Images", subtitle: "Multi-angle photos" },
  { step: 3, label: "Processing & Review", subtitle: "Human custody gate" },
  { step: 4, label: "Final Results", subtitle: "Governed report" },
];

export interface WizardStepperProps {
  currentStep: WizardStepNumber;
}

export function WizardStepper({ currentStep }: WizardStepperProps): JSX.Element {
  return (
    <nav aria-label="Appraisal progress" className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm print:hidden">
      <ol className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {STEPS.map((item) => {
          const isCompleted = item.step < currentStep;
          const isCurrent = item.step === currentStep;
          return (
            <li
              key={item.step}
              className={`flex items-center gap-3 rounded-lg px-3 py-2 border transition-colors ${
                isCurrent
                  ? "bg-blue-50 border-blue-300 text-blue-950"
                  : isCompleted
                  ? "bg-emerald-50/70 border-emerald-200 text-emerald-900"
                  : "bg-slate-50 border-slate-200 text-slate-500"
              }`}
            >
              <span
                className={`h-7 w-7 rounded-full text-xs font-bold flex items-center justify-center shrink-0 ${
                  isCurrent
                    ? "bg-blue-600 text-white"
                    : isCompleted
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-200 text-slate-600"
                }`}
              >
                {isCompleted ? <Check className="h-4 w-4" /> : item.step}
              </span>
              <div className="min-w-0">
                <div className="text-xs font-semibold truncate">{item.label}</div>
                <div className="text-[11px] opacity-80 truncate">{item.subtitle}</div>
              </div>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
