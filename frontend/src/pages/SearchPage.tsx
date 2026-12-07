import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, Cpu, Loader2, Play, RotateCcw, Search, Sparkles } from "lucide-react";
import { HeroMatchCard } from "@/components/recommendations/HeroMatchCard";
import { ModelXRay } from "@/components/recommendations/ModelXRay";
import { TrackRow } from "@/components/recommendations/TrackRow";
import { SearchBar } from "@/components/search/SearchBar";
import { Button } from "@/components/ui/Button";
import { ChipButton } from "@/components/ui/Chip";
import { LogoMark } from "@/components/ui/LogoMark";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAvailableModels } from "@/hooks/useAvailableModels";
import { useSearchRecommendations } from "@/hooks/useSearchRecommendations";
import { cn } from "@/lib/cn";
import { detectGenreFromQuery } from "@/lib/genreIntent";
import { addRecentSearch } from "@/lib/recentSearches";
import type { SearchModel } from "@/services/types";
import { usePlayerStore } from "@/store/playerStore";

const GENRE_FILTERS = [
  { id: "all", label: "Todos" },
  { id: "rock", label: "Rock" },
  { id: "hiphop", label: "Hip-Hop" },
  { id: "electronic", label: "Electronic" },
];

const MODEL_OPTIONS: { id: SearchModel; label: string }[] = [
  { id: "tfidf", label: "TF-IDF" },
  { id: "embed", label: "Embeddings" },
];

const RECOVERY_SUGGESTIONS = [
  "De Música Ligera",
  "Chemical Brothers",
  "99 Problems",
  "rock en español",
];

function readInitialModel(urlModel: string | null): SearchModel {
  if (urlModel === "embed" || urlModel === "tfidf") return urlModel;
  try {
    const saved = window.localStorage.getItem("searchModel");
    if (saved === "embed" || saved === "tfidf") return saved;
  } catch {
    // sin localStorage
  }
  return "tfidf";
}

