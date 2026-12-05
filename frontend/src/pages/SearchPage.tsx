import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Loader2, Play, RotateCcw } from "lucide-react";
import { TrackRow } from "@/components/recommendations/TrackRow";
import { SearchBar } from "@/components/search/SearchBar";
import { Button } from "@/components/ui/Button";
import { LogoMark } from "@/components/ui/LogoMark";
import { Skeleton } from "@/components/ui/Skeleton";
import { useSearchRecommendations } from "@/hooks/useSearchRecommendations";
import { usePlayerStore } from "@/store/playerStore";

function LoadingRows() {
  return (
    <div className="mt-5 space-y-2" aria-label="Cargando recomendaciones">
      {Array.from({ length: 6 }).map((_, index) => (
        <div
          key={index}
          className="flex items-center gap-3 rounded-xl border border-line/40 bg-surface/30 p-2"
        >
          <Skeleton className="h-4 w-4" />
          <Skeleton className="h-12 w-12 rounded-lg" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3 w-1/3" />
            <Skeleton className="h-2.5 w-1/5" />
          </div>
          <Skeleton className="hidden h-1.5 w-20 sm:block" />
        </div>
      ))}
    </div>
  );
}

export function SearchPage() {
  const [params] = useSearchParams();
  const query = (params.get("q") ?? "").trim();
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const playTrack = usePlayerStore((state) => state.playTrack);

  const { data, isPending, isFetching, isError, refetch } = useSearchRecommendations(query);

  useEffect(() => {
    setExpanded(new Set());
  }, [query]);

  if (query.length < 2) {
    return (
      <section className="flex min-h-[55vh] flex-col items-center justify-center text-center">
        <div className="grid h-20 w-20 place-items-center rounded-2xl border border-line/70 bg-surface/60 shadow-lg shadow-ink/40">
          <LogoMark className="brand-glow h-10 w-10" />
        </div>
        <h1 className="serif-accent mt-6 text-[2.4rem] leading-none text-fg sm:text-5xl">
          ¿Qué quieres escuchar?
        </h1>
        <p className="mt-3 max-w-md text-sm leading-relaxed text-muted">
          Escribe un mood, un género o el nombre de una canción. El modelo hará el resto.
        </p>
        <div className="mt-7 w-full max-w-xl text-left">
          <SearchBar size="lg" autoFocus showRecents />
        </div>
      </section>
    );
  }

  const toggleExpanded = (id: string) => {
    setExpanded((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const queue = data?.results.map((item) => item.track) ?? [];

  return (
    <div>
      <SearchBar initialValue={query} />

      <div className="mt-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0 sm:flex-1">
          <p className="eyebrow eyebrow-accent">Resultados</p>
          <h1 className="mt-2 font-display text-2xl font-bold leading-tight tracking-[-0.02em] sm:text-3xl">
            {data ? `${data.results.length} canciones` : "Canciones"} parecidas a{" "}
            <span className="serif-accent text-gradient text-[1.2em]">«{query}»</span>
          </h1>
          <p className="mt-2 text-sm text-muted">
            Despliega cada resultado para ver 3 recomendaciones que no están en el top-10.
          </p>
        </div>

        {data && data.results.length > 0 && (
          <Button
            size="lg"
            onClick={() => playTrack(data.results[0].track, queue)}
            className="shrink-0 self-start sm:self-auto"
          >
            <Play className="h-4 w-4 fill-current" />
            Reproducir top 10
          </Button>
        )}
      </div>

      {data && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
          <span className="rounded-full border border-line/70 bg-surface/60 px-2 py-0.5 font-medium text-fg">
            {data.meta.model}
          </span>
          <span>{data.meta.candidates} candidatas</span>
          <span>{data.meta.tookMs} ms</span>
          {isFetching && <Loader2 className="h-3 w-3 animate-spin text-accent" />}
        </div>
      )}

      {isPending && query.length >= 2 && <LoadingRows />}

      {isError && !isPending && (
        <div className="mt-6 rounded-2xl border border-red-400/30 bg-red-500/5 p-6 text-center">
          <p className="text-sm font-medium">No se pudieron cargar las recomendaciones.</p>
          <p className="mt-1 text-xs text-muted">Revisa tu conexión e inténtalo de nuevo.</p>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void refetch()}
            className="mt-4 bg-elevated font-medium"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reintentar
          </Button>
        </div>
      )}

      {data && (
        <ol className="mt-5 space-y-1.5">
          {data.results.map((ranked, index) => (
            <TrackRow
              key={ranked.track.id}
              ranked={ranked}
              index={index}
              expanded={expanded.has(ranked.track.id)}
              onToggle={() => toggleExpanded(ranked.track.id)}
              related={data.related[ranked.track.id] ?? []}
              queue={queue}
            />
          ))}
        </ol>
      )}

      {data && (
        <p className="mt-5 text-center text-[11px] leading-relaxed text-muted/60">
          Similitud coseno normalizada. Los resultados y sus relacionados no comparten canciones.
        </p>
      )}
    </div>
  );
}
