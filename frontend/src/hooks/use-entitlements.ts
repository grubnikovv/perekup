"use client";

import { useQuery } from "@tanstack/react-query";
import { apiGet, type Entitlements, type Plan } from "@/lib/api/client";

export const ENTITLEMENTS_KEY = ["entitlements"] as const;

export function useEntitlements() {
  return useQuery({ queryKey: ENTITLEMENTS_KEY, queryFn: () => apiGet<Entitlements>("/subscriptions/me") });
}

export function usePlans() {
  return useQuery({ queryKey: ["plans"], queryFn: () => apiGet<Plan[]>("/plans"), staleTime: 5 * 60_000 });
}

export function hasFeature(ent: Entitlements | undefined, feature: string): boolean {
  return Boolean(ent?.plan.features?.[feature]);
}
