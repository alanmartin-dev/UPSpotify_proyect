import { useNavigate } from "react-router-dom";
import { ArrowRight, Music2, Sparkles, Wand2 } from "lucide-react";
import { SongCard } from "@/components/recommendations/SongCard";
import { SearchBar } from "@/components/search/SearchBar";
import { addRecentSearch } from "@/lib/recentSearches";
import { MOCK_TRACKS } from "@/services/mock/mockData";

const SUGGESTIONS = [
  "chill para estudiar",
  "para el gym",
  "indie nocturno",
  "clásicos de los 90",
  "algo para llorar",
  "descubrir algo nuevo",
];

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
      <section className="relative overflow-hidden rounded-3xl border border-line/70 bg-surface/40 p-5 sm:p-8">
        <div
          className="absolute -right-24 -top-28 h-72 w-72 rounded-full bg-accent/20 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-32 -left-20 h-64 w-64 rounded-full bg-accent-soft/15 blur-3xl"
          aria-hidden="true"
        />

        <div className="relative">
          <span className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-accent sm:text-[11px]">
            <Sparkles className="h-3.5 w-3.5" />
            <span className="sm:hidden">Similitud coseno</span>
            <span className="hidden sm:inline">Recomendación con similitud coseno</span>
          </span>

          <h1 className="mt-4 max-w-2xl font-display text-3xl font-bold leading-[1.08] tracking-tight sm:text-4xl lg:text-[3.25rem]">
            Descríbelo. <span className="text-gradient">Te encontramos la música.</span>
          </h1>

          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted sm:text-base">
            Escribe lo que quieres escuchar y el modelo buscará las 10 canciones más parecidas.
            Cada una trae 3 recomendaciones extra que no están en el top-10.
          </p>

          <div className="mt-6 max-w-2xl">
            <SearchBar size="lg" showRecents />
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => goToSearch(suggestion)}
                className="cursor-pointer rounded-full border border-line/80 bg-ink/40 px-3 py-1.5 text-xs text-muted transition hover:border-accent/50 hover:text-fg"
              >
                {suggestion}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section>
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="font-display text-xl font-semibold sm:text-2xl">Populares ahora</h2>
            <p className="mt-1 text-sm text-muted">Un vistazo al catálogo de demostración.</p>
          </div>
          <button
            type="button"
            onClick={() => goToSearch("descubrir algo nuevo")}
            className="hidden cursor-pointer items-center gap-1.5 text-xs font-medium text-accent transition hover:text-fg sm:flex"
          >
            Explorar <ArrowRight className="h-3.5 w-3.5" />
          </button>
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
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-accent/10 text-accent">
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
