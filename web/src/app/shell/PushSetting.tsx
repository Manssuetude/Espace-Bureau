import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { disablePush, enablePush, type PushState, readPushState } from "@/pwa/push";

const TEXTS: Record<PushState, string> = {
  on: "Notifications activées sur cet appareil.",
  off: "Reçois les rappels sur cet appareil, même quand l'app est fermée.",
  denied:
    "Notifications bloquées. Autorise-les pour l'Espace Bureau dans les réglages de ton appareil ou du navigateur.",
  install_ios:
    "Sur iPhone et iPad, installe d'abord l'app : bouton Partager, puis « Sur l'écran d'accueil ». Ouvre-la depuis son icône et reviens ici.",
  unavailable: "Ce navigateur ne reçoit pas les notifications.",
};

/** Bas de la cloche (EB-016) : l'autorisation n'est demandée qu'au clic, jamais à l'ouverture. */
export function PushSetting({ userId }: { userId: string }) {
  const queryClient = useQueryClient();
  const queryKey = ["notifications-appareil", userId];
  const state = useQuery({ queryKey, queryFn: () => readPushState(userId), networkMode: "always", staleTime: 0 });
  const change = useMutation({
    mutationFn: (enable: boolean) => (enable ? enablePush(userId) : disablePush()),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });
  if (!state.data) return null;
  const isOn = state.data === "on";

  return (
    <div className="space-y-2 border-t border-ui-border px-4 py-3 text-sm">
      <p className="text-ui-text-label">{TEXTS[state.data]}</p>
      {change.isError && (
        <p role="alert" className="text-ui-danger">
          {apiErrorMessage(change.error, "Le réglage n'a pas abouti. Vérifie ta connexion et réessaie.")}
        </p>
      )}
      {(isOn || state.data === "off") && (
        <Button
          size="sm"
          variant={isOn ? "secondary" : "primary"}
          loading={change.isPending}
          onClick={() => change.mutate(!isOn)}
        >
          {isOn ? "Désactiver" : "Activer les notifications"}
        </Button>
      )}
    </div>
  );
}
