import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { fullName } from "@/app/pages/roles/labels";
import { Banner, Button, Checkbox, Select, TextArea, TextField } from "@/components/common";
import type { CommissionDetail, TeamMember } from "@/modules/seances/commissions";
import type { MemberSearchItem } from "@/modules/secretariat/api";
import { SEARCH_MIN_LENGTH, useMemberSearch } from "@/modules/secretariat/hooks";
import { apiErrorMessage } from "@/modules/socle/api";

interface ModalProps {
  commission: CommissionDetail;
  onClose: () => void;
}

interface Chosen {
  id: string;
  name: string;
}

function MembersFound({ members, onPick }: { members: MemberSearchItem[]; onPick: (member: Chosen) => void }) {
  return (
    <ul
      aria-label="Personnes trouvées"
      className="mt-2 max-h-56 divide-y divide-ui-border overflow-y-auto rounded-ui border border-ui-border"
    >
      {members.length === 0 && <li className="p-3 text-ui-text-muted">Aucun membre actif trouvé.</li>}
      {members.map((member) => (
        <li key={member.id}>
          <button
            type="button"
            onClick={() => onPick({ id: member.id, name: fullName(member) })}
            className="block min-h-target w-full px-3 py-2 text-left hover:bg-ui-surface-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ui-primary/40"
          >
            {fullName(member)}
          </button>
        </li>
      ))}
    </ul>
  );
}

/** Choisir un membre actif sans quitter le formulaire. */
function MemberField({
  label,
  value,
  onChange,
  error,
}: {
  label: string;
  value: Chosen | null;
  onChange: (value: Chosen | null) => void;
  error?: string;
}) {
  const [text, setText] = useState("");
  const search = useMemberSearch(text);
  if (value) {
    return (
      <div>
        <p className="text-sm font-semibold text-ui-text-label">{label}</p>
        <div className="flex flex-wrap items-center gap-x-3">
          <span>{value.name}</span>
          <Button variant="ghost" onClick={() => onChange(null)}>
            Changer
          </Button>
        </div>
      </div>
    );
  }
  return (
    <div>
      <TextField
        type="search"
        label={label}
        required
        autoComplete="off"
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
        hint="Cherche un membre actif par son nom, à partir de 2 lettres."
        error={error}
      />
      {search.isError && (
        <Banner tone="danger" className="mt-2">
          {apiErrorMessage(search.error, "La recherche n'a pas abouti.")}
        </Banner>
      )}
      {text.trim().length >= SEARCH_MIN_LENGTH && search.data && (
        <MembersFound members={search.data.items} onPick={onChange} />
      )}
    </div>
  );
}

function NameField({
  value,
  onChange,
  checked,
}: {
  value: string;
  onChange: (value: string) => void;
  checked: boolean;
}) {
  return (
    <TextField
      label="Nom"
      required
      maxLength={100}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={checked && !value.trim() ? "Le nom est obligatoire." : undefined}
    />
  );
}

export function CreateCommissionModal({
  onClose,
  onDone,
}: {
  onClose: () => void;
  onDone: (id: string | null) => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [leader, setLeader] = useState<Chosen | null>(null);
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title="Nouvelle commission"
      description="Le responsable nommera ensuite son vice-responsable, sur la fiche de la commission."
      submitLabel="Créer la commission"
      validate={() => {
        setChecked(true);
        return name.trim() !== "" && description.trim() !== "" && leader !== null;
      }}
      change={() => ({ method: "post", path: "/commissions", body: { name, description, leader_id: leader?.id } })}
      onClose={onClose}
      onDone={onDone}
    >
      <NameField value={name} onChange={setName} checked={checked} />
      <TextArea
        label="Description"
        required
        rows={4}
        maxLength={5000}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        hint="Visible par les membres dans l'Espace Membre. Le responsable la modifiera ensuite dans la vitrine."
        error={checked && !description.trim() ? "La description est obligatoire." : undefined}
      />
      <MemberField
        label="Responsable"
        value={leader}
        onChange={setLeader}
        error={checked && !leader ? "Choisis le responsable." : undefined}
      />
    </ChangeModal>
  );
}

const linkError = (value: string) =>
  value.trim() && !value.trim().startsWith("https://") ? "Le lien doit commencer par https://." : undefined;

function LinkField({
  label,
  value,
  onChange,
  checked,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  checked: boolean;
}) {
  return (
    <TextField
      type="url"
      label={label}
      maxLength={500}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={checked ? linkError(value) : undefined}
    />
  );
}

