"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, type User } from "@/lib/api/client";

export const ME_KEY = ["me"] as const;

export function useMe() {
  return useQuery<User, ApiError>({
    queryKey: ME_KEY,
    queryFn: () => apiGet<User>("/users/me"),
    retry: false,
  });
}

export function useSetMe() {
  const qc = useQueryClient();
  return (user: User | undefined) => qc.setQueryData(ME_KEY, user);
}
