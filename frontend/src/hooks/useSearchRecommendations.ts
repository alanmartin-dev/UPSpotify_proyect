import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { musicRepository } from "@/services";
import type { SearchModel } from "@/services/types";

export function useSearchRecommendations(query: string, genre?: string, model?: SearchModel) {
  const trimmed = query.trim();

  return useQuery({
    queryKey: ["recommendations", trimmed.toLowerCase(), genre ?? "auto", model ?? "default"],
    queryFn: () => musicRepository.search(trimmed, genre, model),
    enabled: trimmed.length >= 2,
    staleTime: 5 * 60 * 1000,
    placeholderData: keepPreviousData,
  });
}
