// Recharts wrappers (FR-REP-01). Recharts is the only chart library in the app. The Report loads this module lazily
// (it is most of the page's JavaScript); the score ring at the top is plain SVG in ScoreGauge.tsx.

import {
  CartesianGrid,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Progress } from "@/components/ui/primitives";
import type { Competency } from "@/lib/types";
import { scoreTone, toneHex, toneText } from "@/lib/utils";

const AXIS = { stroke: "#64748b", fontSize: 12 };
const TOOLTIP = {
  contentStyle: { background: "#0f172a", border: "1px solid #334155", borderRadius: 8, color: "#e2e8f0" },
  labelStyle: { color: "#94a3b8" },
};

export function CompetencyBars({ data }: { data: Competency[] }) {
  return (
    <ul className="space-y-3">
      {data.map((c) => (
        <li key={c.category} className="space-y-1.5">
          <div className="flex justify-between gap-2 text-sm">
            <span className="text-slate-200">{c.category}</span>
            <span className={`font-semibold ${toneText[scoreTone(c.score)]}`}>
              {c.score}% <span className="font-normal text-slate-500">· {c.terms} {c.terms === 1 ? "term" : "terms"}</span>
            </span>
          </div>
          <Progress value={c.score} color={toneHex[scoreTone(c.score)]} label={`${c.category} ${c.score}%`} />
        </li>
      ))}
    </ul>
  );
}

export function CompetencyRadar({ data }: { data: Competency[] }) {
  // A radar needs at least three axes to read as a shape; fewer categories are shown as bars only.
  if (data.length < 3) return null;
  return (
    <div className="h-72 w-full" role="img" aria-label="Competency radar chart">
      <ResponsiveContainer>
        <RadarChart data={data} outerRadius="72%">
          <PolarGrid stroke="#334155" />
          <PolarAngleAxis dataKey="category" tick={{ fill: "#cbd5e1", fontSize: 11 }} />
          <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
          <Radar dataKey="score" stroke="#818cf8" fill="#6366f1" fillOpacity={0.35} isAnimationActive={false} />
          <Tooltip {...TOOLTIP} formatter={(v: number) => [`${v}%`, "Score"]} />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** The three lines of the version trend, named the way the report names its views. */
const TREND_SERIES = [
  { key: "overall", name: "Overall", color: "#818cf8", width: 2.5, dash: undefined },
  { key: "recruiter", name: "Recruiter view", color: "#34d399", width: 2, dash: undefined },
  { key: "ats", name: "Keyword ATS view", color: "#fbbf24", width: 2, dash: "4 3" },
] as const;

export function VersionTrend({ data }: { data: { label: string; overall: number; recruiter: number; ats: number }[] }) {
  return (
    <div className="space-y-2">
      <div className="h-56 w-full" role="img" aria-label="Score trend across versions: overall, recruiter view and keyword ATS view">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 16, left: -16, bottom: 0 }}>
            <CartesianGrid stroke="#1e293b" vertical={false} />
            <XAxis dataKey="label" {...AXIS} />
            <YAxis domain={[0, 100]} {...AXIS} />
            <Tooltip {...TOOLTIP} />
            {TREND_SERIES.map((series) => (
              <Line
                key={series.key}
                type="monotone"
                dataKey={series.key}
                name={series.name}
                stroke={series.color}
                strokeWidth={series.width}
                strokeDasharray={series.dash}
                dot
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <ul aria-label="Chart legend" className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs text-slate-300">
        {TREND_SERIES.map((series) => (
          <li key={series.key} className="flex items-center gap-1.5">
            <svg width="18" height="6" aria-hidden>
              <line x1="0" y1="3" x2="18" y2="3" stroke={series.color} strokeWidth={series.width} strokeDasharray={series.dash} />
            </svg>
            {series.name}
          </li>
        ))}
      </ul>
    </div>
  );
}
