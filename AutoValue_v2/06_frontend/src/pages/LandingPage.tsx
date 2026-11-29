import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  Car,
  CheckCircle2,
  Cpu,
  Eye,
  FileCheck2,
  MapPin,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Wrench,
} from "lucide-react";
import type { BackendHealthState } from "../components/BackendStatusBadge";

const FEATURE_HIGHLIGHTS = [
  {
    icon: Cpu,
    title: "AI-Powered Price Prediction",
    description:
      "CatBoost regressor trained on Indian Cardekho listings predicts an undamaged INR baseline before any visual inspection.",
  },
  {
    icon: Eye,
    title: "Vehicle Damage Detection",
    description:
      "CarDD 6-class damage perception flags candidate exterior defects from uploaded multi-angle vehicle photographs when mounted.",
  },
  {
    icon: UserCheck,
    title: "Human-Reviewed Results",
    description:
      "Every appraisal passes through an audited human review gate under server custody before finalization is permitted.",
  },
  {
    icon: MapPin,
    title: "Built for Indian Used-Car Conditions",
    description:
      "Tailored to Indian makes, models, fuel variants, odometer patterns, and strict INR repair catalog transparency.",
  },
];

const THREE_TIER_STEPS = [
  {
    tier: "Tier 1",
    title: "Pre-Perception Tabular Base Valuation",
    icon: BarChart3,
    description:
      "Vehicle specs are validated against the canonical 32-brand, 120-model Indian CarDekho schema. A SHA-256 verified CatBoost model produces an immutable INR base price snapshot prior to image inspection.",
  },
  {
    tier: "Tier 2",
    title: "Visual Damage Perception & Human Custody Gate",
    icon: Eye,
    description:
      "Optional photos are checked for format, size, and SHA-256 duplicates. Mounted CarDD weights highlight candidate defects for human confirmation, modification, or rejection — or the system operates transparently in manual-entry mode when local weights are absent.",
  },
  {
    tier: "Tier 3",
    title: "Strict Repair Governance & Explanation",
    icon: Wrench,
    description:
      "Downstream governance enforces base-price invariance and Zero-Fabrication repair accounting. Unverified catalog costs remain strictly informational until empirically audited, paired with an optional Gemini or deterministic Markdown summary.",
  },
];

export interface LandingPageProps {
  healthState: BackendHealthState;
}

