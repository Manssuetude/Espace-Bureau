import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiErrorCode, fetchMyRights, loginWithCode, logout, requestLoginCode } from "@/modules/socle/api";

export const MY_RIGHTS_KEY = ["me", "droits"] as const;

/** Droits de la personne connectée. 401 ou 403 : pas de session, ou accès retiré. */
export function useMyRights() {
  return useQuery({
    queryKey: MY_RIGHTS_KEY,
    queryFn: fetchMyRights,
    retry: (failureCount, error) => {
      const code = apiErrorCode(error);
      return code === null && failureCount < 2;
    },
  });
}

export function useRequestLoginCode() {
  return useMutation({ mutationFn: (email: string) => requestLoginCode(email) });
}

export function useLoginWithCode() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ email, code }: { email: string; code: string }) => loginWithCode(email, code),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: MY_RIGHTS_KEY }),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: logout,
    onSettled: () => queryClient.removeQueries({ queryKey: MY_RIGHTS_KEY }),
  });
}
