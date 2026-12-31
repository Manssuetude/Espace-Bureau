import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { LEVEL_LABELS, MODULE_LABELS, todayInParis } from "@/app/pages/roles/labels";
import { Banner, Select, TextField } from "@/components/common";
import { type CatalogPart, type PersonDetail, type RoleSummary, useCatalog, useRoles } from "@/modules/socle/roles";

interface PersonModalProps {
  person: PersonDetail;
  onClose: () => void;
}

const toOptions = (items: { id: string; name: string }[]) => items.map(({ id, name }) => ({ value: id, label: name }));

function CommissionField({
  commissions,
  value,
  onChange,
  error,
}: {
  commissions: PersonDetail["led_commissions"];
  value: string;
  onChange: (commissionId: string) => void;
  error?: string;
}) {
  if (commissions.length === 0) {
    return <Banner tone="warning">Cette personne n'est responsable d'aucune commission active.</Banner>;
  }
  return (
    <Select
      label="Commission"
      required
      placeholder="Choisir"
      options={toOptions(commissions)}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={error}
      hint="Seulement les commissions dont elle est responsable."
    />
  );
}

function PeriodFields({
  startsOn,
  endsOn,
  onStart,
  onEnd,
  errors,
}: {
  startsOn: string;
  endsOn: string;
  onStart: (day: string) => void;
  onEnd: (day: string) => void;
  errors: { startsOn?: string; endsOn?: string };
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <TextField
        type="date"
        label="Début"
        required
        min={todayInParis()}
        value={startsOn}
        onChange={(event) => onStart(event.target.value)}
        error={errors.startsOn}
      />
      <TextField
        type="date"
        label="Fin"
        min={startsOn}
        value={endsOn}
        onChange={(event) => onEnd(event.target.value)}
        hint="Vide : sans date de fin. Ce jour est inclus."
        error={errors.endsOn}
      />
    </div>
  );
}

function RoleNotice({ role }: { role: RoleSummary }) {
  return (
    <>
      {role.is_admin && <Banner tone="warning">Un admin voit et modifie tout, y compris les rôles des autres.</Banner>}
      {role.public_title && (
        <p className="text-ui-text-muted">
          Cette personne apparaîtra sur la page Bureau de l'Espace Membre, comme « {role.public_title} ».
        </p>
      )}
    </>
  );
}

function assignmentErrors(
  role: RoleSummary | undefined,
  { commissionId, startsOn, endsOn }: { commissionId: string; startsOn: string; endsOn: string },
) {
  return {
    role: role ? undefined : "Choisis un rôle.",
    commission: role?.scope === "commission" && !commissionId ? "Choisis la commission." : undefined,
    startsOn: startsOn < todayInParis() ? "Le début ne peut pas être passé." : undefined,
    endsOn: endsOn && endsOn < startsOn ? "La fin est avant le début." : undefined,
  };
}

const toAssignment = (
  person: PersonDetail,
  role: RoleSummary | undefined,
  chosen: { commissionId: string; startsOn: string; endsOn: string },
) => ({
  user_id: person.user_id,
  role_id: role?.id,
  commission_id: role?.scope === "commission" ? chosen.commissionId : null,
  starts_on: chosen.startsOn,
  ends_on: chosen.endsOn || null,
});

