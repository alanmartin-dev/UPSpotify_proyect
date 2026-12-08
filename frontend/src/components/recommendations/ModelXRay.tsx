import { Cpu, Database, Gauge } from "lucide-react";
import { formatScore } from "@/lib/format";
import type { RankedTrack, SearchMeta, Track } from "@/services/types";

type ModelXRayProps = {
  meta: SearchMeta;
  results: RankedTrack[];
  onSelectTrack: (track: Track) => void;
};

export function ModelXRay({ meta, results, onSelectTrack }: ModelXRayProps) {
  const maxScore = Math.max(...results.map((r) => r.score), 0.0001);

  return (
    <section className="reveal-up mt-4 rounded-2xl border border-line/80 bg-surface/80 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line/60 pb-3">
        <div>
          <p className="eyebrow eyebrow-accent">Rayos X del modelo</p>
          <p className="mt-1 text-xs text-muted">
            Distribución real de puntajes de similitud coseno para esta consulta.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted">
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-line/80 bg-elevated/70 px-2.5 py-1 text-fg">
            <Cpu className="h-3.5 w-3.5 text-accent" />
            {meta.model}
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-line/80 bg-elevated/70 px-2.5 py-1 tabular-nums">
            <Database className="h-3.5 w-3.5 text-accent" />
            {meta.candidates.toLocaleString()} candidatas
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-line/80 bg-elevated/70 px-2.5 py-1 tabular-nums">
            <Gauge className="h-3.5 w-3.5 text-accent" />
            {meta.tookMs} ms
          </span>
        </div>
      </div>

      {meta.terms && meta.terms.length > 0 && (
        <div className="mt-3 border-b border-line/60 pb-3">
          <p className="mb-1.5 text-[11px] font-medium text-muted">
            Términos procesados (NLP · prefijo de idioma y bigramas):
          </p>
          <div className="flex flex-wrap gap-1.5">
            {meta.terms.map((term) => {
              const isBigram = term.includes("_");
              return (
                <span
                  key={term}
                  className={
                    isBigram
                      ? "rounded-md border border-accent/45 bg-accent/15 px-2 py-0.5 font-mono text-[11px] font-medium text-accent"
                      : "rounded-md border border-line/80 bg-elevated/60 px-2 py-0.5 font-mono text-[11px] text-muted"
                  }
                >
                  {term}
                </span>
              );
            })}
          </div>
        </div>
      )}

      <div className="mt-3.5 space-y-2">
        {results.map(({ track, score }, idx) => {
          const widthPct = Math.max(4, Math.round((score / maxScore) * 100));
          return (
            <button
              key={track.id}
              type="button"
              onClick={() => onSelectTrack(track)}
              className="group flex w-full cursor-pointer items-center gap-3 rounded-lg px-2 py-1 text-left transition hover:bg-elevated/80"
            >
              <span className="w-5 shrink-0 text-right text-[11px] tabular-nums text-muted">
                #{idx + 1}
              </span>
              <span className="w-36 shrink-0 truncate text-xs text-fg group-hover:text-accent sm:w-52">
                {track.title}
              </span>
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-track/80">
                <div
                  className="similarity-fill h-full rounded-full bg-gradient-to-r from-accent to-accent-strong"
                  style={{ width: `${widthPct}%` }}
                />
              </div>
              <span className="w-12 shrink-0 text-right text-xs font-semibold tabular-nums text-accent">
                {formatScore(score)}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
