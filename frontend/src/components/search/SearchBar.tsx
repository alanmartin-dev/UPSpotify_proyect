import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Clock, Search } from "lucide-react";
import { VoiceButton } from "@/components/search/VoiceButton";
import { addRecentSearch, getRecentSearches } from "@/lib/recentSearches";
import { cn } from "@/lib/cn";

type SearchBarProps = {
  initialValue?: string;
  size?: "md" | "lg";
  autoFocus?: boolean;
  showRecents?: boolean;
};

export function SearchBar({
  initialValue = "",
  size = "md",
  autoFocus = false,
  showRecents = false,
}: SearchBarProps) {
  const [value, setValue] = useState(initialValue);
  const [recents, setRecents] = useState<string[]>([]);
  const navigate = useNavigate();

  useEffect(() => {
    setValue(initialValue);
  }, [initialValue]);

  useEffect(() => {
    if (showRecents) setRecents(getRecentSearches());
  }, [showRecents]);

  const submit = (raw: string) => {
    const query = raw.trim();
    if (query.length < 2) return;
    setRecents(addRecentSearch(query));
    navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <div className="w-full">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          submit(value);
        }}
        className={cn(
          "flex items-center gap-2 rounded-2xl border border-line bg-surface/80 shadow-[0_24px_70px_-40px_rgba(56,189,248,0.7)] backdrop-blur transition focus-within:border-accent/60",
          size === "lg" ? "p-2 sm:p-2.5" : "p-1.5",
        )}
      >
        <Search
          className={cn("ml-2 shrink-0 text-muted", size === "lg" ? "h-5 w-5" : "h-4 w-4")}
          aria-hidden="true"
        />
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          autoFocus={autoFocus}
          placeholder="¿Qué quieres escuchar?"
          aria-label="Buscar recomendaciones"
          className={cn(
            "min-w-0 flex-1 bg-transparent text-fg placeholder:text-muted/70 focus:outline-none",
            size === "lg" ? "py-2 text-base sm:text-lg" : "py-1.5 text-sm",
          )}
        />
        <VoiceButton
          onTranscript={(text) => {
            setValue(text);
            submit(text);
          }}
        />
        <button
          type="submit"
          aria-label="Buscar"
          className={cn(
            "grid shrink-0 cursor-pointer place-items-center rounded-xl bg-gradient-to-br from-accent to-accent-strong font-semibold text-ink transition hover:brightness-110 active:scale-95",
            size === "lg" ? "h-10 w-10 text-sm sm:w-auto sm:px-5" : "h-9 w-9 text-xs sm:w-auto sm:px-3",
          )}
        >
          <span className="hidden sm:inline">Buscar</span>
          <ArrowRight className="h-4 w-4 sm:hidden" />
        </button>
      </form>

      {showRecents && recents.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Recientes:</span>
          {recents.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => submit(item)}
              className="cursor-pointer rounded-full border border-line/70 bg-surface/60 px-2.5 py-1 transition hover:border-accent/50 hover:text-fg"
            >
              {item}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
