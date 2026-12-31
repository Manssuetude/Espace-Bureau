import { useState } from "react";

import { DATE_FIELDS, toParisInput } from "@/app/pages/seances/awardLabels";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatDay } from "@/app/pages/roles/labels";
import { Banner, Checkbox, Select, TextArea, TextField } from "@/components/common";
import type { AwardCategory, AwardDates, AwardDetail, Awards } from "@/modules/seances/awards";

/** Fenêtres des Awards (EB-036). */

export function CalendarModal({ awards, onClose }: { awards: Awards; onClose: () => void }) {
  const [sessionId, setSessionId] = useState(awards.ceremony_session_id ?? "");
  const [dates, setDates] = useState<Record<keyof AwardDates, string>>({
    teasing_start_at: toParisInput(awards.teasing_start_at),
    nomination_start_at: toParisInput(awards.nomination_start_at),
    nomination_end_at: toParisInput(awards.nomination_end_at),
    vote_start_at: toParisInput(awards.vote_start_at),
    vote_end_at: toParisInput(awards.vote_end_at),
  });
  return (
    <ChangeModal
      title={`Calendrier des Awards ${awards.edition_year}`}
      description="Les dates font changer de phase, dans l'Espace Membre aussi. Heure de Paris."
      submitLabel="Enregistrer"
      change={() => ({
        method: "put",
        path: "/awards/calendrier",
        body: {
          ceremony_session_id: sessionId || null,
          ...Object.fromEntries(DATE_FIELDS.map(({ name }) => [name, dates[name] || null])),
        },
      })}
      onClose={onClose}
    >
      {DATE_FIELDS.map(({ name, label, hint }) => (
        <TextField
          key={name}
          label={label}
          hint={hint}
          type="datetime-local"
          value={dates[name]}
          onChange={(event) => setDates({ ...dates, [name]: event.target.value })}
        />
      ))}
      <Select
        label="Séance de la cérémonie"
        placeholder="Aucune pour l'instant"
        value={sessionId}
        onChange={(event) => setSessionId(event.target.value)}
        options={awards.sessions.map(({ id, title, date }) => ({ value: id, label: `${title} (${formatDay(date)})` }))}
      />
      <Banner tone="info">Aucun mail ne part : les mails aux membres sont suspendus pour l'instant.</Banner>
    </ChangeModal>
  );
}

export function EditionModal({ awards, onClose }: { awards: Awards; onClose: () => void }) {
  const [year, setYear] = useState(String(awards.edition_year + 1));
  const [kept, setKept] = useState(() => awards.categories.map(({ id }) => id));
  const [submitted, setSubmitted] = useState(false);
  const valid = Number.isInteger(Number(year)) && Number(year) > awards.edition_year;
  return (
    <ChangeModal
      title="Ouvrir une nouvelle édition"
      description={`L'édition ${awards.edition_year} et son palmarès sont gardés, en lecture seule. C'est définitif.`}
      submitLabel="Ouvrir l'édition"
      validate={() => {
        setSubmitted(true);
        return valid;
      }}
      change={() => ({
        method: "post",
        path: "/awards/editions",
        body: { edition_year: Number(year), category_ids: kept },
      })}
      onClose={onClose}
    >
      <TextField
        label="Année"
        type="number"
        required
        min={awards.edition_year + 1}
        value={year}
        onChange={(event) => setYear(event.target.value)}
        error={submitted && !valid ? `Indique une année après ${awards.edition_year}.` : undefined}
      />
      {awards.categories.length > 0 && (
        <fieldset>
          <legend className="mb-2 text-sm font-semibold">Prix à reprendre</legend>
          {awards.categories.map(({ id, name }) => (
            <Checkbox
              key={id}
              label={name}
              checked={kept.includes(id)}
              onChange={(event) => setKept(event.target.checked ? [...kept, id] : kept.filter((item) => item !== id))}
            />
          ))}
        </fieldset>
      )}
      <Banner tone="info">
        Chaque prix repris est recréé, sans proposition ni finaliste. Un prix ne se supprime pas : ne garde que les
        bons.
      </Banner>
    </ChangeModal>
  );
}

