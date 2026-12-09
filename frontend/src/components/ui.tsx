import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Info } from "lucide-react";
import type { Recommendation, Vote } from "../lib/types";

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function Card({ children, className = "", title, action }: { children: ReactNode; className?: string; title?: string; action?: ReactNode }) {
  return (
    <section className={`rounded-2xl border border-white/70 bg-white/55 p-5 shadow-[0_8px_32px_rgba(5,150,105,0.08)] backdrop-blur-xl ${className}`}>
      {(title || action) && (
        <div className="mb-4 flex items-center justify-between gap-2">
          {title && <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function Button({ variant = "primary", className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" }) {
  const styles =
    variant === "primary"
      ? "bg-emerald-500 text-white shadow-sm hover:bg-emerald-600"
      : "border border-emerald-900/15 bg-white/50 text-slate-700 hover:bg-white/80";
  return (
    <button
      className={`inline-flex items-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${styles} ${className}`}
      {...props}
    />
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="rounded-2xl border border-white/70 bg-white/55 p-4 shadow-[0_8px_32px_rgba(5,150,105,0.08)] backdrop-blur-xl">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-2 text-3xl font-semibold text-slate-900">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

export function ScoreBar({ value, color = "#10b981", from }: { value: number; color?: string; from?: number }) {
  return (
    <div className="flex items-center gap-3">
      <div className="relative h-2 flex-1 overflow-hidden rounded-full bg-emerald-900/10">
        {from !== undefined && <div className="absolute inset-y-0 left-0 bg-slate-500/40" style={{ width: `${from}%` }} />}
        <div className="absolute inset-y-0 left-0 rounded-full transition-all duration-500" style={{ width: `${value}%`, background: color }} />
      </div>
      <span className="w-12 text-right text-sm tabular-nums text-slate-800">{value}</span>
    </div>
  );
}

export function Badge({ children, tone = "slate" }: { children: ReactNode; tone?: "slate" | "cyan" | "green" | "amber" | "red" | "pink" }) {
  const tones = {
    slate: "bg-slate-500/15 text-slate-700",
    cyan: "bg-emerald-500/15 text-emerald-700",
    green: "bg-emerald-500/15 text-emerald-700",
    amber: "bg-amber-500/15 text-amber-700",
    red: "bg-red-500/15 text-red-700",
    pink: "bg-pink-500/15 text-pink-700",
  };
  return <span className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}

export function DemoBadge() {
  return <Badge tone="pink">Demo data</Badge>;
}

export function RecommendationBadge({ value }: { value?: Recommendation }) {
  if (!value) return <Badge>Pending analysis</Badge>;
  if (value === "supported") return <Badge tone="green">Supported</Badge>;
  if (value === "conditional") return <Badge tone="amber">Supported with conditions</Badge>;
  return <Badge tone="red">Not recommended</Badge>;
}

export function VoteBadge({ value }: { value: Vote }) {
  const tone = value === "APPROVE" ? "green" : value === "REJECT" ? "red" : "amber";
  return <Badge tone={tone}>{value}</Badge>;
}

export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-50/80 px-4 py-3 text-sm text-emerald-900">
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
      <div>{children}</div>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-lg border border-dashed border-emerald-900/15 p-8 text-center text-sm text-slate-500">{children}</div>;
}
