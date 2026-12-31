import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { Button, ErrorState, LoadingState, TextArea, TextField } from "@/components/common";
import {
  type CommissionDetail,
  type CommissionShowcase,
  type ShowcaseMedia,
  useCommissionShowcase,
} from "@/modules/seances/commissions";
import { apiErrorMessage } from "@/modules/socle/api";

const HEADING = "mb-2 mt-6 text-lg font-semibold";
const MAX_MEDIA = 20;
const DRIVE_LINK = /^https:\/\/(drive|docs)\.google\.com\//;

const mediaError = ({ title, url }: ShowcaseMedia) => ({
  title: title.trim() ? undefined : "Le titre est obligatoire.",
  url: DRIVE_LINK.test(url.trim()) ? undefined : "Colle un lien Google Drive (https://drive.google.com/…).",
});

function MediaFields({
  media,
  onChange,
  checked,
}: {
  media: ShowcaseMedia[];
  onChange: (media: ShowcaseMedia[]) => void;
  checked: boolean;
}) {
  const set = (index: number, change: Partial<ShowcaseMedia>) =>
    onChange(media.map((item, at) => (at === index ? { ...item, ...change } : item)));
  return (
    <>
      <p className="text-sm text-ui-text-muted">
        Médias : des liens Google Drive. Vérifie que le partage du fichier permet aux membres de l'ouvrir.
      </p>
      {media.map((item, index) => {
        const error: Partial<ShowcaseMedia> = checked ? mediaError(item) : {};
        return (
          <fieldset key={index} className="space-y-3 rounded-ui border border-ui-border p-3">
            <legend className="px-1 text-sm font-semibold">Média {index + 1}</legend>
            <TextField
              label="Titre"
              aria-label={`Titre du média ${index + 1}`}
              required
              maxLength={100}
              value={item.title}
              onChange={(event) => set(index, { title: event.target.value })}
              error={error.title}
            />
            <TextField
              type="url"
              label="Lien Drive"
              aria-label={`Lien du média ${index + 1}`}
              required
              maxLength={500}
              value={item.url}
              onChange={(event) => set(index, { url: event.target.value })}
              error={error.url}
            />
            <Button variant="ghost" size="sm" onClick={() => onChange(media.filter((_, at) => at !== index))}>
              Retirer le média {index + 1}
            </Button>
          </fieldset>
        );
      })}
      {media.length < MAX_MEDIA && (
        <Button variant="secondary" onClick={() => onChange([...media, { title: "", url: "" }])}>
          Ajouter un média
        </Button>
      )}
    </>
  );
}

function ShowcaseModal({
  commission,
  showcase,
  onClose,
}: {
  commission: CommissionDetail;
  showcase: CommissionShowcase;
  onClose: () => void;
}) {
  const [description, setDescription] = useState(showcase.description ?? "");
  const [activities, setActivities] = useState(showcase.activities ?? "");
  const [media, setMedia] = useState(showcase.media);
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title="Modifier la vitrine"
      description="Vue par tous les membres dans l'Espace Membre."
      submitLabel="Enregistrer"
      validate={() => {
        setChecked(true);
        return description.trim() !== "" && media.map(mediaError).every(({ title, url }) => !title && !url);
      }}
      change={() => ({
        method: "put",
        path: `/commissions/${commission.id}/vitrine`,
        body: { description, activities, media },
      })}
      onClose={onClose}
    >
      <TextArea
        label="Présentation"
        required
        rows={4}
        maxLength={5000}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        error={checked && !description.trim() ? "La présentation est obligatoire." : undefined}
      />
      <TextArea
        label="Ce qu'elle fait"
        rows={4}
        maxLength={5000}
        value={activities}
        onChange={(event) => setActivities(event.target.value)}
      />
      <MediaFields media={media} onChange={setMedia} checked={checked} />
    </ChangeModal>
  );
}

/** Page vitrine de la commission, réglée par son responsable ou par l'admin (EB-024). */
export function ShowcaseTab({ commission }: { commission: CommissionDetail }) {
  const { data, isPending, isError, error, refetch } = useCommissionShowcase(commission.id);
  const [editing, setEditing] = useState(false);
  if (isPending) return <LoadingState />;
  if (isError) {
    return (
      <ErrorState
        description={apiErrorMessage(error, "La vitrine n'a pas pu être chargée.")}
        onRetry={() => void refetch()}
      />
    );
  }
  return (
    <>
      <h2 className={HEADING}>Présentation</h2>
      <p className="whitespace-pre-line break-words">{data.description?.trim() || "Aucune présentation."}</p>
      <h2 className={HEADING}>Ce qu'elle fait</h2>
      <p className="whitespace-pre-line break-words">{data.activities ?? "Rien d'indiqué."}</p>
      <h2 className={HEADING}>Médias</h2>
      {data.media.length === 0 ? (
        <p>Aucun média.</p>
      ) : (
        <ul aria-label="Médias" className="space-y-1">
          {data.media.map((item, index) => (
            <li key={index}>
              <a href={item.url} target="_blank" rel="noreferrer" className="break-words">
                {item.title}
              </a>
            </li>
          ))}
        </ul>
      )}
      {commission.permissions.manage_team && !commission.is_archived && (
        <Button className="mt-6" onClick={() => setEditing(true)}>
          Modifier la vitrine
        </Button>
      )}
      {editing && <ShowcaseModal commission={commission} showcase={data} onClose={() => setEditing(false)} />}
    </>
  );
}
