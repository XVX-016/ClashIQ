"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export type THDistributionRow = {
  townHall: string;
  home: number;
  opponent: number;
};

export function THDistribution({ data }: { data: THDistributionRow[] }) {
  return (
    <div className="card-panel rounded-[1.75rem] p-6">
      <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Town Hall Distribution</p>
      <div className="mt-6 h-[320px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barGap={8}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="townHall" stroke="#64748b" />
            <YAxis allowDecimals={false} stroke="#64748b" />
            <Tooltip />
            <Legend />
            <Bar dataKey="home" name="Home" fill="#16a34a" radius={[8, 8, 0, 0]} />
            <Bar dataKey="opponent" name="Opponent" fill="#f97316" radius={[8, 8, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
