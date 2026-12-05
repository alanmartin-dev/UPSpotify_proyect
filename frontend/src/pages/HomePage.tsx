import { useNavigate } from "react-router-dom";
import { ArrowRight, Music2, Sparkles, Wand2 } from "lucide-react";
import { HomeHero } from "@/components/home/HomeHero";
import { SongCard } from "@/components/recommendations/SongCard";
import { Button } from "@/components/ui/Button";
import { addRecentSearch } from "@/lib/recentSearches";
import { MOCK_TRACKS } from "@/services/mock/mockData";

const FEATURED_INDEXES = [0, 3, 7, 11, 16, 20, 25, 31];
const FEATURED = FEATURED_INDEXES.map((index) => MOCK_TRACKS[index]).filter(Boolean);

const STEPS = [
  {
    icon: Wand2,
    title: "Describe el mood",
    text: "Un género, una vibra o el nombre de una canción. Sin formularios raros.",
  },
  {
    icon: Sparkles,
    title: "El modelo compara",
    text: "Similitud coseno entre tu consulta y los vectores del catálogo.",
  },
  {
    icon: Music2,
    title: "Escucha y explora",
    text: "10 resultados y 3 recomendaciones nuevas por cada uno.",
  },
];

export function HomePage() {
  const navigate = useNavigate();

  const goToSearch = (query: string) => {
    addRecentSearch(query);
    navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <div className="space-y-12">
      <HomeHero />

      <section>
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="eyebrow eyebrow-accent">Catálogo</p>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-[-0.02em] sm:text-[1.7rem]">
              Populares ahora
            </h2>
            <p className="mt-1.5 text-sm text-muted">
              Un vistazo al catálogo de demostración.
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

        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {FEATURED.map((track) => (
            <SongCard key={track.id} track={track} queue={FEATURED} />
          ))}
        </div>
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

      <p className="pb-2 text-center text-[11px] leading-relaxed text-muted/60">
        Prototipo con datos mock. Los audios son previews públicos de demostración (SoundHelix).
      </p>
    </div>
  );
}
