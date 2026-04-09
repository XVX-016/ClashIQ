"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const tabs = [
  { label: "Forecast", slug: "forecast" },
  { label: "Impact", slug: "impact" },
  { label: "Roster", slug: "roster" },
];

export function WarNav({ warId }: { warId: string }) {
  const pathname = usePathname();
  const encodedWarId = encodeURIComponent(warId);

  return (
    <nav className="flex flex-wrap gap-3">
      {tabs.map((tab) => {
        const href = `/war/${encodedWarId}/${tab.slug}`;
        const active = pathname === href;
        return (
          <Link
            key={tab.slug}
            href={href}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              active ? "bg-slate-950 text-white" : "border border-slate-200 bg-white/75 text-slate-700 hover:bg-white"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
