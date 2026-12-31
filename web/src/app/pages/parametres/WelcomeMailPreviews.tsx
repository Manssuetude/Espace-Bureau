import { useMutation } from "@tanstack/react-query";

import { Banner, Button, Modal } from "@/components/common";
import { apiClient } from "@/lib/apiClient";
import { apiErrorMessage } from "@/modules/socle/api";
import type { SettingValue } from "@/modules/socle/parametres";

const MAILS = [
  { key: "mail_validation", label: "Aperçu du mail de validation" },
  { key: "mail_premiers_pas", label: "Aperçu du mail des premiers pas" },
];

/** Aperçu des mails d'accueil (EB-041), avec la saisie en cours, même pas encore enregistrée. */
export function WelcomeMailPreviews({ valueOf }: { valueOf: (key: string) => SettingValue | undefined }) {
  const preview = useMutation({
    mutationFn: async (body: Record<string, SettingValue | undefined>) =>
      (await apiClient.post<{ subject: string; html: string }>("/api/v1/mails-accueil/apercu", body)).data,
  });
  const mails = MAILS.map(({ key, label }) => ({
    label,
    body: { subject: valueOf(`${key}_objet`), body: valueOf(`${key}_texte`), documents: valueOf(`${key}_documents`) },
  })).filter(({ body }) => Object.values(body).every((value) => value !== undefined));

  return (
    <div className="space-y-3 py-5">
      <div className="flex flex-wrap gap-2">
        {mails.map(({ label, body }) => (
          <Button key={label} variant="secondary" loading={preview.isPending} onClick={() => preview.mutate(body)}>
            {label}
          </Button>
        ))}
      </div>
      {preview.isError && (
        <Banner tone="danger">{apiErrorMessage(preview.error, "L'aperçu n'a pas pu être affiché.")}</Banner>
      )}
      <Modal
        open={preview.isSuccess}
        onClose={() => preview.reset()}
        title={`Objet : ${preview.data?.subject ?? ""}`}
        description="Exemple avec un prénom fictif. Rien n'est envoyé."
        size="lg"
      >
        {/* sandbox vide : ni script, ni lien suivi, ni accès à la page. */}
        <iframe title="Aperçu du mail" sandbox="" srcDoc={preview.data?.html} className="h-[60vh] w-full border-0" />
      </Modal>
    </div>
  );
}
