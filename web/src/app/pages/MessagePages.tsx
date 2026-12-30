import { Link } from "react-router-dom";

import { Icon } from "@/app/shell/Icon";
import { EmptyState } from "@/components/common";

const backHome = (
  <Link to="/" className="inline-flex min-h-target items-center font-semibold">
    Retour à l'accueil
  </Link>
);

export function ForbiddenPage() {
  return (
    <EmptyState
      icon={<Icon name="lock" />}
      title={
        <span role="heading" aria-level={1}>
          Accès refusé
        </span>
      }
      description="Tu n'as pas le droit d'ouvrir cette page. Si c'est une erreur, contacte un administrateur."
      action={backHome}
    />
  );
}

export function NotFoundPage() {
  return (
    <EmptyState
      title={
        <span role="heading" aria-level={1}>
          Page introuvable
        </span>
      }
      action={backHome}
    />
  );
}
