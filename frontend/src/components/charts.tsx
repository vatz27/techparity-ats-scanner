// Recharts wrappers (FR-REP-01). Recharts is the only chart library in the app.

import {
  CartesianGrid,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  RadialBar,
  RadialBarChart,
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

export function ScoreGauge({ value, label, size = 168 }: { value: number; label: string; size?: number }) {
  const tone = scoreTone(value);
  return (
    <div className="relative mx-auto" style={{ width: size, height: size }} role="img" aria-label={`${label}: ${value}%`}>
      <ResponsiveContainer>
        <RadialBarChart
          innerRadius="78%"
          outerRadius="100%"
          data={[{ value, fill: toneHex[tone] }]}
          startAngle={90}
          endAngle={-270}
        >
          <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
          <RadialBar dataKey="value" cornerRadius={10} background={{ fill: "#1e293b" }} isAnimationActive={false} />
        </RadialBarChart>
      </ResponsiveContainer>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={`text-4xl font-extrabold tracking-tight ${toneText[tone]}`}>{value}%</span>
        <span className="text-xs font-medium text-slate-400">{label}</span>
      </div>
    </div>
  );
}

export function CompetencyBars({ data }: { data: Competency[] }) {
  return (
    <ul className="space-y-3">
      {data.map((c) => (
        <li key={c.category} className="space-y-1.5">
          <div className="flex justify-between gap-2 text-sm">
            <span className="text-slate-200">{c.category}</span>
            <span className={`font-semibold ${toneText[scoreTone(c.score)]}`}>
              {c.score}% <span className="font-normal text-slate-500">· {c.terms} terms</span>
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

export function VersionTrend({ data }: { data: { label: string; overall: number; recruiter: number; ats: number }[] }) {
  return (
    <div className="h-56 w-full" role="img" aria-label="Score trend across versions">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, left: -16, bottom: 0 }}>
          <CartesianGrid stroke="#1e293b" vertical={false} />
          <XAxis dataKey="label" {...AXIS} />
          <YAxis domain={[0, 100]} {...AXIS} />
          <Tooltip {...TOOLTIP} />
          <Line type="monotone" dataKey="overall" name="Overall" stroke="#818cf8" strokeWidth={2.5} dot isAnimationActive={false} />
          <Line type="monotone" dataKey="recruiter" name="Recruiter view" stroke="#34d399" strokeWidth={2} dot isAnimationActive={false} />
          <Line
            type="monotone"
            dataKey="ats"
            name="Keyword ATS view"
            stroke="#fbbf24"
            strokeWidth={2}
            strokeDasharray="4 3"
            dot
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
