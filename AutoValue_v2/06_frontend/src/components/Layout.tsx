import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BookOpen,
  Car,
  FlaskConical,
  History,
  Home,
  LayoutDashboard,
  Menu,
  PlusCircle,
  Sparkles,
  X,
} from "lucide-react";
import {
  type BackendHealthState,
  BackendStatusBadge,
} from "./BackendStatusBadge";

interface NavItem {
  to: string;
  label: string;
  shortDescription: string;
  icon: typeof LayoutDashboard;
  end?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  {
    to: "/dashboard",
    label: "Dashboard",
    shortDescription: "Readiness & quick actions",
    icon: LayoutDashboard,
    end: true,
  },
  {
    to: "/appraisals/ai-demo",
    label: "AI-Only Demo",
    shortDescription: "Instant YOLO + Gemini value",
    icon: Sparkles,
  },
  {
    to: "/appraisals/new",
    label: "Governed Review",
    shortDescription: "Human custody workflow",
    icon: PlusCircle,
  },
  {
    to: "/appraisals/history",
    label: "Session Ledger",
    shortDescription: "In-memory session lookup",
    icon: History,
  },
  {
    to: "/model-lab",
    label: "Model Laboratory",
    shortDescription: "Verified metrics & charts",
    icon: FlaskConical,
  },
  {
    to: "/methodology",
    label: "Methodology",
    shortDescription: "3-tier governance spec",
    icon: BookOpen,
  },
];

function resolvePageMeta(pathname: string): { title: string; subtitle: string } {
  if (pathname === "/dashboard") {
    return {
      title: "Appraisal Operations Dashboard",
      subtitle: "Live backend readiness, tier status, and active session workflows",
    };
  }
  if (pathname === "/appraisals/ai-demo") {
    return {
      title: "AI-Only Demo Appraisal",
      subtitle: "CatBoost base price, YOLO11s damage perception, Gemini assessment & provisional value",
    };
  }
  if (pathname === "/appraisals/new") {
    return {
      title: "Governed Human-Review Appraisal",
      subtitle: "CatBoost base valuation, optional image inspection, and human review custody",
    };
  }
  if (pathname.startsWith("/appraisals/sessions/")) {
    return {
      title: "Appraisal Session Report",
      subtitle: "Live server-held review custody and final governance report",
    };
  }
  if (pathname === "/appraisals/history") {
    return {
      title: "Current Session Ledger",
      subtitle: "Active in-memory sessions from this runtime (non-persistent)",
    };
  }
  if (pathname === "/model-lab") {
    return {
      title: "Model Laboratory & Analytics",
      subtitle: "Historical experimental evidence and validation benchmarks from backend",
    };
  }
  if (pathname === "/methodology") {
    return {
      title: "Architecture & Methodology",
      subtitle: "Three-tier human-in-the-loop automotive valuation specification",
    };
  }
  return {
    title: "AutoValue India",
    subtitle: "Governed automotive appraisal platform",
  };
}

export interface LayoutProps {
  healthState: BackendHealthState;
}

export function Layout({ healthState }: LayoutProps): JSX.Element {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();
  const pageMeta = resolvePageMeta(location.pathname);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/60 lg:hidden print:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Dark Navy Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-72 bg-[#0B172B] text-slate-100 flex flex-col border-r border-slate-800/90 transform transition-transform duration-200 ease-out lg:static lg:translate-x-0 print:hidden ${
          mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800/90">
          <Link to="/" className="flex items-center gap-3 group">
            <div className="h-9 w-9 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-sm group-hover:bg-blue-500 transition-colors">
              <Car className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-white">
                AutoValue India
              </div>
              <div className="text-[11px] font-medium text-blue-300">
                Governed Valuation Suite
              </div>
            </div>
          </Link>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="lg:hidden p-1.5 rounded-md text-slate-400 hover:text-white hover:bg-slate-800"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-5 space-y-1 overflow-y-auto" aria-label="Primary navigation">
          <div className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </div>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `group flex items-start gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${
                    isActive
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={`h-4 w-4 mt-0.5 shrink-0 ${
                        isActive ? "text-white" : "text-slate-400 group-hover:text-slate-200"
                      }`}
                    />
                    <div className="min-w-0">
                      <div className="font-medium leading-tight">{item.label}</div>
                      <div
                        className={`text-xs mt-0.5 leading-tight ${
                          isActive ? "text-blue-100" : "text-slate-400"
                        }`}
                      >
                        {item.shortDescription}
                      </div>
                    </div>
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800/90 bg-slate-950/50 space-y-3">
          <Link
            to="/"
            onClick={() => setMobileMenuOpen(false)}
            className="flex items-center gap-2 text-xs font-medium text-slate-300 hover:text-white transition-colors"
          >
            <Home className="h-3.5 w-3.5 text-blue-400" />
            <span>Back to Public Landing Page</span>
          </Link>
          <p className="text-[11px] text-slate-400 leading-relaxed">
            Strict governance active. Sessions live in backend memory without fake accounts or
            persistent database claims.
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 h-16 bg-white/95 backdrop-blur border-b border-slate-200 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4 print:hidden">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 -ml-2 rounded-md text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-base sm:text-lg font-semibold text-slate-900 truncate">
                {pageMeta.title}
              </h1>
              <p className="text-xs text-slate-500 truncate hidden sm:block">
                {pageMeta.subtitle}
              </p>
            </div>
          </div>

          <div className="shrink-0">
            <BackendStatusBadge healthState={healthState} />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto print:p-0 print:max-w-none">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
