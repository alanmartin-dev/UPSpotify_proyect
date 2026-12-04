import type { CSSProperties } from "react";
import { useNavigate } from "react-router-dom";
import { Sparkles } from "lucide-react";
import { HeroDeck } from "@/components/home/HeroDeck";
import { SearchBar } from "@/components/search/SearchBar";
import { ChipButton } from "@/components/ui/Chip";
import { useCatalogHealth } from "@/hooks/useSearchRecommendations";
import { addRecentSearch } from "@/lib/recentSearches";
import { MOCK_TRACKS } from "@/services/mock/mockData";

const SUGGESTIONS = [
  "De Música Ligera",
  "Chemical Brothers",
  "99 Problems",
  "rock en español",
  "música triste",
  "electronic",
];

const DECK = [MOCK_TRACKS[3], MOCK_TRACKS[11], MOCK_TRACKS[20]].filter(Boolean);

type Vars = CSSProperties & Record<`--${string}`, string>;
const delay = (ms: number): Vars => ({ "--hero-delay": `${ms}ms` });

export function HomeHero() {
  const navigate = useNavigate();
  const { data: health } = useCatalogHealth();

  const goToSearch = (query: string) => {
    addRecentSearch(query);
    navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <section className="relative isolate overflow-hidden rounded-[1.75rem] border border-line/60 bg-surface/25 px-5 py-8 sm:px-8 sm:py-10 lg:px-10 lg:py-14">
      {/* Atmósfera: estática, sin bucles nuevos. */}
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <div className="absolute -left-24 -top-32 h-80 w-80 rounded-full bg-accent/20 blur-[110px]" />
        <div className="absolute -right-28 top-8 h-96 w-96 rounded-full bg-accent-soft/20 blur-[130px]" />
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent/40 to-transparent" />
        <div
          className="absolute inset-0 opacity-[0.05]"
          style={{
            backgroundImage:
              "linear-gradient(to right, white 1px, transparent 1px), linear-gradient(to bottom, white 1px, transparent 1px)",
            backgroundSize: "44px 44px",
            maskImage: "radial-gradient(60% 70% at 30% 20%, black, transparent 75%)",
            WebkitMaskImage: "radial-gradient(60% 70% at 30% 20%, black, transparent 75%)",
          }}
        />
        <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-ink/70 to-transparent" />
      </div>

      <div className="relative grid items-center gap-10 min-[1440px]:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <div className="@container">
          <span
            className="hero-in inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-highlight sm:text-[11px]"
            style={delay(0)}
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span className="sm:hidden">Similitud coseno</span>
            <span className="hidden sm:inline">Recomendación con similitud coseno</span>
          </span>

          <h1
            className="hero-in mt-5 max-w-[32rem] font-display text-[clamp(2.05rem,10.5cqw,2.95rem)] font-bold leading-[1.06] tracking-tight text-balance"
            style={delay(70)}
          >
            Descríbelo.
            <span className="block text-gradient">Te encontramos la música.</span>
          </h1>

          <p
            className="hero-in mt-4 max-w-lg text-sm leading-relaxed text-muted sm:text-base min-[1440px]:pr-8"
            style={delay(140)}
          >
            Escribe lo que quieres escuchar y el modelo buscará las 10 canciones más parecidas.
            Cada una trae 3 recomendaciones extra que no están en el top-10.
          </p>

          <div className="hero-in relative z-20 mt-6 max-w-xl" style={delay(210)}>
            <div className="rounded-2xl transition-shadow duration-300 ease-out focus-within:ring-1 focus-within:ring-accent/40 focus-within:shadow-2xl focus-within:shadow-accent/25">
              <SearchBar size="lg" showRecents />
            </div>
          </div>

          <div className="hero-in mt-4 flex flex-wrap gap-2" style={delay(280)}>
            {SUGGESTIONS.map((suggestion) => (
              <ChipButton key={suggestion} onClick={() => goToSearch(suggestion)}>
                {suggestion}
              </ChipButton>
            ))}
          </div>

          <div
            className="hero-in mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-muted"
            style={delay(340)}
          >
            {health && (
              <span className="flex items-center gap-1.5 font-medium text-highlight">
                <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
                {health.songs.toLocaleString()} canciones · {health.genres.length} géneros en vivo
              </span>
            )}
            <span className="flex items-center gap-1.5">
              <span className="h-1 w-1 rounded-full bg-accent" aria-hidden="true" />
              Top 10 por búsqueda
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1 w-1 rounded-full bg-accent-soft" aria-hidden="true" />
              3 conexiones por canción
            </span>
          </div>
        </div>

        <HeroDeck tracks={DECK} className="hidden min-[1440px]:block" />
      </div>
    </section>
  );
}
