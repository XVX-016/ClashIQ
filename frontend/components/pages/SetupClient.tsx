"use client";

import type { FormEvent } from "react";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { ErrorPanel } from "@/components/ErrorPanel";
import { ingestClan, ingestWar } from "@/lib/api";

function normalizeClanTag(value: string) {
  const trimmed = decodeURIComponent(value || "").trim().toUpperCase();
  if (!trimmed) {
    return "";
  }
  return trimmed.startsWith("#") ? trimmed : `#${trimmed}`;
}

function buildForecastPath(warId: string) {
  return `/war/${encodeURIComponent(warId)}/forecast`;
}

export function SetupClient({ clanTag }: { clanTag: string }) {
  const router = useRouter();
  const initial = useMemo(() => {
    const decoded = decodeURIComponent(clanTag || "");
    return decoded.toLowerCase() === "new" ? "" : normalizeClanTag(decoded);
  }, [clanTag]);

  const [value, setValue] = useState(initial);
  const [status, setStatus] = useState("Idle");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextTag = normalizeClanTag(value);
    if (!nextTag) {
      setError("Enter a valid clan tag to start ingestion.");
      return;
    }

    setIsSubmitting(true);
    setError(null);
    try {
      setStatus("Syncing clan roster...");
      await ingestClan(nextTag);
      setStatus("Syncing current war...");
      const war = await ingestWar(nextTag);
      if (war.war_id) {
        setStatus("Redirecting to live forecast...");
        router.push(buildForecastPath(war.war_id));
      } else {
        setStatus("Clan tracked. Waiting for the next war...");
      }
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Setup failed");
      setStatus("Setup failed");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
      <div className="card-panel rounded-[2rem] p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Clan Setup</p>
        <h1 className="coc-title mt-4 text-3xl">Ingest a clan and jump straight into the war forecast.</h1>
        <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-600">
          This kicks off roster ingestion first, then fetches the current war or CWL round. Once the backend returns a war id, ClashIQ redirects you to the live forecast page.
        </p>

        <form className="mt-8 space-y-5" onSubmit={handleSubmit}>
          <label className="block">
            <span className="text-sm font-semibold text-slate-700">Clan Tag</span>
            <input
              className="coc-input mt-2"
              disabled={isSubmitting}
              onChange={(event) => setValue(event.target.value)}
              placeholder="#ABC123"
              value={value}
            />
          </label>
          <button
            className="coc-btn disabled:cursor-not-allowed disabled:opacity-60"
            disabled={isSubmitting}
            type="submit"
          >
            {isSubmitting ? "Setting up..." : "Start Ingestion"}
          </button>
        </form>
      </div>

      <div className="space-y-5">
        <div className="card-panel rounded-[2rem] p-6">
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Status</p>
          <p className="coc-title mt-4 text-2xl">{status}</p>
          <p className="mt-2 text-sm text-slate-600">The setup page will redirect to `/war/[warId]/forecast` as soon as the war ingestion finishes.</p>
        </div>
        {error ? <ErrorPanel title="Setup failed" message={error} onRetry={() => setError(null)} /> : null}
      </div>
    </section>
  );
}
