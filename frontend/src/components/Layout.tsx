import { useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { FileText, LayoutDashboard, Megaphone, Menu, MessagesSquare, PlusCircle, ScanSearch, Settings, X } from "lucide-react";
import BackendStatus from "./BackendStatus";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/new", label: "New Project", icon: PlusCircle },
  { to: "/analysis", label: "Analysis", icon: ScanSearch },
  { to: "/negotiation", label: "Negotiation Room", icon: MessagesSquare },
  { to: "/citizen", label: "Citizen Voice", icon: Megaphone },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/settings", label: "Settings", icon: Settings },
];

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-sm transition-colors ${
    isActive ? "bg-emerald-500/15 text-emerald-700" : "text-slate-500 hover:bg-white/70 hover:text-slate-900"
  }`;

export default function Layout({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);

  return (
    <div className="min-h-screen">
      <header className="no-print sticky top-0 z-[1000] border-b border-white/70 bg-white/60 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center gap-6 px-4 py-3 sm:px-8">
          <div className="shrink-0">
            <div className="text-lg font-bold tracking-[0.2em] text-slate-900">CIV<span className="text-emerald-600">O</span>RA</div>
            <div className="hidden text-[10px] text-slate-500 sm:block">Where perspectives become better decisions.</div>
          </div>
          <nav className="hidden flex-1 items-center gap-1 overflow-x-auto lg:flex">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} end={to === "/"} className={linkClass}>
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>
          <button className="ml-auto lg:hidden" onClick={() => setOpen(!open)} aria-label="Toggle menu">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
        {open && (
          <nav className="flex flex-col gap-1 border-t border-white/70 p-4 lg:hidden">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} end={to === "/"} className={linkClass} onClick={() => setOpen(false)}>
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>

      <main className="mx-auto w-full max-w-7xl p-4 sm:p-8">
        <BackendStatus />
        {children}
        <p className="no-print mt-10 text-center text-xs text-slate-400">CIVORA supports decisions. Human authorities make the final decision.</p>
      </main>
    </div>
  );
}
