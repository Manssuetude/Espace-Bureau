import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { canRead, canWrite } from "@/app/navigation";
import { LocationsSection } from "@/app/pages/parametres/LocationsSection";
import { SettingRow } from "@/app/pages/parametres/SettingRow";
import { WelcomeMailPreviews } from "@/app/pages/parametres/WelcomeMailPreviews";
import { type Draft, parseDraft, sameValue, showValue, toDraft } from "@/app/pages/parametres/values";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { SaveBar } from "@/app/pages/roles/SaveBar";
import { Banner, EmptyState, ErrorState, LoadingState, TabPanel, Tabs } from "@/components/common";
import { apiErrorMessage, type MyRights } from "@/modules/socle/api";
import { type Setting, type SettingsTab, useSettings } from "@/modules/socle/parametres";

type Drafts = Record<string, Draft>;

/** Un paramètre, sa saisie en cours et la valeur qu'elle donne. */
function toRow(setting: Setting, typed: Draft | undefined) {
  const draft = typed ?? toDraft(setting, setting.value);
  const parsed = parseDraft(setting, draft);
  return {
    setting,
    draft,
    error: "error" in parsed ? parsed.error : undefined,
    value: "value" in parsed ? parsed.value : setting.value,
  };
}
type Row = ReturnType<typeof toRow>;

/** Valeur en cours d'un paramètre modifiable, sauf si la saisie est refusée. */
function validValue(rows: Row[], key: string) {
  return rows.find((row) => row.setting.key === key && row.setting.can_edit && !row.error)?.value;
}

function SaveModal({
  module,
  changed,
  onClose,
  onDone,
}: {
  module: string;
  changed: Row[];
  onClose: () => void;
  onDone: () => void;
}) {
  return (
    <ChangeModal
      title="Enregistrer les paramètres"
      submitLabel="Enregistrer"
      change={() => ({
        method: "patch",
        path: `/parametres/${module}`,
        body: { values: Object.fromEntries(changed.map((row) => [row.setting.key, row.value])) },
      })}
      onClose={onClose}
      onDone={onDone}
    >
      <ul aria-label="Paramètres modifiés" className="space-y-3">
        {changed.map(({ setting, value }) => (
          <li key={setting.key} className="break-words">
            <p className="font-semibold">{setting.label}</p>
            <p className="whitespace-pre-line text-sm text-ui-text-muted">
              Avant : {showValue(setting, setting.value)}
            </p>
            <p className="whitespace-pre-line text-sm">Après : {showValue(setting, value)}</p>
          </li>
        ))}
      </ul>
    </ChangeModal>
  );
}

function SettingsForm({
  tab,
  drafts,
  setDrafts,
}: {
  tab: SettingsTab;
  drafts: Drafts;
  setDrafts: (drafts: Drafts) => void;
}) {
  const [saving, setSaving] = useState(false);
  const rows = tab.settings.map((setting) => toRow(setting, drafts[setting.key]));
  const invalid = rows.some((row) => row.setting.can_edit && row.error);
  const changed = rows.filter((row) => row.setting.can_edit && (row.error || !sameValue(row.value, row.setting.value)));
  const set = (setting: Setting, draft: Draft) => setDrafts({ ...drafts, [setting.key]: draft });

  if (rows.length === 0) {
    return (
      <EmptyState title="Aucun paramètre pour l'instant" description="Ils arriveront avec les prochains modules." />
    );
  }
  return (
    <>
      {rows.every((row) => !row.setting.can_edit) && (
        <Banner tone="info" className="mt-4">
          Tu peux lire ces paramètres, pas les modifier.
        </Banner>
      )}
      <ul className="divide-y divide-ui-border">
        {rows.map(({ setting, draft, error }) => (
          <SettingRow
            key={setting.key}
            setting={setting}
            draft={draft}
            error={error}
            onChange={(next) => set(setting, next)}
          />
        ))}
      </ul>
      {tab.module === "integration" && <WelcomeMailPreviews valueOf={(key) => validValue(rows, key)} />}
      {changed.length > 0 && (
        <SaveBar disabled={invalid} onCancel={() => setDrafts({})} onSave={() => setSaving(true)}>
          {invalid
            ? "Corrige les valeurs refusées pour enregistrer"
            : changed.length === 1
              ? "1 paramètre modifié, pas encore enregistré"
              : `${changed.length} paramètres modifiés, pas encore enregistrés`}
        </SaveBar>
      )}
      {saving && (
        <SaveModal
          module={tab.module}
          changed={changed}
          onClose={() => setSaving(false)}
          onDone={() => setDrafts({})}
        />
      )}
    </>
  );
}

/**
 * Paramètres par module (EB-015). Tout vient du registre de l'API : un nouveau paramètre apparaît
 * sans rien ajouter ici. Un onglet est montré dès que la personne lit un de ses paramètres.
 */
export function ParametresPage({ rights }: { rights: MyRights }) {
  const [params, setParams] = useSearchParams();
  // Par onglet : changer d'onglet ne perd pas une saisie en cours.
  const [drafts, setDrafts] = useState<Record<string, Drafts>>({});
  const { data, isPending, isError, error, refetch } = useSettings();

  if (isPending) return <LoadingState />;
  if (isError && !data) {
    return (
      <ErrorState
        description={apiErrorMessage(error, "Les paramètres n'ont pas pu être chargés.")}
        onRetry={() => void refetch()}
      />
    );
  }
  const tab =
    data.find((item) => item.module === params.get("onglet")) ??
    data.find((item) => item.settings.length > 0) ??
    data[0];

  return (
    <section>
      <h1 className="mb-1 text-2xl font-semibold">Paramètres</h1>
      <p className="mb-4 text-sm text-ui-text-muted">
        Chaque changement est gardé au journal, avec ton nom et la raison.
      </p>
      {tab ? (
        <>
          <Tabs
            id="parametres"
            label="Paramètres par module"
            tabs={data.map((item) => ({ value: item.module, label: item.label }))}
            value={tab.module}
            onChange={(value) => setParams({ onglet: value }, { replace: true })}
          />
          <TabPanel id="parametres" value={tab.module}>
            <SettingsForm
              key={tab.module}
              tab={tab}
              drafts={drafts[tab.module] ?? {}}
              setDrafts={(next) => setDrafts((current) => ({ ...current, [tab.module]: next }))}
            />
            {tab.module === "seances" && canRead(rights, "seances", ["seances"]) && (
              <LocationsSection canEdit={canWrite(rights, "seances", "seances")} />
            )}
          </TabPanel>
        </>
      ) : (
        <EmptyState title="Aucun paramètre à afficher" />
      )}
    </section>
  );
}
