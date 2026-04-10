import Link from "next/link";

export function Navbar() {
  return (
    <header className="coc-nav sticky top-0 z-50">
      <div className="mx-auto flex w-full max-w-7xl items-center justify-between gap-4 px-0">
        <Link href="/" className="inline-flex items-center gap-3">
          <svg aria-hidden="true" width="32" height="36" viewBox="0 0 32 36">
            <path
              d="M16 1.5C11.6 1.5 7.7 2.7 4.5 4.4v12.2c0 8 4.7 14 11.5 17.9 6.8-3.9 11.5-9.9 11.5-17.9V4.4C24.3 2.7 20.4 1.5 16 1.5Z"
              fill="var(--coc-shield-blue)"
              stroke="var(--coc-gold)"
              strokeWidth="2"
              strokeLinejoin="round"
            />
            <text
              x="16"
              y="22"
              textAnchor="middle"
              fill="var(--coc-gold)"
              fontFamily="var(--font-coc-title)"
              fontSize="11"
            >
              IQ
            </text>
          </svg>
          <div className="leading-none">
            <div className="coc-title text-2xl sm:text-[1.9rem]">ClashIQ</div>
            <div className="mt-1 text-xs font-bold uppercase tracking-[0.26em] text-[var(--coc-parchment-dark)]">
              War Intelligence
            </div>
          </div>
        </Link>

        <Link href="/" className="coc-btn inline-flex items-center justify-center">
          Track a clan
        </Link>
      </div>
    </header>
  );
}
