import { useQuery } from "@tanstack/react-query";
import { musicRepository } from "@/services";
import type { SearchModel } from "@/services/types";

/**
 * Modelos que el backend tiene cargados (`/api/health`).
 * - `models`: `undefined` si no se sabe (datos de prueba o error): entonces no se bloquea nada.
 * - `settled`: ya se sabe (o no se puede saber); una búsqueda con embeddings espera a esto.
 */
export function useAvailableModels(): { models: SearchModel[] | undefined; settled: boolean } {
  const enabled = typeof musicRepository.availableModels === "function";
  const { data, isSuccess, isError } = useQuery({
    queryKey: ["available-models"],
    queryFn: () => musicRepository.availableModels!(),
    enabled,
    staleTime: 60 * 1000,
    retry: 1,
  });
  return { models: data, settled: !enabled || isSuccess || isError };
}
