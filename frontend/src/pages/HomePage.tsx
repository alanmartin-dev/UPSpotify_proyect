import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Music2, Sparkles, Wand2 } from "lucide-react";
import { HomeHero } from "@/components/home/HomeHero";
import { SongCard } from "@/components/recommendations/SongCard";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { addRecentSearch } from "@/lib/recentSearches";
import { musicRepository } from "@/services";
import type { Track } from "@/services/types";

const STEPS = [
  {
    icon: Wand2,
    title: "Cuéntanos qué buscas",
    text: "Escribe un género, una vibra o una canción que te guste.",
  },
  {
    icon: Sparkles,
    title: "Encuentra opciones",
    text: "Te mostramos canciones que encajan con lo que nos contaste.",
  },
  {
    icon: Music2,
    title: "Escucha y descubre",
    text: "Prueba los resultados y descubre artistas nuevos.",
  },
];

const CATALOG_LIMIT = 11;
const HERO_TRACKS = 3;

export function HomePage() {
  const navigate = useNavigate();
  const catalog = useQuery({
    queryKey: ["home-catalog"],
    queryFn: () => musicRepository.catalog(CATALOG_LIMIT),
    staleTime: 5 * 60 * 1000,
  });
  const tracks: Track[] = catalog.data ?? [];
  const featuredTracks = tracks.slice(HERO_TRACKS);

  const goToSearch = (query: string) => {
    addRecentSearch(query);
    navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <div className="space-y-12">
      <HomeHero tracks={tracks.slice(0, HERO_TRACKS)} />

      <section>
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="eyebrow eyebrow-accent">Catálogo</p>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-[-0.02em] sm:text-[1.7rem]">
              Desde el catálogo
            </h2>
            <p className="mt-1.5 text-sm text-muted">
              Canciones disponibles para descubrir.
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => goToSearch("descubrir algo nuevo")}
            className="hidden font-medium text-accent hover:bg-transparent hover:text-fg sm:inline-flex"
          >
            Explorar <ArrowRight className="h-3.5 w-3.5" />
          </Button>
        </div>

        {catalog.isLoading ? (
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {Array.from({ length: CATALOG_LIMIT - HERO_TRACKS }, (_, index) => (
              <div key={index} className="rounded-2xl border border-line/60 bg-surface/55 p-2.5">
                <Skeleton className="aspect-square w-full rounded-xl" />
                <Skeleton className="mt-3 h-4 w-3/4" />
                <Skeleton className="mt-2 h-3 w-1/2" />
              </div>
            ))}
          </div>
        ) : catalog.isError ? (
          <div className="mt-5 rounded-2xl border border-line/60 bg-surface/35 px-5 py-6 text-center">
            <p className="font-display text-sm font-semibold text-fg">No pudimos cargar las canciones.</p>
            <p className="mt-1 text-xs text-muted">Revisa la conexión con el backend y vuelve a intentarlo.</p>
            <Button variant="outline" size="sm" onClick={() => void catalog.refetch()} className="mt-4">
              Reintentar
            </Button>
          </div>
        ) : featuredTracks.length > 0 ? (
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {featuredTracks.map((track) => (
              <SongCard key={track.id} track={track} queue={tracks} />
            ))}
          </div>
        ) : (
          <p className="mt-5 rounded-2xl border border-line/60 bg-surface/35 px-5 py-6 text-center text-sm text-muted">
            Aún no hay canciones en el catálogo.
          </p>
        )}
      </section>

      <section className="overflow-hidden rounded-2xl border border-line/60 bg-surface/25">
        <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line/50 px-5 py-4 sm:px-6">
          <p className="eyebrow">Cómo funciona</p>
          <p className="text-[11px] text-muted/80">Tres pasos, cero formularios</p>
        </div>
        <div className="grid divide-y divide-line/50 sm:grid-cols-3 sm:divide-x sm:divide-y-0">
          {STEPS.map(({ icon: Icon, title, text }, index) => (
            <div key={title} className="group relative p-5 sm:p-6">
              <div className="flex items-baseline justify-between">
                <span className="serif-accent text-[1.9rem] leading-none text-accent/85">
                  0{index + 1}
                </span>
                <Icon className="h-4 w-4 text-muted/70 transition group-hover:text-accent" />
              </div>
              <h3 className="mt-4 font-display text-sm font-semibold tracking-[-0.01em]">
                {title}
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-muted">{text}</p>
            </div>
          ))}
        </div>
      </section>

    </div>
  );
}
