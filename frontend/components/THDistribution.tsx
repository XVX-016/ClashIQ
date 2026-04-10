"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export type THDistributionRow = {
  townHall: string;
  home: number;
  opponent: number;
};

export function THDistribution({ data }: { data: THDistributionRow[] }) {
  return (
    <div className="coc-card">
      <h2 className="coc-title text-[26px]">Town Hall distribution</h2>
      <div className="mt-6 h-[320px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barGap={8}>
            <CartesianGrid stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="townHall" tick={{ fill: "var(--coc-parchment)", fontSize: 12 }} axisLine={{ stroke: "rgba(245,200,66,0.14)" }} tickLine={false} />
            <YAxis allowDecimals={false} tick={{ fill: "var(--coc-parchment)", fontSize: 12 }} axisLine={{ stroke: "rgba(245,200,66,0.14)" }} tickLine={false} />
            <Tooltip
              contentStyle={{
                background: "var(--coc-brown-mid)",
                border: "1px solid var(--coc-gold-dark)",
                borderRadius: "10px",
                color: "var(--coc-parchment)",
              }}
              cursor={{ fill: "rgba(245,200,66,0.06)" }}
              labelStyle={{ color: "var(--coc-parchment)" }}
              itemStyle={{ color: "var(--coc-parchment)" }}
            />
            <Legend wrapperStyle={{ color: "var(--coc-parchment)" }} />
            <Bar dataKey="home" name="Home" fill="var(--coc-green)" radius={[8, 8, 0, 0]} />
            <Bar dataKey="opponent" name="Opponent" fill="var(--coc-red)" radius={[8, 8, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
