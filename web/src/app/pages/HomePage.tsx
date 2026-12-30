import type { MyRights } from "@/modules/socle/api";

export function HomePage({ rights }: { rights: MyRights }) {
  return (
    <section>
      <h1 className="text-2xl font-semibold">Espace Bureau</h1>
      <p className="mt-2 break-words text-ui-text-muted">Connecté avec {rights.email}</p>
    </section>
  );
}
