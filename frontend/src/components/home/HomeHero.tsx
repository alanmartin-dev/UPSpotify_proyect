import type { CSSProperties } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowUpRight, Sparkles } from "lucide-react";
import { HeroDeck } from "@/components/home/HeroDeck";
import { SearchBar } from "@/components/search/SearchBar";
import { ChipButton } from "@/components/ui/Chip";
import { LogoMark } from "@/components/ui/LogoMark";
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

const DECK = [MOCK_TRACKS[3], MOCK_TRACKS[11], MOCK_TRACKS[20]].filter(Boolean);

type Vars = CSSProperties & Record<`--${string}`, string>;
const delay = (ms: number): Vars => ({ "--hero-delay": `${ms}ms` });

export function HomeHero() {
  const navigate = useNavigate();

  const goToSearch = (query: string) => {
    addRecentSearch(query);
    navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <section className="relative isolate overflow-hidden rounded-[2rem] border border-line/60 bg-surface/25 px-5 py-9 sm:px-8 sm:py-12 lg:px-10 lg:py-14">
      {/* Atmósfera: estática, sin bucles nuevos. La marca queda como textura. */}
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <div className="absolute -left-24 -top-32 h-80 w-80 rounded-full bg-accent/[0.13] blur-[110px]" />
        <div className="absolute -right-28 top-4 h-96 w-96 rounded-full bg-accent-soft/[0.08] blur-[130px]" />
        <LogoMark className="absolute -right-10 -top-12 h-72 w-72 rotate-[8deg] opacity-[0.05] sm:-right-6 sm:h-96 sm:w-96" />
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent/45 to-transparent" />
        <div
          className="absolute inset-0 opacity-[0.045]"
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
            className="hero-in inline-flex items-center gap-2 rounded-full border border-accent/25 bg-accent/[0.07] px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-accent sm:text-[11px]"
            style={delay(0)}
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span className="sm:hidden">Similitud coseno</span>
            <span className="hidden sm:inline">Búsqueda semántica por similitud coseno</span>
          </span>

          <h1 className="hero-in mt-6 max-w-[34rem] text-balance" style={delay(70)}>
            <span className="block font-display text-[clamp(2rem,9.5cqw,2.9rem)] font-extrabold leading-[1.02] tracking-[-0.035em] text-fg">
              Descríbelo.
            </span>
            <span className="serif-accent mt-0.5 block text-[clamp(2.05rem,10.5cqw,3.55rem)] leading-[0.98] text-gradient">
              Te encontramos la música.
            </span>
          </h1>

          <p
            className="hero-in mt-5 max-w-lg text-sm leading-relaxed text-muted sm:text-[0.95rem] min-[1440px]:pr-8"
            style={delay(140)}
          >
            Un mood, un género o un verso. El modelo compara tu búsqueda con todo el catálogo
            y devuelve las diez canciones más parecidas.
          </p>

          <div className="hero-in relative z-20 mt-6 max-w-xl" style={delay(210)}>
            <div className="rounded-2xl transition-shadow duration-300 ease-out focus-within:ring-1 focus-within:ring-accent/40 focus-within:shadow-2xl focus-within:shadow-accent/20">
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
            className="hero-in mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-line/50 pt-4 text-[11px] text-muted"
            style={delay(340)}
          >
            <span className="flex items-center gap-1.5">
              <span className="h-1 w-1 rounded-full bg-accent" aria-hidden="true" />
              <span className="text-fg/80">10</span> resultados por búsqueda
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1 w-1 rounded-full bg-accent-strong" aria-hidden="true" />
              <span className="text-fg/80">3</span> relacionadas por canción
            </span>
            <span className="ml-auto hidden items-center gap-1.5 text-muted/70 sm:flex">
              Demo interactiva
              <ArrowUpRight className="h-3 w-3" />
            </span>
          </div>
        </div>

        <HeroDeck tracks={DECK} className="hidden min-[1440px]:block" />
      </div>
    </section>
  );
}