function LoadingRows() {
  return (
    <div className="mt-5 space-y-2.5" aria-label="Cargando recomendaciones">
      <div className="rounded-2xl border border-line/50 bg-surface/40 p-5">
        <div className="flex items-center gap-4">
          <Skeleton className="h-24 w-24 rounded-2xl" />
          <div className="flex-1 space-y-2.5">
            <Skeleton className="h-4 w-2/5" />
            <Skeleton className="h-3 w-1/4" />
            <Skeleton className="h-10 w-3/4 rounded-xl" />
          </div>
        </div>
      </div>
      {Array.from({ length: 5 }).map((_, index) => (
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
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const query = (params.get("q") ?? "").trim();
  const explicitGenre = params.get("genre")?.toLowerCase() ?? null;
  const inferredGenre = detectGenreFromQuery(query);
  const activeGenre = explicitGenre ?? inferredGenre ?? "all";
  const isAutoGenre = Boolean(inferredGenre) && activeGenre === inferredGenre;

  const requestedModel = readInitialModel(params.get("model"));
  // Si el backend no cargó los embeddings (falta `embed-import` o no se pudo descargar Qwen3), model=embed
  // daría 503 en cada búsqueda: se usa TF-IDF y el botón se desactiva con la explicación.
  const { models: availableModels, settled: modelsSettled } = useAvailableModels();
  const embedUnavailable = availableModels !== undefined && !availableModels.includes("embed");
  const activeModel: SearchModel = embedUnavailable && requestedModel === "embed" ? "tfidf" : requestedModel;
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [showXRay, setShowXRay] = useState(false);
  const playTrack = usePlayerStore((state) => state.playTrack);

  const { data, isPending, isFetching, isError, refetch } = useSearchRecommendations(
    query,
    activeGenre,
    activeModel,
    activeModel !== "embed" || modelsSettled,
  );

  useEffect(() => {
    setExpanded(new Set());
  }, [query, activeGenre, activeModel]);

  const setGenre = (genreId: string) => {
    const next = new URLSearchParams(params);
    if (genreId === "all") {
      if (inferredGenre) next.set("genre", "all");
      else next.delete("genre");
    } else {
      next.set("genre", genreId);
    }
    setParams(next);
  };

  useEffect(() => {
    if (!embedUnavailable) return;
    try {
      // La búsqueda por voz también lee el modelo guardado: sin esto seguiría pidiendo embeddings.
      if (window.localStorage.getItem("searchModel") === "embed") {
        window.localStorage.setItem("searchModel", "tfidf");
      }
    } catch {
      // sin localStorage
    }
  }, [embedUnavailable]);

  const setModel = (modelId: SearchModel) => {
    try {
      window.localStorage.setItem("searchModel", modelId);
    } catch {
      // sin localStorage
    }
    const next = new URLSearchParams(params);
    next.set("model", modelId);
    setParams(next);
  };

  const trySuggestion = (suggestion: string) => {
    addRecentSearch(suggestion);
    navigate(`/search?q=${encodeURIComponent(suggestion)}`);
  };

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
          Escribe un verso, un artista, un género o un estado de ánimo. El modelo hará el resto.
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
  const topMatch = data && !data.meta.noMatch ? data.results[0] : undefined;
  const restResults = data && !data.meta.noMatch ? data.results.slice(1) : [];

  return (
    <div>
      <SearchBar initialValue={query} />

      {/* Barra de controles: filtros de género + selector de modelo (TF-IDF / Embeddings) */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filtrar por género">
          {isAutoGenre ? (
            <>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/60 bg-accent/15 px-3 py-1 text-xs font-medium text-accent">
                Solo {GENRE_FILTERS.find((g) => g.id === activeGenre)?.label ?? activeGenre}
              </span>
              <button
                type="button"
                onClick={() => setGenre("all")}
                className="cursor-pointer rounded-full border border-line/70 bg-surface/60 px-3 py-1 text-xs text-muted transition hover:border-accent/40 hover:text-fg"
              >
                Ver todos los géneros
              </button>
            </>
          ) : (
            GENRE_FILTERS.map((g) => {
              const selected = activeGenre === g.id;
              return (
                <button
                  key={g.id}
                  type="button"
                  onClick={() => setGenre(g.id)}
                  aria-pressed={selected}
                  className={cn(
                    "cursor-pointer rounded-full border px-3 py-1 text-xs font-medium transition",
                    selected
                      ? "border-accent/60 bg-accent/15 text-accent"
                      : "border-line/70 bg-surface/60 text-muted hover:border-accent/40 hover:text-fg",
                  )}
                >
                  {g.label}
                </button>
              );
            })
          )}
        </div>

        {/* Selector visible de modelo */}
        <div
          className="inline-flex items-center rounded-full border border-line/80 bg-surface/70 p-0.5 text-[11px]"
          role="group"
          aria-label="Modelo de búsqueda"
        >
          {MODEL_OPTIONS.map((opt) => {
            const selected = activeModel === opt.id;
            const unavailable = opt.id === "embed" && embedUnavailable;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setModel(opt.id)}
                aria-pressed={selected}
                disabled={unavailable}
                title={
                  unavailable
                    ? "Embeddings no está disponible: el servidor no cargó los vectores o el modelo Qwen3"
                    : undefined
                }
                className={cn(
                  "inline-flex cursor-pointer items-center gap-1 rounded-full px-2.5 py-1 font-medium transition",
                  "disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:text-muted",
                  selected
                    ? "bg-accent text-on-accent shadow-sm"
                    : "text-muted hover:text-fg",
                )}
              >
                {opt.id === "embed" && <Sparkles className="h-3 w-3" />}
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {requestedModel === "embed" && embedUnavailable && (
        <p role="status" className="mt-3 text-xs text-muted">
          Embeddings no está disponible en el servidor; esta búsqueda usa TF-IDF.
        </p>
      )}

      <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0 sm:flex-1">
          <p className="eyebrow eyebrow-accent">Resultados</p>
          <h1 className="mt-2 font-display text-2xl font-bold leading-tight tracking-[-0.02em] sm:text-3xl">
            {data && data.results.length === 0
              ? "Sin canciones para"
              : `${data ? `${data.results.length} canciones` : "Canciones"} parecidas a`}{" "}
            <span className="serif-accent text-gradient text-[1.2em]">«{query}»</span>
          </h1>
          {(!data || data.results.length > 0) && (
            <p className="mt-2 text-sm text-muted">
              Despliega cualquier canción para ver sus 3 conexiones fuera del top 10.
            </p>
          )}
        </div>

        {data && data.results.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
            <Button
              variant="outline"
              size="md"
              onClick={() => setShowXRay((v) => !v)}
              aria-expanded={showXRay}
            >
              <Cpu className="h-3.5 w-3.5 text-accent" />
              {showXRay ? "Ocultar ML" : "Detalles ML"}
            </Button>
            <Button
              size="lg"
              onClick={() => playTrack(data.results[0].track, queue)}
              className="shrink-0"
            >
              <Play className="h-4 w-4 fill-current" />
              Reproducir top {data.results.length}
            </Button>
          </div>
        )}
      </div>

      {data && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
          <span className="rounded-full border border-line/70 bg-surface/60 px-2.5 py-0.5 font-medium text-fg">
            {data.meta.model}
          </span>
          <span className="tabular-nums">{data.meta.candidates.toLocaleString()} candidatas</span>
          <span className="tabular-nums">{data.meta.tookMs} ms</span>
          {isFetching && <Loader2 className="h-3 w-3 animate-spin text-accent" />}
        </div>
      )}

      {showXRay && data && data.results.length > 0 && (
        <ModelXRay
          meta={data.meta}
          results={data.results}
          onSelectTrack={(track) => playTrack(track, queue)}
        />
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

      {data && (data.meta.noMatch || data.results.length === 0) && (
        <div className="mt-6 rounded-2xl border border-line/70 bg-surface/60 p-8 text-center">
          <div className="mx-auto grid h-12 w-12 place-items-center rounded-xl border border-line bg-elevated text-accent">
            <Search className="h-5 w-5" />
          </div>
          <p className="mt-4 font-display text-base font-semibold text-fg">
            {data.meta.message ?? "No se encontraron canciones relacionadas"}
          </p>
          <p className="mt-1.5 text-sm text-muted">
            Prueba con otro título, artista, género o elige una de estas búsquedas rápidas:
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            {RECOVERY_SUGGESTIONS.map((s) => (
              <ChipButton key={s} onClick={() => trySuggestion(s)}>
                {s}
              </ChipButton>
            ))}
          </div>
        </div>
      )}

      {/* Coincidencia débil: ninguna canción tiene todas las palabras. Con un filtro de género activo se busca
          por género ("rock en español"), no una canción concreta: ahí el aviso confundiría. */}
      {topMatch && data?.meta.weakMatch && activeGenre === "all" && (
        <div
          role="status"
          className="mt-6 flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-fg"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
          <p className="leading-snug">
            <span className="font-semibold">Coincidencia débil.</span>{" "}
            <span className="text-muted">
              Ninguna canción tiene todas las palabras de «{query}». Puede que la canción no esté en el catálogo
              o que la búsqueda tenga un error.
            </span>
          </p>
        </div>
      )}

      {topMatch && data && (
        <div className="mt-6 space-y-5">
          <HeroMatchCard
            ranked={topMatch}
            query={query}
            expanded={expanded.has(topMatch.track.id)}
            onToggle={() => toggleExpanded(topMatch.track.id)}
            related={data.related[topMatch.track.id] ?? []}
            queue={queue}
          />

          {restResults.length > 0 && (
            <div>
              <p className="eyebrow mb-2.5">
                Más coincidencias (#2 – #{data.results.length})
              </p>
              <ol className="space-y-1.5">
                {restResults.map((ranked, idx) => (
                  <TrackRow
                    key={ranked.track.id}
                    ranked={ranked}
                    index={idx + 1}
                    query={query}
                    expanded={expanded.has(ranked.track.id)}
                    onToggle={() => toggleExpanded(ranked.track.id)}
                    related={data.related[ranked.track.id] ?? []}
                    queue={queue}
                  />
                ))}
              </ol>
            </div>
          )}
        </div>
      )}

      {data && !data.meta.noMatch && data.results.length > 0 && (
        <p className="mt-6 text-center text-[11px] leading-relaxed text-muted/60">
          Similitud coseno normalizada. Los resultados y sus conexiones no comparten canciones.
        </p>
      )}
    </div>
  );
}