export function LandingPage({ healthState }: LandingPageProps): JSX.Element {
  const [heroImageError, setHeroImageError] = useState(false);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Dark Navy Public Navigation Bar + Hero Wrapper */}
      <div className="bg-gradient-to-br from-[#061224] via-[#0B1E3D] to-[#112A54] text-white">
        <header className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4 border-b border-white/10">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-blue-600 flex items-center justify-center shadow-sm">
              <Car className="h-5 w-5 text-white" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white">
                AutoValue India
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-200">
            <a href="#top" className="hover:text-white transition-colors">
              Home
            </a>
            <a href="#features" className="hover:text-white transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-white transition-colors">
              How It Works
            </a>
            <Link to="/model-lab" className="hover:text-white transition-colors">
              Model Lab
            </Link>
            <a href="#about" className="hover:text-white transition-colors">
              About
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/dashboard"
              className="px-3.5 py-2 rounded-lg border border-white/20 bg-white/5 text-xs sm:text-sm font-medium text-slate-100 hover:bg-white/10 transition-colors"
            >
              Open Console
            </Link>
            <Link
              to="/appraisals/ai-demo"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-xs sm:text-sm font-semibold text-white hover:bg-blue-500 transition-colors shadow-sm"
            >
              <span>Get Started</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </header>

        {/* Hero Section */}
        <section
          id="top"
          className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 lg:py-16 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center"
        >
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/15 border border-blue-400/30 text-blue-200 text-xs font-medium">
              <ShieldCheck className="h-3.5 w-3.5 text-blue-300" />
              <span>
                Three-Tier Governed Appraisal •{" "}
                {healthState.status === "online"
                  ? "Backend Online"
                  : healthState.status === "checking"
                  ? "Checking API"
                  : "API Standby"}
              </span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight leading-tight text-white">
              AI-Powered Used Car Valuation for India
            </h1>

            <p className="text-base sm:text-lg text-slate-300 leading-relaxed max-w-xl">
              Generate an audited Indian market INR base price with CatBoost, inspect multi-angle
              vehicle photos under human-in-the-loop custody, and enforce strict Zero-Fabrication
              repair governance.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-1">
              <Link
                to="/appraisals/ai-demo"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-500 transition-colors shadow-lg shadow-blue-950/40"
              >
                <span>Get Started (AI Demo)</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-slate-900/70 border border-slate-600/70 text-slate-100 text-sm font-medium hover:bg-slate-800 transition-colors"
              >
                <span>See How It Works</span>
              </a>
            </div>
          </div>

          <div className="lg:col-span-6 relative">
            <div className="relative rounded-2xl overflow-hidden border border-white/15 bg-[#08172F] shadow-2xl">
              {!heroImageError ? (
                <img
                  src="/hero-car.jpg"
                  alt="Modern SUV studio visualization for AutoValue India valuation"
                  className="w-full h-72 sm:h-80 lg:h-[360px] object-cover object-center"
                  onError={() => setHeroImageError(true)}
                />
              ) : (
                <div className="w-full h-72 sm:h-80 lg:h-[360px] flex flex-col items-center justify-center bg-gradient-to-br from-[#0A1A36] to-[#122D58] p-8 text-center">
                  <Car className="h-20 w-20 text-blue-400 mb-3" />
                  <p className="text-sm font-medium text-blue-100">
                    AutoValue India Studio Inspection Console
                  </p>
                </div>
              )}

              {/* Architectural stage badges (explicitly non-synthetic — no fake rupee estimates) */}
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#050E1E]/95 via-[#050E1E]/80 to-transparent p-4 sm:p-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="rounded-lg bg-slate-900/90 border border-white/15 px-3.5 py-2.5 backdrop-blur">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-300">
                      Tier 1 • Pricing Baseline
                    </div>
                    <div className="text-xs text-slate-200 mt-0.5">
                      CatBoost INR model locked before photo inspection
                    </div>
                  </div>
                  <div className="rounded-lg bg-slate-900/90 border border-white/15 px-3.5 py-2.5 backdrop-blur">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
                      Tier 2–3 • Human Custody
                    </div>
                    <div className="text-xs text-slate-200 mt-0.5">
                      Mandatory defect audit & strict Zero-Fabrication report
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Feature Highlight Strip */}
        <section
          id="features"
          className="border-t border-white/10 bg-[#07152B]/90"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {FEATURE_HIGHLIGHTS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="flex items-start gap-3.5">
                  <div className="h-10 w-10 rounded-lg bg-blue-600/20 border border-blue-400/30 text-blue-300 flex items-center justify-center shrink-0">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-white">{item.title}</h2>
                    <p className="text-xs text-slate-300 mt-1 leading-relaxed">
                      {item.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      {/* How It Works Section */}
      <section id="how-it-works" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 w-full">
        <div className="max-w-2xl mb-8">
          <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            Three-Tier Appraisal Architecture
          </span>
          <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 mt-1.5">
            How AutoValue India Governs Every Valuation
          </h2>
          <p className="text-sm text-slate-600 mt-2 leading-relaxed">
            Every appraisal separates base pricing, visual perception, human defect custody, and
            repair accounting so downstream reports never fabricate unverified deductions.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {THREE_TIER_STEPS.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.tier}
                className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-blue-50 text-blue-700 text-xs font-semibold border border-blue-200">
                      {step.tier}
                    </span>
                    <Icon className="h-5 w-5 text-slate-500" />
                  </div>
                  <h3 className="text-base font-semibold text-slate-900">{step.title}</h3>
                  <p className="text-sm text-slate-600 mt-2 leading-relaxed">{step.description}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* About & Epistemic Transparency Section */}
      <section id="about" className="bg-white border-t border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-7 space-y-4">
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">
              About AutoValue India
            </span>
            <h2 className="text-2xl font-bold text-slate-900">
              Transparent Engineering Over Black-Box Estimates
            </h2>
            <p className="text-sm text-slate-600 leading-relaxed">
              Unlike consumer listing widgets that display fabricated confidence numbers or silently
              deduct unverified repair estimates, AutoValue India isolates every model tier behind
              cryptographic SHA-256 verification and Pydantic schema contracts.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
              <div className="flex items-start gap-2.5 text-sm text-slate-700">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                <span>SHA-256 verified CatBoost model checkpoint at startup</span>
              </div>
              <div className="flex items-start gap-2.5 text-sm text-slate-700">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                <span>Honest CPU / PERCEPTION_UNAVAILABLE manual-review fallback</span>
              </div>
              <div className="flex items-start gap-2.5 text-sm text-slate-700">
                <FileCheck2 className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
                <span>Server-held custody prevents bypassing human review</span>
              </div>
              <div className="flex items-start gap-2.5 text-sm text-slate-700">
                <Sparkles className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
                <span>Optional server-side Gemini narrative with deterministic fallback</span>
              </div>
            </div>
          </div>

          <div className="lg:col-span-5 bg-slate-50 border border-slate-200 rounded-xl p-6 space-y-4">
            <h3 className="text-sm font-semibold text-slate-900">
              Start an Inspection or Inspect Benchmark Evidence
            </h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              Launch a live appraisal session against the FastAPI backend, or inspect verified offline
              notebook metrics in the Model Laboratory.
            </p>
            <div className="flex flex-col sm:flex-row gap-3">
              <Link
                to="/appraisals/new"
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-colors"
              >
                <span>Start Vehicle Valuation</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/model-lab"
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-white border border-slate-300 text-slate-700 text-sm font-medium hover:bg-slate-100 transition-colors"
              >
                <span>Explore Model Lab</span>
              </Link>
            </div>
            <p className="text-[11px] text-slate-500 leading-relaxed border-t border-slate-200 pt-3">
              Session scope notice: Current backend stores active appraisals in process memory only;
              no user accounts or persistent database records are claimed in this phase.
            </p>
          </div>
        </div>
      </section>

      <footer className="bg-[#0B172B] text-slate-400 text-xs py-6 border-t border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>AutoValue India • Three-Tier Vehicle Valuation & Governance Platform</span>
          <span>Zero-Fabrication Engineering Baseline</span>
        </div>
      </footer>
    </div>
  );
}
