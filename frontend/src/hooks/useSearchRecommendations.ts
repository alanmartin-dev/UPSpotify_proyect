import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { musicRepository } from "@/services";

export function useSearchRecommendations(query: string) {
  const trimmed = query.trim();

  return useQuery({
    queryKey: ["recommendations", trimmed.toLowerCase()],
    queryFn: () => musicRepository.search(trimmed),
    enabled: trimmed.length >= 2,
    staleTime: 5 * 60 * 1000,
    placeholderData: keepPreviousData,
  });
}