export function SettingsModal({ commission, onClose }: ModalProps) {
  const [name, setName] = useState(commission.name);
  const [applicationsOpen, setApplicationsOpen] = useState(commission.applications_open);
  const [whatsapp, setWhatsapp] = useState(commission.settings?.whatsapp_url ?? "");
  const [drive, setDrive] = useState(commission.settings?.drive_url ?? "");
  const [group, setGroup] = useState(commission.settings?.google_group_email ?? "");
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title="Modifier la commission"
      submitLabel="Enregistrer"
      validate={() => {
        setChecked(true);
        return name.trim() !== "" && !linkError(whatsapp) && !linkError(drive);
      }}
      change={() => ({
        method: "patch",
        path: `/commissions/${commission.id}`,
        body: {
          name,
          applications_open: applicationsOpen,
          whatsapp_url: whatsapp,
          drive_url: drive,
          google_group_email: group,
        },
      })}
      onClose={onClose}
    >
      <NameField value={name} onChange={setName} checked={checked} />
      <Checkbox
        label="Candidatures ouvertes"
        hint="L'Espace Membre n'en tient pas encore compte."
        checked={applicationsOpen}
        onChange={(event) => setApplicationsOpen(event.target.checked)}
      />
      <LinkField label="Lien WhatsApp" value={whatsapp} onChange={setWhatsapp} checked={checked} />
      <LinkField label="Lien Drive" value={drive} onChange={setDrive} checked={checked} />
      <TextField
        type="email"
        label="Groupe Google"
        maxLength={254}
        value={group}
        onChange={(event) => setGroup(event.target.value)}
        hint="Adresse du groupe. Elle n'est pas encore synchronisée avec Google."
      />
    </ChangeModal>
  );
}

export function LeaderModal({ commission, onClose }: ModalProps) {
  const { leader } = commission;
  const [chosen, setChosen] = useState<Chosen | null>(
    leader && !leader.confirmed ? { id: leader.user_id, name: fullName(leader) } : null,
  );
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title="Nommer le responsable"
      description={
        leader?.confirmed
          ? `${fullName(leader)} redevient membre de la commission et perd son rôle de responsable dans l'Espace Bureau.`
          : "Cette personne reçoit le rôle de responsable de commission dans l'Espace Bureau."
      }
      submitLabel="Nommer"
      validate={() => {
        setChecked(true);
        return chosen !== null;
      }}
      change={() => ({
        method: "post",
        path: `/commissions/${commission.id}/responsable`,
        body: { user_id: chosen?.id },
      })}
      onClose={onClose}
    >
      <MemberField
        label="Responsable"
        value={chosen}
        onChange={setChosen}
        error={checked && !chosen ? "Choisis le responsable." : undefined}
      />
    </ChangeModal>
  );
}

const NO_VICE = "aucun";

export function ViceModal({ commission, onClose }: ModalProps) {
  const { leader, vice, team } = commission;
  const [chosen, setChosen] = useState("");
  const [checked, setChecked] = useState(false);
  const others = team.filter((member) => member.role !== "vice" && member.user_id !== leader?.user_id);
  const options = others.map((member) => ({ value: member.user_id, label: fullName(member) }));
  if (vice) options.push({ value: NO_VICE, label: "Plus de vice-responsable" });
  return (
    <ChangeModal
      title="Nommer le vice-responsable"
      description="Choisi parmi l'équipe. Le vice-responsable n'a pas accès à l'Espace Bureau."
      submitLabel="Enregistrer"
      validate={() => {
        setChecked(true);
        return chosen !== "";
      }}
      change={() => ({
        method: "post",
        path: `/commissions/${commission.id}/vice`,
        body: { user_id: chosen === NO_VICE ? null : chosen },
      })}
      onClose={onClose}
    >
      {vice && <p>Vice-responsable actuel : {fullName(vice)}. Cette personne redevient membre.</p>}
      {options.length === 0 ? (
        <Banner tone="warning">L'équipe n'a pas d'autre membre que le responsable.</Banner>
      ) : (
        <Select
          label="Vice-responsable"
          required
          placeholder="Choisir"
          options={options}
          value={chosen}
          onChange={(event) => setChosen(event.target.value)}
          error={checked && !chosen ? "Fais un choix." : undefined}
        />
      )}
    </ChangeModal>
  );
}

export function AddMemberModal({ commission, onClose }: ModalProps) {
  const [chosen, setChosen] = useState<Chosen | null>(null);
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title="Ajouter un membre"
      description="Cette personne rejoint l'équipe sans passer par une candidature."
      submitLabel="Ajouter"
      validate={() => {
        setChecked(true);
        return chosen !== null;
      }}
      change={() => ({
        method: "post",
        path: `/commissions/${commission.id}/membres`,
        body: { user_id: chosen?.id },
      })}
      onClose={onClose}
    >
      <MemberField
        label="Membre"
        value={chosen}
        onChange={setChosen}
        error={checked && !chosen ? "Choisis un membre." : undefined}
      />
    </ChangeModal>
  );
}

export function RemoveMemberModal({ commission, member, onClose }: ModalProps & { member: TeamMember }) {
  return (
    <ChangeModal
      title={`Retirer ${fullName(member)}`}
      description="Cette personne quitte la commission. Son passage reste dans l'historique."
      submitLabel="Retirer"
      danger
      change={() => ({ method: "post", path: `/commissions/${commission.id}/membres/${member.id}/retrait` })}
      onClose={onClose}
    />
  );
}

export function ArchiveModal({ commission, onClose }: ModalProps) {
  return (
    <ChangeModal
      title="Archiver la commission"
      description="Elle quitte les listes et ne se modifie plus : cet écran ne permet pas de la réactiver. L'équipe et les candidatures restent lisibles, et le responsable perd son rôle dans l'Espace Bureau."
      submitLabel="Archiver"
      danger
      change={() => ({ method: "post", path: `/commissions/${commission.id}/archivage` })}
      onClose={onClose}
    />
  );
}