/** Attribuer un rôle à cette personne. `initialRoleId` : rôle choisi depuis sa fiche. */
export function AssignRoleModal({ person, initialRoleId, onClose }: PersonModalProps & { initialRoleId: string }) {
  const roles = useRoles();
  const [roleId, setRoleId] = useState(initialRoleId);
  const [commissionId, setCommissionId] = useState("");
  const [startsOn, setStartsOn] = useState(todayInParis());
  const [endsOn, setEndsOn] = useState("");
  const [checked, setChecked] = useState(false);
  const usable = (roles.data ?? []).filter((role) => role.archived_at === null);
  const role = usable.find(({ id }) => id === roleId);
  const byCommission = role?.scope === "commission";
  const errors = assignmentErrors(role, { commissionId, startsOn, endsOn });
  return (
    <ChangeModal
      title="Attribuer un rôle"
      submitLabel="Attribuer"
      validate={() => {
        setChecked(true);
        return Object.values(errors).every((error) => error === undefined);
      }}
      change={() => ({
        method: "post",
        path: "/attributions",
        body: toAssignment(person, role, { commissionId, startsOn, endsOn }),
      })}
      onClose={onClose}
    >
      {roles.isError && <Banner tone="danger">La liste des rôles n'a pas pu être chargée.</Banner>}
      <Select
        label="Rôle"
        required
        placeholder={roles.isPending ? "Chargement…" : "Choisir"}
        options={toOptions(usable)}
        value={role ? roleId : ""}
        onChange={(event) => setRoleId(event.target.value)}
        error={checked ? errors.role : undefined}
      />
      {role && <RoleNotice role={role} />}
      {byCommission && (
        <CommissionField
          commissions={person.led_commissions}
          value={commissionId}
          onChange={setCommissionId}
          error={checked ? errors.commission : undefined}
        />
      )}
      <PeriodFields
        startsOn={startsOn}
        endsOn={endsOn}
        onStart={setStartsOn}
        onEnd={setEndsOn}
        errors={checked ? errors : {}}
      />
    </ChangeModal>
  );
}

const keyOf = (part: CatalogPart) => `${part.module}.${part.part}`;

function PartSelect({
  parts,
  loading,
  value,
  onChange,
  error,
}: {
  parts: CatalogPart[];
  loading: boolean;
  value: string;
  onChange: (key: string) => void;
  error?: string;
}) {
  return (
    <Select
      label="Droit"
      required
      placeholder={loading ? "Chargement…" : "Choisir"}
      options={parts.map((candidate) => ({
        value: keyOf(candidate),
        label: `${MODULE_LABELS[candidate.module] ?? candidate.module} · ${candidate.label}`,
      }))}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={error}
    />
  );
}

function LevelSelect({ value, onChange, error }: { value: string; onChange: (level: string) => void; error?: string }) {
  return (
    <Select
      label="Niveau"
      required
      placeholder="Choisir"
      options={(["read", "write"] as const).map((value) => ({ value, label: LEVEL_LABELS[value] }))}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={error}
    />
  );
}

const toRight = (
  person: PersonDetail,
  part: CatalogPart | undefined,
  chosen: { level: string; commissionId: string; expiresOn: string },
) => ({
  user_id: person.user_id,
  module: part?.module,
  part: part?.part,
  level: part?.kind === "special" ? "write" : chosen.level,
  commission_id: (part?.commission_scope && chosen.commissionId) || null,
  expires_on: chosen.expiresOn || null,
});

const rightErrors = (part: CatalogPart | undefined, level: string, expiresOn: string) => ({
  part: part ? undefined : "Choisis un droit.",
  level: part?.kind === "special" || level ? undefined : "Choisis un niveau.",
  expiresOn: expiresOn && expiresOn < todayInParis() ? "La date est déjà passée." : undefined,
});

export function OneOffRightModal({ person, onClose }: PersonModalProps) {
  const catalog = useCatalog();
  const today = todayInParis();
  const [partKey, setPartKey] = useState("");
  const [level, setLevel] = useState("");
  const [commissionId, setCommissionId] = useState("");
  const [expiresOn, setExpiresOn] = useState("");
  const [checked, setChecked] = useState(false);
  const parts = (catalog.data?.parts ?? []).filter((part) => !part.admin_only);
  const part = parts.find((candidate) => keyOf(candidate) === partKey);
  const special = part?.kind === "special";
  const errors = rightErrors(part, level, expiresOn);
  return (
    <ChangeModal
      title="Donner un droit ponctuel"
      description="Il s'ajoute aux droits de ses rôles. Le niveau le plus élevé l'emporte."
      submitLabel="Donner ce droit"
      validate={() => {
        setChecked(true);
        return Object.values(errors).every((error) => error === undefined);
      }}
      change={() => ({
        method: "post",
        path: "/droits-ponctuels",
        body: toRight(person, part, { level, commissionId, expiresOn }),
      })}
      onClose={onClose}
    >
      {catalog.isError && <Banner tone="danger">La liste des droits n'a pas pu être chargée.</Banner>}
      <PartSelect
        parts={parts}
        loading={catalog.isPending}
        value={partKey}
        onChange={setPartKey}
        error={checked ? errors.part : undefined}
      />
      {!special && <LevelSelect value={level} onChange={setLevel} error={checked ? errors.level : undefined} />}
      {part?.commission_scope && (
        <Select
          label="Commission"
          placeholder="Toutes les commissions"
          options={toOptions(catalog.data?.commissions ?? [])}
          value={commissionId}
          onChange={(event) => setCommissionId(event.target.value)}
        />
      )}
      <TextField
        type="date"
        label="Fin"
        min={today}
        value={expiresOn}
        onChange={(event) => setExpiresOn(event.target.value)}
        hint="Vide : jusqu'à ce qu'un admin le révoque. Ce jour est inclus."
        error={checked ? errors.expiresOn : undefined}
      />
    </ChangeModal>
  );
}

export function LinkAccountModal({ person, onClose }: PersonModalProps) {
  const [email, setEmail] = useState(person.workspace_email ?? "");
  const [checked, setChecked] = useState(false);
  const clean = email.trim().toLowerCase();
  const error = !/^[^@\s]+@manssuetude\.com$/.test(clean)
    ? "Écris une adresse @manssuetude.com."
    : clean === person.workspace_email
      ? "C'est déjà l'adresse reliée."
      : undefined;
  return (
    <ChangeModal
      title={person.workspace_email ? "Corriger l'adresse" : "Relier une adresse"}
      description={
        person.workspace_email
          ? "L'ancienne adresse ne marchera plus et les sessions ouvertes seront fermées."
          : "C'est avec cette adresse que la personne recevra ses codes de connexion."
      }
      submitLabel={person.workspace_email ? "Corriger" : "Relier"}
      validate={() => {
        setChecked(true);
        return error === undefined;
      }}
      change={() => ({ method: "put", path: `/acces/${person.user_id}/compte`, body: { workspace_email: clean } })}
      onClose={onClose}
    >
      <TextField
        type="email"
        label="Adresse Manssuétude"
        required
        autoComplete="off"
        maxLength={254}
        value={email}
        onChange={(event) => setEmail(event.target.value)}
        error={checked ? error : undefined}
      />
    </ChangeModal>
  );
}
