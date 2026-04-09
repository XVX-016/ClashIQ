import type { Metadata } from "next";
import type { ReactNode } from "react";
import Link from "next/link";

import "./globals.css";

export const metadata: Metadata = {
  title: "ClashIQ",
  description: "Live war forecasting and swing analysis for Clash of Clans.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="page-shell">
        <div className="grid-accent min-h-screen">
          <div className="mx-auto flex min-h-screen max-w-7xl flex-col px-4 py-6 sm:px-6 lg:px-8">
            <header className="card-panel rounded-3xl px-5 py-4 sm:px-6">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <Link href="/" className="inline-flex items-center gap-3">
                    <span className="rounded-full bg-ember-600 px-3 py-1 text-xs font-semibold uppercase tracking-[0.24em] text-white">
                      ClashIQ
                    </span>
                    <span className="text-sm font-medium text-slate-600">War Prediction System</span>
                  </Link>
                  <p className="mt-2 max-w-2xl text-sm text-slate-600">
                    Forecast the result before the war ends, track live swing attacks, and compare roster pressure in one place.
                  </p>
                </div>
                <nav className="flex items-center gap-3 text-sm text-slate-600">
                  <Link className="rounded-full border border-slate-200/70 bg-white/70 px-4 py-2 transition hover:bg-white" href="/clan/new/setup">
                    Clan Setup
                  </Link>
                </nav>
              </div>
            </header>
            <main className="flex-1 py-6">{children}</main>
          </div>
        </div>
      </body>
    </html>
  );
}
