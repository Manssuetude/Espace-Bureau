import { useMutation } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

type MailResult = "envoye" | "ecarte" | "echec";

export const MAIL_RESULTS: Record<
  MailResult,
  { tone: "success" | "warning" | "danger"; title: string; detail: string }
> = {
  envoye: { tone: "success", title: "Mail envoyé", detail: "Regarde ta boîte de réception, et les indésirables." },
  ecarte: {
    tone: "warning",
    title: "Mail écarté",
    detail: "Le domaine de ton adresse n'est pas dans EMAIL_ALLOWED_DOMAINS.",
  },
  echec: {
    tone: "danger",
    title: "Le mail n'est pas parti",
    detail: "Resend l'a refusé ou n'est pas configuré : la raison est dans les journaux de l'API.",
  },
};

/** Mail de test (EB-018) : admin seulement, 404 hors dev. */
export function useSendTestMail() {
  return useMutation({
    mutationFn: async () => (await apiClient.post<{ result: MailResult }>("/api/v1/mails/essai")).data.result,
  });
}
