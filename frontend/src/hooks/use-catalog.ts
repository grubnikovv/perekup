"use client";

import { useQuery } from "@tanstack/react-query";
import { apiGet, type CityT, type MakeT, type ModelT, type RegionT } from "@/lib/api/client";

const DAY = 24 * 3600_000;

export const useMakes = () => useQuery({ queryKey: ["makes"], queryFn: () => apiGet<MakeT[]>("/catalog/makes"), staleTime: DAY });

export const useModels = (makeId?: string) =>
  useQuery({
    queryKey: ["models", makeId],
    queryFn: () => apiGet<ModelT[]>(`/catalog/makes/${makeId}/models`),
    enabled: !!makeId,
    staleTime: DAY,
  });

export const useRegions = () => useQuery({ queryKey: ["regions"], queryFn: () => apiGet<RegionT[]>("/catalog/regions"), staleTime: DAY });

export const useCities = (q: string) =>
  useQuery({
    queryKey: ["cities", q],
    queryFn: () => apiGet<CityT[]>(`/catalog/cities?q=${encodeURIComponent(q)}&limit=8`),
    enabled: q.trim().length >= 2,
    staleTime: DAY,
  });