export function CategoryModal({ category, onClose }: { category?: AwardCategory; onClose: () => void }) {
  const [name, setName] = useState(category?.name ?? "");
  const [icon, setIcon] = useState(category?.icon ?? "");
  const [description, setDescription] = useState(category?.description ?? "");
  const [target, setTarget] = useState<AwardCategory["target_type"]>("member");
  const [submitted, setSubmitted] = useState(false);
  const body = { name: name.trim(), icon: icon.trim(), description: description.trim() };
  return (
    <ChangeModal
      title={category ? "Modifier le prix" : "Nouveau prix"}
      description={category ? undefined : "Un prix ne peut pas être supprimé ensuite."}
      submitLabel={category ? "Enregistrer" : "Créer le prix"}
      reasonField={category ? undefined : false}
      validate={() => {
        setSubmitted(true);
        return body.name !== "";
      }}
      change={() =>
        category
          ? { method: "patch", path: `/awards/prix/${category.id}`, body }
          : { method: "post", path: "/awards/prix", body: { ...body, target_type: target } }
      }
      onClose={onClose}
    >
      <TextField
        label="Nom du prix"
        required
        maxLength={255}
        value={name}
        onChange={(event) => setName(event.target.value)}
        error={submitted && !body.name ? "Indique le nom du prix." : undefined}
      />
      <TextField label="Emoji" maxLength={10} value={icon} onChange={(event) => setIcon(event.target.value)} />
      <TextArea
        label="Description"
        rows={3}
        maxLength={2000}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      {!category && (
        <Select
          label="Pour"
          hint="Pour une commission, toutes les commissions actives sont finalistes d'office."
          value={target}
          onChange={(event) => setTarget(event.target.value === "commission" ? "commission" : "member")}
          options={[
            { value: "member", label: "Un membre" },
            { value: "commission", label: "Une commission" },
          ]}
        />
      )}
    </ChangeModal>
  );
}

export function FinalistsModal({ category, onClose }: { category: AwardDetail; onClose: () => void }) {
  // Proposition : les trois plus cités, comme dans l'Espace Membre.
  const [chosen, setChosen] = useState<string[]>(() => {
    const kept = category.nominees.filter((item) => item.is_finalist);
    return (kept.length > 0 ? kept : category.nominees.slice(0, 3)).map((item) => item.user_id);
  });
  const [submitted, setSubmitted] = useState(false);
  return (
    <ChangeModal
      title="Choisir les finalistes"
      description="Un finaliste enregistré ne peut plus être retiré. Tu peux en ajouter jusqu'au premier vote."
      submitLabel="Enregistrer les finalistes"
      validate={() => {
        setSubmitted(true);
        return chosen.length > 0;
      }}
      change={() => ({ method: "post", path: `/awards/prix/${category.id}/finalistes`, body: { user_ids: chosen } })}
      onClose={onClose}
    >
      <fieldset>
        <legend className="mb-2 text-sm font-semibold">Personnes proposées</legend>
        {category.nominees.map((item) => (
          <Checkbox
            key={item.user_id}
            label={`${item.name} (${item.count})`}
            checked={chosen.includes(item.user_id)}
            disabled={item.is_finalist}
            onChange={(event) =>
              setChosen(event.target.checked ? [...chosen, item.user_id] : chosen.filter((id) => id !== item.user_id))
            }
          />
        ))}
        {submitted && chosen.length === 0 && (
          <p role="alert" className="mt-2 text-sm text-ui-danger">
            Choisis au moins une personne.
          </p>
        )}
      </fieldset>
    </ChangeModal>
  );
}

export type SimpleAction = "close" | "reopen" | "reveals" | "publish";

const SIMPLE: Record<SimpleAction, { title: string; description: string; submit: string; path: string }> = {
  close: {
    title: "Clore les nominations",
    description: "Pour tous les prix, tout de suite. Tu pourras ensuite choisir les finalistes.",
    submit: "Clore",
    path: "/awards/nominations/cloture",
  },
  reopen: {
    title: "Rouvrir les nominations",
    description: "Pour les prix qui n'ont pas encore de finalistes.",
    submit: "Rouvrir",
    path: "/awards/nominations/reouverture",
  },
  reveals: {
    title: "Répartir les révélations",
    description: "Les prix se dévoilent un par un, à intervalle égal, entre l'annonce et le début des nominations.",
    submit: "Répartir",
    path: "/awards/revelations",
  },
  publish: {
    title: "Publier les résultats",
    description:
      "Les membres voient les lauréats tout de suite, et chaque prix s'ajoute à leur profil. C'est définitif.",
    submit: "Publier",
    path: "/awards/publication",
  },
};

export function SimpleActionModal({ action, onClose }: { action: SimpleAction; onClose: () => void }) {
  const { title, description, submit, path } = SIMPLE[action];
  return (
    <ChangeModal
      title={title}
      description={description}
      submitLabel={submit}
      reasonField={action === "publish" ? false : undefined}
      change={() => ({ method: "post", path })}
      onClose={onClose}
    />
  );
}
