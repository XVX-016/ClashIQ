"use client";

type ErrorPanelProps = {
  title?: string;
  message: string;
  onRetry?: () => void | Promise<void>;
};

export function ErrorPanel({ title = "Request failed", message, onRetry }: ErrorPanelProps) {
  return (
    <div className="card-panel rounded-[1.75rem] border border-red-200/70 p-6 text-red-950">
      <p className="text-xs font-semibold uppercase tracking-[0.22em] text-red-600">{title}</p>
      <p className="mt-3 text-sm leading-6 text-red-900/80">{message}</p>
      {onRetry ? (
        <button
          className="mt-5 rounded-full bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-500"
          onClick={() => void onRetry()}
          type="button"
        >
          Retry
        </button>
      ) : null}
    </div>
  );
}
