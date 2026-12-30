import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { LEVEL_LABELS, MODULE_LABELS, todayInParis } from "@/app/pages/roles/labels";
import { Banner, Select, TextField } from "@/components/common";
import { type PersonDetail, useCatalog, useRoles } from "@/modules/socle/roles";

interface PersonModalProps {
  person: PersonDetail;
  onClose: () => void;
}

const toOptions = (items: { id: string; name: string }[]) => items.map(({ id, name }) => ({ value: id, label: name }));

/** Attribuer un rôle à cette personne. `initialRoleId` : rôle choisi depuis sa fiche. */
export function AssignRoleModal({ person, initialRoleId, onClose }: PersonModalProps & { initialRoleId: string }) {
  const roles = useRoles();
  const today = todayInParis();
  const [roleId, setRoleId] = useState(initialRoleId);
  const [commissionId, setCommissionId] = useState("");
  const [startsOn, setStartsOn] = useState(today);
  const [endsOn, setEndsOn] = useState("");
  const [checked, setChecked] = useState(false);
  const usable = (roles.data ?? []).filter((role) => role.archived_at === null);
  const role = usable.find(({ id }) => id === roleId);
  const byCommission = role?.scope === "commission";
  const errors = {
    role: role ? undefined : "Choisis un rôle.",
    commission: byCommission && !commissionId ? "Choisis la commission." : undefined,
    startsOn: startsOn < today ? "Le début ne peut pas être passé." : undefined,
    endsOn: endsOn && endsOn < startsOn ? "La fin est avant le début." : undefined,
  };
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
        body: {
          user_id: person.user_id,
          role_id: roleId,
          commission_id: byCommission ? commissionId : null,
          starts_on: startsOn,
          ends_on: endsOn || null,
        },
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
      {role?.is_admin && <Banner tone="warning">Un admin voit et modifie tout, y compris les rôles des autres.</Banner>}
      {role?.public_title && (
        <p className="text-ui-text-muted">
          Cette personne apparaîtra sur la page Bureau de l'Espace Membre, comme « {role.public_title} ».
        </p>
      )}
      {byCommission &&
        (person.led_commissions.length === 0 ? (
          <Banner tone="warning">Cette personne n'est responsable d'aucune commission active.</Banner>
        ) : (
          <Select
            label="Commission"
            required
            placeholder="Choisir"
            options={toOptions(person.led_commissions)}
            value={commissionId}
            onChange={(event) => setCommissionId(event.target.value)}
            error={checked ? errors.commission : undefined}
            hint="Seulement les commissions dont elle est responsable."
          />
        ))}
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          type="date"
          label="Début"
          required
          min={today}
          value={startsOn}
          onChange={(event) => setStartsOn(event.target.value)}
          error={checked ? errors.startsOn : undefined}
        />
        <TextField
          type="date"
          label="Fin"
          min={startsOn}
          value={endsOn}
          onChange={(event) => setEndsOn(event.target.value)}
          hint="Vide : sans date de fin. Ce jour est inclus."
          error={checked ? errors.endsOn : undefined}
        />
      </div>
    </ChangeModal>
  );
}

export function OneOffRightModal({ person, onClose }: PersonModalProps) {
  const catalog = useCatalog();
  const today = todayInParis();
  const [partKey, setPartKey] = useState("");
  const [level, setLevel] = useState("");
  const [commissionId, setCommissionId] = useState("");
  const [expiresOn, setExpiresOn] = useState("");
  const [checked, setChecked] = useState(false);
  const parts = (catalog.data?.parts ?? []).filter((part) => !part.admin_only);
  const part = parts.find((candidate) => `${candidate.module}.${candidate.part}` === partKey);
  const special = part?.kind === "special";
  const errors = {
    part: part ? undefined : "Choisis un droit.",
    level: special || level ? undefined : "Choisis un niveau.",
    expiresOn: expiresOn && expiresOn < today ? "La date est déjà passée." : undefined,
  };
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
        body: {
          user_id: person.user_id,
          module: part?.module,
          part: part?.part,
          level: special ? "write" : level,
          commission_id: (part?.commission_scope && commissionId) || null,
          expires_on: expiresOn || null,
        },
      })}
      onClose={onClose}
    >
      {catalog.isError && <Banner tone="danger">La liste des droits n'a pas pu être chargée.</Banner>}
      <Select
        label="Droit"
        required
        placeholder={catalog.isPending ? "Chargement…" : "Choisir"}
        options={parts.map((candidate) => ({
          value: `${candidate.module}.${candidate.part}`,
          label: `${MODULE_LABELS[candidate.module] ?? candidate.module} · ${candidate.label}`,
        }))}
        value={partKey}
        onChange={(event) => setPartKey(event.target.value)}
        error={checked ? errors.part : undefined}
      />
      {!special && (
        <Select
          label="Niveau"
          required
          placeholder="Choisir"
          options={(["read", "write"] as const).map((value) => ({ value, label: LEVEL_LABELS[value] }))}
          value={level}
          onChange={(event) => setLevel(event.target.value)}
          error={checked ? errors.level : undefined}
        />
      )}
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
