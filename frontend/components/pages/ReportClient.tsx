"use client";

import { useCallback, useMemo } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ErrorPanel } from "@/components/ErrorPanel";
import { PanelSkeleton } from "@/components/LoadingSkeleton";
import { usePollingResource } from "@/hooks/usePollingResource";
import { getWarReport, type WarReportResponse } from "@/lib/api";

function formatReportDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function formatTimelineLabel(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function formatSignedDelta(value: number) {
  if (Math.abs(value) < 0.05) {
    return "0";
  }
  const rounded = Math.round(value * 10) / 10;
  const display = Number.isInteger(rounded) ? rounded.toFixed(0) : rounded.toFixed(1);
  return `${rounded > 0 ? "+" : ""}${display}`;
}

function resultBannerTone(outcome: WarReportResponse["result"]["outcome"]) {
  if (outcome === "win") {
    return {
      label: "VICTORY",
      color: "var(--coc-green)",
      background: "rgba(39,174,96,0.15)",
      borderColor: "var(--coc-green)",
      shadow: "0 0 20px rgba(39,174,96,0.5)",
    };
  }
  if (outcome === "loss") {
    return {
      label: "DEFEAT",
      color: "var(--coc-red)",
      background: "rgba(192,57,43,0.15)",
      borderColor: "var(--coc-red)",
      shadow: "0 0 20px rgba(192,57,43,0.45)",
    };
  }
  return {
    label: "DRAW",
    color: "var(--coc-gold)",
    background: "rgba(245,200,66,0.12)",
    borderColor: "var(--coc-gold)",
    shadow: "0 0 20px rgba(245,200,66,0.35)",
  };
}

function brierVisual(score: number) {
  const clamped = Math.max(0, Math.min(1, score));
  const width = `${Math.max(0, Math.min(100, (1 - clamped / 0.5) * 100))}%`;
  if (clamped <= 0.1) {
    return {
      width,
      fill: "linear-gradient(90deg, var(--coc-green-dark), var(--coc-green))",
    };
  }
  if (clamped <= 0.25) {
    return {
      width,
      fill: "linear-gradient(90deg, var(--coc-gold-dark), var(--coc-gold))",
    };
  }
  return {
    width,
    fill: "linear-gradient(90deg, var(--coc-red-dark), var(--coc-red))",
  };
}

function Stars({ filled, total = 6, size = 14 }: { filled: number; total?: number; size?: number }) {
  const clamped = Math.max(0, Math.min(total, Math.round(filled)));
  return (
    <span className="coc-stars" aria-hidden="true">
      {Array.from({ length: total }).map((_, index) => (
        <span
          key={index}
          className={`coc-star ${index < clamped ? "coc-star-filled" : "coc-star-empty"}`}
          style={{ width: size, height: size }}
        />
      ))}
    </span>
  );
}

function StatusIcon({ correct }: { correct: boolean }) {
  return correct ? (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M5 13.2 9.5 17.5 19 7.5" fill="none" stroke="var(--coc-green)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  ) : (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M6 6 18 18M18 6 6 18" fill="none" stroke="var(--coc-red)" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

function DeltaStarIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="m12 2.5 2.9 5.87 6.48.94-4.69 4.57 1.11 6.45L12 17.3l-5.8 3.03 1.11-6.45-4.69-4.57 6.48-.94Z"
        fill="var(--coc-gold)"
      />
    </svg>
  );
}

function ReportLoading() {
  return (
    <div className="mx-auto flex w-full max-w-[980px] flex-col gap-5 px-6 py-6">
      <PanelSkeleton className="h-24" lines={2} />
      <PanelSkeleton className="h-40" lines={3} />
      <PanelSkeleton className="h-48" lines={3} />
      <PanelSkeleton className="h-[22rem]" lines={4} />
      <PanelSkeleton className="h-[28rem]" lines={8} />
    </div>
  );
}

export function ReportClient({ warId }: { warId: string }) {
  const fetchReport = useCallback(() => getWarReport(warId), [warId]);
  const resource = usePollingResource(fetchReport, 60000);

  const derived = useMemo(() => {
    if (!resource.data) {
      return null;
    }

    const tone = resultBannerTone(resource.data.result.outcome);
    const topSet = new Set(resource.data.top_overperformers);
    const bottomSet = new Set(resource.data.bottom_underperformers);
    const timeline = resource.data.forecast_timeline.map((point) => ({
      ...point,
      label: formatTimelineLabel(point.generated_at),
      winPercent: Math.round(point.win_prob_home * 1000) / 10,
    }));

    return {
      tone,
      topSet,
      bottomSet,
      timeline,
      brier: brierVisual(resource.data.prediction_accuracy.brier_score),
    };
  }, [resource.data]);

  if (resource.isLoading && !resource.data) {
    return <ReportLoading />;
  }

  if (resource.error && !resource.data) {
    return (
      <div className="mx-auto w-full max-w-[980px] px-6 py-6">
        <ErrorPanel title="Report unavailable" message={resource.error.message} onRetry={resource.retry} />
      </div>
    );
  }

  const report = resource.data!;
  const view = derived!;

  return (
    <div className="mx-auto flex w-full max-w-[980px] flex-col gap-5 px-6 py-6">
      {resource.error ? <ErrorPanel title="Refresh failed" message={resource.error.message} onRetry={resource.retry} /> : null}

      <header className="space-y-2">
        <h1 className="coc-title text-[40px]">War report</h1>
        <p className="text-[var(--coc-parchment)]">
          {report.home_name} vs {report.opponent_name} {"—"} {formatReportDate(report.war_date)}
        </p>
      </header>

      <section
        className="coc-card"
        style={{
          background: view.tone.background,
          borderColor: view.tone.borderColor,
          boxShadow: `0 0 0 1px ${view.tone.borderColor}, inset 0 1px 0 rgba(255,230,128,0.08), 0 8px 24px rgba(0,0,0,0.55)`,
        }}
      >
        <div className="text-center">
          <div
            className="coc-title text-[48px]"
            style={{
              color: view.tone.color,
              textShadow: `${view.tone.shadow}, 0 2px 4px rgba(0,0,0,0.8)`,
            }}
          >
            {view.tone.label}
          </div>
          <div className="mt-3 text-[28px] font-extrabold text-white">
            {report.result.home_stars}★ — {report.result.opp_stars}★
          </div>
        </div>
      </section>

      <section className="coc-card">
        <h2 className="coc-title text-[28px]">Forecast accuracy</h2>
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div className="rounded-xl border border-[rgba(245,200,66,0.14)] bg-black/15 p-4">
            <div className="text-sm uppercase tracking-[0.22em] text-[var(--coc-stone-light)]">Prediction result</div>
            <div className="mt-4 flex items-center gap-3">
              <StatusIcon correct={report.prediction_accuracy.was_correct} />
              <div>
                <div className="font-bold text-[var(--coc-parchment)]">
                  Predicted {report.prediction_accuracy.predicted_outcome}
                </div>
                <div className="mt-1 text-sm text-[var(--coc-stone-light)]">
                  {report.prediction_accuracy.was_correct ? "Matched final result" : "Missed the final result"}
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-[rgba(245,200,66,0.14)] bg-black/15 p-4">
            <div className="text-sm uppercase tracking-[0.22em] text-[var(--coc-stone-light)]">Brier score</div>
            <div className="mt-4 coc-bar-track">
              <div
                className="coc-bar-fill"
                style={{
                  width: view.brier.width,
                  background: view.brier.fill,
                }}
              />
            </div>
            <div className="mt-3 text-sm text-[var(--coc-parchment)]">
              {report.prediction_accuracy.brier_score.toFixed(3)} prediction error
            </div>
          </div>
        </div>
      </section>

      <section className="coc-card">
        <h2 className="coc-title text-[28px]">Forecast over time</h2>
        <div className="mt-5 h-[320px] w-full">
          {view.timeline.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={view.timeline}>
                <CartesianGrid stroke="rgba(255,255,255,0.05)" />
                <XAxis
                  dataKey="label"
                  tick={{ fill: "var(--coc-parchment)", fontSize: 12 }}
                  axisLine={{ stroke: "rgba(245,200,66,0.14)" }}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 100]}
                  tickFormatter={(value: number) => `${value}%`}
                  tick={{ fill: "var(--coc-parchment)", fontSize: 12 }}
                  axisLine={{ stroke: "rgba(245,200,66,0.14)" }}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(value: number) => [`${Number(value).toFixed(1)}%`, "Win probability"]}
                  labelFormatter={(_, payload) => {
                    const point = payload?.[0]?.payload as { generated_at?: string } | undefined;
                    return point?.generated_at ? formatReportDate(point.generated_at) : "";
                  }}
                  contentStyle={{
                    background: "var(--coc-brown-mid)",
                    border: "1px solid var(--coc-gold-dark)",
                    borderRadius: "10px",
                    color: "var(--coc-parchment)",
                  }}
                  cursor={{ stroke: "rgba(245,200,66,0.2)" }}
                  labelStyle={{ color: "var(--coc-parchment)" }}
                  itemStyle={{ color: "var(--coc-parchment)" }}
                />
                <ReferenceLine
                  y={50}
                  stroke="var(--coc-stone)"
                  strokeDasharray="4 4"
                  label={{
                    value: "50%",
                    fill: "var(--coc-stone-light)",
                    fontSize: 12,
                    position: "right",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="winPercent"
                  stroke="var(--coc-gold)"
                  strokeWidth={2}
                  dot={{ r: 3, fill: "var(--coc-gold)" }}
                  activeDot={{ r: 5, fill: "var(--coc-gold)" }}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center rounded-xl border border-[rgba(245,200,66,0.14)] bg-black/12 text-sm text-[var(--coc-stone-light)]">
              No forecast history recorded for this war yet.
            </div>
          )}
        </div>
      </section>

      <section className="coc-card">
        <h2 className="coc-title text-[28px]">Player performance</h2>
        <div className="mt-5 overflow-x-auto rounded-xl border border-[rgba(245,200,66,0.14)]">
          <table className="min-w-full border-separate border-spacing-0">
            <thead>
              <tr style={{ background: "var(--coc-brown-dark)" }}>
                {["Pos", "Player", "TH", "Stars earned", "Delta"].map((label) => (
                  <th
                    key={label}
                    className="px-4 py-3 text-left text-[13px] tracking-[0.5px] text-[var(--coc-gold)]"
                    style={{ fontFamily: "var(--font-coc-title)" }}
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.player_performance.map((player, index) => {
                const isTop = view.topSet.has(player.player_tag);
                const isBottom = view.bottomSet.has(player.player_tag);
                const deltaColor = player.delta > 0 ? "var(--coc-green)" : player.delta < 0 ? "var(--coc-red)" : "var(--coc-stone-light)";
                const rowBorder = isTop ? "var(--coc-gold)" : isBottom ? "var(--coc-red)" : "transparent";
                const rowBackground = isTop
                  ? "rgba(245,200,66,0.08)"
                  : isBottom
                    ? "rgba(192,57,43,0.08)"
                    : index % 2 === 0
                      ? "rgba(255,255,255,0.03)"
                      : "transparent";

                return (
                  <tr key={player.player_tag} style={{ background: rowBackground }}>
                    <td className="px-4 py-4 font-bold text-[var(--coc-gold)]" style={{ borderLeft: `3px solid ${rowBorder}` }}>
                      {player.map_position}
                    </td>
                    <td className="px-4 py-4 text-[var(--coc-parchment)]">{player.name}</td>
                    <td className="px-4 py-4">
                      <span className="coc-th-badge">TH{player.town_hall_level}</span>
                    </td>
                    <td className="px-4 py-4">
                      <div className="flex flex-col gap-1">
                        <Stars filled={player.actual_stars} total={Math.max(3, report.attacks_per_member * 3)} />
                        <span className="text-xs text-[var(--coc-stone-light)]">Expected {player.expected_stars.toFixed(1)}</span>
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      <div className="inline-flex items-center gap-2 font-bold" style={{ color: deltaColor }}>
                        <DeltaStarIcon />
                        <span>{formatSignedDelta(player.delta)}</span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-4 text-sm text-[var(--coc-stone-light)]">
          Expected stars based on pre-war matchup predictions.
        </p>
      </section>
    </div>
  );
}
