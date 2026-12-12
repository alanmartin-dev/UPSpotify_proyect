import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Clock, Search } from "lucide-react";
import { VoiceButton } from "@/components/search/VoiceButton";
import { Button } from "@/components/ui/Button";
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
          "relative z-20 flex items-center gap-1.5 rounded-2xl border border-line/70 bg-gradient-to-b from-surface/80 to-ink/70 shadow-2xl shadow-ink/50 ring-1 ring-inset ring-white/[0.03] backdrop-blur-xl transition duration-200 focus-within:border-accent/55 focus-within:shadow-accent/10 sm:gap-2",
          size === "lg" ? "p-1.5 sm:p-2.5" : "p-1.5",
        )}
      >
        <Search
          className={cn(
            "ml-1.5 shrink-0 text-muted sm:ml-2",
            size === "lg" ? "h-4 w-4 sm:h-5 sm:w-5" : "h-4 w-4",
          )}
          aria-hidden="true"
        />
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          autoFocus={autoFocus}
          placeholder="¿Qué quieres escuchar?"
          aria-label="Buscar recomendaciones"
          className={cn(
            "min-w-0 flex-1 bg-transparent text-fg placeholder:text-muted/60 focus:outline-none",
            size === "lg" ? "py-2 text-[0.95rem] sm:text-lg" : "py-1.5 text-sm",
          )}
        />
        <VoiceButton
          onInterim={setValue}
          onTranscript={(text) => {
            setValue(text);
            submit(text);
          }}
        />
        <Button
          type="submit"
          size={size === "lg" ? "lg" : "md"}
          aria-label="Buscar"
          className={cn(
            "shrink-0 px-0",
            size === "lg" ? "w-9 sm:w-auto sm:px-5" : "w-9 sm:w-auto sm:px-3",
          )}
        >
          <span className="hidden sm:inline">Buscar</span>
          <ArrowRight className="h-4 w-4 sm:hidden" />
        </Button>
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
