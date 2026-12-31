import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { todayInParis } from "@/app/pages/roles/labels";
import { Banner, Checkbox, TextField } from "@/components/common";
import type { Theme } from "@/modules/seances/themes";

const DEFAULT_DAYS = 14;
const MAX_DAYS = 90;
const MAX_THEMES = 20;

const inDays = (days: number) => {
  const day = new Date(`${todayInParis()}T12:00:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
};

export function OpenWindowModal({ onClose }: { onClose: () => void }) {
  const [endsOn, setEndsOn] = useState(inDays(DEFAULT_DAYS));
  const [checked, setChecked] = useState(false);
  const valid = endsOn >= todayInParis() && endsOn <= inDays(MAX_DAYS);
  return (
    <ChangeModal
      title="Ouvrir les propositions"
      description="Chaque membre peut proposer deux thèmes, dès maintenant."
      submitLabel="Ouvrir les propositions"
      reasonField={false}
      validate={() => {
        setChecked(true);
        return valid;
      }}
      change={() => ({ method: "post", path: "/themes/periode", body: { ends_on: endsOn } })}
      onClose={onClose}
    >
      <Banner tone="info">Aucun mail n'est envoyé : préviens les membres si besoin.</Banner>
      <TextField
        type="date"
        label="Dernier jour pour proposer"
        required
        min={todayInParis()}
        max={inDays(MAX_DAYS)}
        value={endsOn}
        onChange={(event) => setEndsOn(event.target.value)}
        error={checked && !valid ? `Choisis un jour entre aujourd'hui et dans ${MAX_DAYS} jours.` : undefined}
      />
    </ChangeModal>
  );
}

export function CloseWindowModal({ onClose }: { onClose: () => void }) {
  return (
    <ChangeModal
      title="Fermer les propositions"
      description="Les membres ne pourront plus proposer de thème. Ceux déjà proposés restent."
      submitLabel="Fermer les propositions"
      danger
      change={() => ({ method: "post", path: "/themes/periode/cloture" })}
      onClose={onClose}
    />
  );
}

export type Decision = "approved" | "rejected";

export function DecisionModal({ theme, decision, onClose }: { theme: Theme; decision: Decision; onClose: () => void }) {
  const rejected = decision === "rejected";
  const label = rejected ? "Écarter le thème" : "Accepter le thème";
  return (
    <ChangeModal
      title={label}
      description={`« ${theme.title} »${rejected ? "" : " pourra être soumis au vote et choisi pour une séance."}`}
      submitLabel={label}
      danger={rejected}
      reasonField={
        rejected && { hint: "Gardée avec le thème. La personne qui l'a proposé peut la lire : reste bienveillant." }
      }
      change={() => ({ method: "post", path: `/themes/${theme.id}/decision`, body: { decision } })}
      onClose={onClose}
    />
  );
}

const same = (a: Theme, b: Theme) => a.id !== b.id && a.title.toLowerCase() === b.title.toLowerCase();

export function StartVoteModal({
  themes,
  windowOpen,
  onClose,
}: {
  /** Thèmes acceptés. */
  themes: Theme[];
  windowOpen: boolean;
  onClose: () => void;
}) {
  const [chosen, setChosen] = useState<string[]>([]);
  const [checked, setChecked] = useState(false);
  const picked = themes.filter((theme) => chosen.includes(theme.id));
  const error =
    ((picked.length < 2 || picked.length > MAX_THEMES) && `Choisis de 2 à ${MAX_THEMES} thèmes.`) ||
    (picked.some((theme) => picked.some((other) => same(theme, other))) &&
      "Deux thèmes choisis ont le même titre : n'en garde qu'un.");
  return (
    <ChangeModal
      title="Lancer le vote"
      description="Le vote s'ouvre tout de suite pour tous les membres, pour une semaine. Il est anonyme, et chacun peut choisir plusieurs thèmes."
      submitLabel="Lancer le vote"
      reasonField={false}
      validate={() => {
        setChecked(true);
        return !error;
      }}
      change={() => ({ method: "post", path: "/themes/vote", body: { theme_ids: picked.map((theme) => theme.id) } })}
      onClose={onClose}
    >
      <Banner tone="info">
        {windowOpen && "Les propositions seront fermées. "}
        Aucun mail n'est envoyé : préviens les membres si besoin.
      </Banner>
      <fieldset>
        <legend className="mb-2 text-sm font-semibold">Thèmes soumis au vote</legend>
        {themes.map((theme) => (
          <Checkbox
            key={theme.id}
            label={
              theme.session_count > 0
                ? `${theme.title} (déjà ${theme.session_count} séance${theme.session_count > 1 ? "s" : ""})`
                : theme.title
            }
            checked={chosen.includes(theme.id)}
            onChange={(event) =>
              setChosen(event.target.checked ? [...chosen, theme.id] : chosen.filter((id) => id !== theme.id))
            }
          />
        ))}
      </fieldset>
      {checked && error && <Banner tone="danger">{error}</Banner>}
    </ChangeModal>
  );
}
