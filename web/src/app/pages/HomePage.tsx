import { useNavigate } from "react-router-dom";

import { useLogout, useMyRights } from "@/modules/socle/hooks";

export function HomePage() {
  const navigate = useNavigate();
  const { data } = useMyRights();
  const logout = useLogout();

  return (
    <section className="home">
      <h1>Espace Bureau</h1>
      {data && <p className="muted">Connecté avec {data.email}</p>}
      <button
        type="button"
        disabled={logout.isPending}
        onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/connexion", { replace: true }) })}
      >
        Se déconnecter
      </button>
    </section>
  );
}
