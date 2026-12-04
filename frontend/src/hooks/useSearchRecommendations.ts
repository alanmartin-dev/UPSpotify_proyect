import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { musicRepository } from "@/services";

export function useSearchRecommendations(query: string, genre?: string) {
  const trimmed = query.trim();
  const normalizedGenre = genre && genre !== "all" ? genre : undefined;

  return useQuery({
    queryKey: ["recommendations", trimmed.toLowerCase(), normalizedGenre ?? "all"],
    queryFn: () => musicRepository.search(trimmed, normalizedGenre),
    enabled: trimmed.length >= 2,
    staleTime: 5 * 60 * 1000,
    placeholderData: keepPreviousData,
  });
}

export function useCatalogHealth() {
  return useQuery({
    queryKey: ["catalog-health"],
    queryFn: async () => {
      if (!musicRepository.health) return null;
      return musicRepository.health();
    },
    staleTime: 10 * 60 * 1000,
    retry: 1,
  });
}
