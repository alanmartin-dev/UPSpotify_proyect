import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { musicRepository } from "@/services";

export function useSearchRecommendations(query: string, genre?: string) {
  const trimmed = query.trim();

  return useQuery({
    queryKey: ["recommendations", trimmed.toLowerCase(), genre ?? "auto"],
    queryFn: () => musicRepository.search(trimmed, genre),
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
