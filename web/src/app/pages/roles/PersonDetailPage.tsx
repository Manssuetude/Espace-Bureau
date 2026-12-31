import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { rightName } from "@/app/pages/roles/history";
import { BACK_LINK, fullName, refusalLabel } from "@/app/pages/roles/labels";
import { AssignRoleModal, LinkAccountModal, OneOffRightModal } from "@/app/pages/roles/personModals";
import {
  AddressSection,
  EffectiveRightsSection,
  HistorySection,
  OneOffRightsSection,
  type PersonAction,
  RolesSection,
} from "@/app/pages/roles/personSections";
import { Banner, ErrorState, LoadingState } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type PersonDetail, useCatalog, usePerson } from "@/modules/socle/roles";

function PersonModals({ person, open, onClose }: { person: PersonDetail; open: PersonAction; onClose: () => void }) {
  return (
    <>
      {open.kind === "assign" && <AssignRoleModal person={person} initialRoleId={open.roleId} onClose={onClose} />}
      {open.kind === "right" && <OneOffRightModal person={person} onClose={onClose} />}
      {open.kind === "account" && <LinkAccountModal person={person} onClose={onClose} />}
      {open.kind === "end" && (
        <ChangeModal
          title={`Terminer le rôle ${open.assignment.role_name}`}
          description={`${fullName(person)} perd tout de suite les droits de ce rôle. L'attribution reste dans l'historique.`}
          submitLabel="Terminer"
          danger
          change={() => ({ method: "post", path: `/attributions/${open.assignment.id}/fin` })}
          onClose={onClose}
        />
      )}
      {open.kind === "revoke" && (
        <ChangeModal
          title="Révoquer le droit ponctuel"
          description={`${rightName(open.right)}. Le droit cesse tout de suite et reste dans l'historique.`}
          submitLabel="Révoquer"
          danger
          change={() => ({ method: "post", path: `/droits-ponctuels/${open.right.id}/revocation` })}
          onClose={onClose}
        />
      )}
    </>
  );
}

/** Accès, rôles, droits et historique d'une personne. `myUserId` : l'admin connecté. */
export function PersonDetailPage({ myUserId }: { myUserId: string }) {
  const { userId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const roleToAssign = params.get("attribuer");
  const [open, setOpen] = useState<PersonAction | null>(roleToAssign ? { kind: "assign", roleId: roleToAssign } : null);
  const catalog = useCatalog();
  const { data: person, isError, error, refetch } = usePerson(userId);
  const close = () => {
    setOpen(null);
    if (roleToAssign) setParams({}, { replace: true });
  };

  if (isError) {
    return (
      <ErrorState
        description={apiErrorMessage(error, "La fiche n'a pas pu être chargée.")}
        onRetry={() => void refetch()}
      />
    );
  }
  if (!person) return <LoadingState />;

  const isMe = person.user_id === myUserId;

  return (
    <section className="max-w-4xl">
      <Link to="/roles?onglet=personnes" className={BACK_LINK}>
        ← Toutes les personnes
      </Link>
      <h1 className="text-2xl font-semibold">{fullName(person)}</h1>
      <Banner tone={person.has_access ? "success" : "warning"} className="mt-3">
        {person.has_access
          ? person.is_admin
            ? "A accès à l'Espace Bureau, comme admin."
            : "A accès à l'Espace Bureau."
          : `N'a pas accès à l'Espace Bureau : ${refusalLabel(person.refusal).toLowerCase()}.`}
      </Banner>

      <AddressSection person={person} isMe={isMe} onOpen={setOpen} />
      <RolesSection person={person} isMe={isMe} onOpen={setOpen} />
      <OneOffRightsSection person={person} onOpen={setOpen} />
      <EffectiveRightsSection person={person} parts={catalog.data?.parts} />
      <HistorySection person={person} />
      {open && <PersonModals person={person} open={open} onClose={close} />}
    </section>
  );
}
