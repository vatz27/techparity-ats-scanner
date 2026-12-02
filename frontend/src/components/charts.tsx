// Recharts wrappers (FR-REP-01). Recharts is the only chart library in the app. The Report loads this module lazily
// (it is most of the page's JavaScript); the score ring at the top is plain SVG in ScoreGauge.tsx.
// Colours are the design tokens as CSS colours, so the charts follow the light and the dark theme.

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
import { toneFill, toneInk } from "@/lib/reportTone";
import { scoreTone } from "@/lib/utils";

const token = (name: string) => `rgb(var(--tp-${name}))`;

const AXIS = { stroke: token("line-strong"), tick: { fill: token("muted"), fontSize: 12 }, fontSize: 12 };
const TOOLTIP = {
  contentStyle: {
    background: token("surface"),
    border: `1px solid ${token("line")}`,
    borderRadius: 8,
    color: token("fg"),
    boxShadow: "var(--tp-shadow-pop)",
  },
  labelStyle: { color: token("muted") },
  itemStyle: { color: token("body") },
};

export function CompetencyBars({ data }: { data: Competency[] }) {
  return (
    <ul className="space-y-3">
      {data.map((c) => (
        <li key={c.category} className="space-y-1.5">
          <div className="flex justify-between gap-2 text-sm">
            <span className="text-body">{c.category}</span>
            <span className={`font-semibold ${toneInk[scoreTone(c.score)]}`}>
              {c.score}% <span className="font-normal text-muted">· {c.terms} {c.terms === 1 ? "term" : "terms"}</span>
            </span>
          </div>
          <Progress value={c.score} color={toneFill[scoreTone(c.score)]} label={`${c.category} ${c.score}%`} />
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
          <PolarGrid stroke={token("line")} />
          <PolarAngleAxis dataKey="category" tick={{ fill: token("body"), fontSize: 11 }} />
          <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
          <Radar dataKey="score" stroke={token("primary")} fill={token("pastel-lavender-ink")} fillOpacity={0.3} isAnimationActive={false} />
          <Tooltip {...TOOLTIP} formatter={(v: number) => [`${v}%`, "Score"]} />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** The three lines of the version trend, named the way the report names its views. */
const TREND_SERIES = [
  { key: "overall", name: "Overall", color: token("primary"), width: 2.5, dash: undefined },
  { key: "recruiter", name: "Recruiter view", color: token("success"), width: 2, dash: undefined },
  { key: "ats", name: "Keyword ATS view", color: token("warning"), width: 2, dash: "4 3" },
] as const;

export function VersionTrend({ data }: { data: { label: string; overall: number; recruiter: number; ats: number }[] }) {
  return (
    <div className="space-y-2">
      <div className="h-56 w-full" role="img" aria-label="Score trend across versions: overall, recruiter view and keyword ATS view">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 16, left: -16, bottom: 0 }}>
            <CartesianGrid stroke={token("line")} vertical={false} />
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
      <ul aria-label="Chart legend" className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs text-body">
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
