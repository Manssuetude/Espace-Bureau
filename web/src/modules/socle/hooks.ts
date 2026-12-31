import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  apiErrorCode,
  fetchMyNotifications,
  fetchMyRights,
  loginWithCode,
  logout,
  markAllNotificationsRead,
  markNotificationRead,
  requestLoginCode,
} from "@/modules/socle/api";
import { disablePush } from "@/pwa/push";

export const MY_RIGHTS_KEY = ["me", "droits"] as const;
const NOTIFICATIONS_KEY = ["me", "notifications"] as const;

/**
 * Droits de la personne connectée. 401 ou 403 : pas de session, ou accès retiré. Relus chaque minute,
 * seulement quand l'onglet est visible (EB-009) : un rôle donné ou retiré change le menu sans recharger.
 */
export function useMyRights() {
  return useQuery({
    queryKey: MY_RIGHTS_KEY,
    queryFn: fetchMyRights,
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
    retry: (failureCount, error) => {
      const code = apiErrorCode(error);
      return code === null && failureCount < 2;
    },
  });
}

/** Cloche : relue au retour sur l'onglet, au plus une fois par minute. */
export function useMyNotifications() {
  return useQuery({ queryKey: NOTIFICATIONS_KEY, queryFn: fetchMyNotifications, staleTime: 60_000 });
}

function useNotificationChange(mutationFn: (value: string) => Promise<void>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_KEY }),
  });
}

export const useMarkNotificationRead = () => useNotificationChange(markNotificationRead);
export const useMarkAllNotificationsRead = () => useNotificationChange(markAllNotificationsRead);

export function useRequestLoginCode() {
  return useMutation({ mutationFn: (email: string) => requestLoginCode(email) });
}

export function useLoginWithCode() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ email, code }: { email: string; code: string }) => loginWithCode(email, code),
    // Rien de la session précédente ne reste en mémoire (droits, notifications, recherches).
    onSuccess: () => queryClient.removeQueries(),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    // L'appareil d'abord, tant que la session existe : la personne suivante ne reçoit rien (EB-016).
    mutationFn: async () => {
      await disablePush().catch(() => undefined);
      await logout();
    },
    onSettled: () => queryClient.removeQueries(),
  });
}
