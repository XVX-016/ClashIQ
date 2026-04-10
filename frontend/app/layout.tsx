import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Navbar } from "@/components/layout/Navbar";

import "../styles/globals.css";

export const metadata: Metadata = {
  title: "ClashIQ",
  description: "Live war forecasting and swing analysis for Clash of Clans.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" style={{ backgroundColor: "var(--coc-brown-dark)" }}>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Nunito:wght@400;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="page-shell" style={{ backgroundColor: "var(--coc-brown-dark)" }}>
        <div
          style={{
            position: "fixed",
            inset: 0,
            pointerEvents: "none",
            zIndex: 0,
            background: "radial-gradient(ellipse at center, transparent 40%, rgba(0,0,0,0.7) 100%)",
          }}
        />
        <div style={{ position: "relative", zIndex: 1 }}>
          <Navbar />
        </div>
        <main style={{ position: "relative", zIndex: 1 }}>
          <div className="grid-accent min-h-screen">
            <div className="mx-auto flex min-h-screen w-full max-w-7xl flex-col px-4 py-6 sm:px-6 lg:px-8">{children}</div>
          </div>
        </main>
      </body>
    </html>
  );
}
