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
    <div className="space-y-10">
      <HomeHero />

      <section>
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="font-display text-xl font-semibold sm:text-2xl">Populares ahora</h2>
            <p className="mt-1 text-sm text-muted">Un vistazo al catálogo de demostración.</p>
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

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {FEATURED.map((track) => (
            <SongCard key={track.id} track={track} queue={FEATURED} />
          ))}
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-3">
        {STEPS.map(({ icon: Icon, title, text }, index) => (
          <div
            key={title}
            className="rounded-2xl border border-line/70 bg-surface/40 p-4 transition hover:border-accent/30"
          >
            <div className="flex items-center justify-between">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-accent/10 text-highlight">
                <Icon className="h-4 w-4" />
              </span>
              <span className="font-display text-xs font-semibold text-muted/60">
                0{index + 1}
              </span>
            </div>
            <h3 className="mt-3 text-sm font-semibold">{title}</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-muted">{text}</p>
          </div>
        ))}
      </section>

      <p className="pb-2 text-center text-[11px] leading-relaxed text-muted/60">
        Prototipo con datos mock. Los audios son previews públicos de demostración (SoundHelix).
      </p>
    </div>
  );
}
