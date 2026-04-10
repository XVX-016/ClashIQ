"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const tabs = [
  { label: "Forecast", slug: "forecast" },
  { label: "Impact", slug: "impact" },
  { label: "Roster", slug: "roster" },
  { label: "Report", slug: "report" },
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
            className={`inline-flex items-center justify-center rounded-xl px-4 py-2 text-sm font-semibold transition ${
              active
                ? "coc-btn"
                : "border-2 border-[var(--coc-gold-dark)] bg-black/20 text-[var(--coc-parchment)] hover:border-[var(--coc-gold)] hover:bg-black/30"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
